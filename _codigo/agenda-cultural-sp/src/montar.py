"""Junta as fontes, remove repetições e gera os arquivos do site, incluindo o índice semântico."""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from safetensors.numpy import load_file
from tokenizers import Tokenizer
from wordfreq import top_n_list

from comum import CAMPOS, chave

MODELO = Path(sys.argv[1] if len(sys.argv) > 1 else "modelo")
SAIDA = Path(sys.argv[2] if len(sys.argv) > 2 else "site/dados")
DIM, N_PALAVRAS = 128, 20000
VAZIAS = set("a o as os um uma uns umas de do da dos das em no na nos nas por para com sem e ou que se ao aos "
             "pelo pela seu sua seus suas mais mas como quando onde qual quais este esta esse essa isso isto ele ela "
             "eles elas eu me mim meu minha voce quero queria gostaria estou to ta algo alguma algum coisa ver ir fazer "
             "foi ser sao tem ter ha entre ate sobre apos muito muita bem hoje amanha dia dias sao paulo sp".split())


def palavras(t):
    return [p for p in chave(t).split() if len(p) > 1 and p not in VAZIAS and not p.isdigit()]


def agrupar(evs):
    """Mesma obra, mesmo local e mesma fonte = um cartão com várias sessões."""
    g = {}
    for e in sorted(evs, key=lambda e: (e["inicio"], e["hora_inicio"] or "")):
        # "PROGRAMA DE EXPOSIÇÕES – 30 31": números finais são dias, não outra obra
        t = re.sub(r"\s*[–-]\s*\d+(\s*[–-]?\s*\d+)*\s*$", "", e["titulo"])
        k = (chave(t), chave(e["local"] or ""))
        s = [e["inicio"], e["fim"], e["hora_inicio"], e["hora_fim"], e["dias_semana"]]
        if k in g:
            if s not in g[k]["sessoes"]:
                g[k]["sessoes"].append(s)
        else:
            g[k] = {**e, "titulo": t, "sessoes": [s]}
    return list(g.values())


brutos = [e for f in sorted(Path("data/raw").glob("*.json")) for e in json.loads(f.read_text())]
HOJE = date.today().isoformat()
brutos = [e for e in brutos if e["fim"] >= HOJE]   # descarta o que já terminou
evs = agrupar(brutos)
if not evs:
    sys.exit("Nenhum evento coletado: o site anterior é mantido.")

emb = load_file(MODELO / "model.safetensors")
emb = emb[next(k for k in emb if k.startswith("embedding"))].astype(np.float32)
tok = Tokenizer.from_file(str(MODELO / "tokenizer.json"))
tok.no_truncation(); tok.no_padding()

humores = json.loads(Path("ref/humores.json").read_text())
# A forma com acento gera o vetor; a forma sem acento é a chave de consulta.
formas = {}
textos = [f'{e["linguagem"]} {e["titulo"]} {e["texto"]}' for e in evs]
for w in [w for t in textos + [h["ideia"] for h in humores.values()] for w in re.findall(r"\w+", t.lower())] \
        + top_n_list("pt", N_PALAVRAS):
    k = chave(w)
    if k and " " not in k and len(k) > 1 and not k.isdigit() and k not in VAZIAS:
        formas.setdefault(k, w)
vocab = list(formas)
V = np.stack([emb[i].mean(0) if (i := tok.encode(formas[k], add_special_tokens=False).ids) else np.zeros(emb.shape[1])
              for k in vocab])
V = V - V.mean(0)                                   # retira o que é comum a todas as palavras
_, _, P = np.linalg.svd(V[:12000], full_matrices=False)
V = V @ P[:DIM].T
V /= np.linalg.norm(V, axis=1, keepdims=True) + 1e-9
Q = np.clip(np.round(V * 127 / 0.6), -127, 127).astype(np.int8)
idx = {k: i for i, k in enumerate(vocab)}

df = {}
for t in textos:
    for p in set(palavras(t)):
        df[p] = df.get(p, 0) + 1


def vetor(ps):
    v = np.zeros(DIM)
    for p, peso in ps:
        if p in idx:
            v += peso * Q[idx[p]]
    n = np.linalg.norm(v)
    return v / n if n else v


E = []
for e in evs:
    ps = [(p, 2.0) for p in palavras(e["linguagem"])] + [(p, 2.0) for p in palavras(e["titulo"])] \
        + [(p, 1.0 / (1 + np.log1p(df[p]))) for p in palavras(e["texto"])]
    E.append(np.round(vetor(ps) * 127 / 0.6).clip(-127, 127).astype(np.int8))

SAIDA.mkdir(parents=True, exist_ok=True)
agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%Y-%m-%dT%H:%M")
pub = [{**{c: e[c] for c in CAMPOS if e[c] is not None and c not in ("inicio", "fim", "hora_inicio", "hora_fim", "dias_semana")},
        "sessoes": e["sessoes"]} for e in evs]
(SAIDA / "eventos.json").write_text(json.dumps({"atualizado": agora, "eventos": pub}, ensure_ascii=False, separators=(",", ":")))
(SAIDA / "humores.json").write_text(json.dumps(humores, ensure_ascii=False, separators=(",", ":")))
(SAIDA / "efemerides.json").write_text(Path("ref/efemerides.json").read_text())
(SAIDA / "vocab.txt").write_text("\n".join(vocab))
(SAIDA / "palavras.bin").write_bytes(Q.tobytes())
(SAIDA / "eventos.bin").write_bytes(np.stack(E).tobytes())
print(f"{len(brutos)} registros -> {len(evs)} eventos; {len(vocab)} palavras; "
      f"{sum(f.stat().st_size for f in SAIDA.iterdir()) / 1e6:.1f} MB")
