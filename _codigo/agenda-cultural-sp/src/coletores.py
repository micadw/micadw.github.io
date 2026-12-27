"""Um coletor por fonte. Uso: python src/coletores.py [fonte ...]"""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from comum import buscar, evento, limpar, linguagem

BRUTO = Path("data/raw")          # fora do git
HOJE = date.today().isoformat()
SP = timezone(timedelta(hours=-3))
LOCAIS = {
    "ims": ("IMS Paulista", "Av. Paulista, 2424", -23.55607, -46.66193),
    "mis": ("Museu da Imagem e do Som", "Av. Europa, 158", -23.57260, -46.67618),
    "ccsp": ("Centro Cultural São Paulo", "Rua Vergueiro, 1000", -23.57064, -46.64020),
    "masp": ("MASP", "Av. Paulista, 1578", -23.56150, -46.65596),
    "cinemateca": ("Cinemateca Brasileira", "Largo Senador Raul Cardoso, 207", -23.59195, -46.64599),
}


def base(cod, natureza, fonte):
    n, e, la, lo = LOCAIS[cod]
    return dict(local=n, endereco=e, lat=la, lon=lo, natureza=natureza, fonte=fonte)


def calendario_wp(cod, host, natureza, fonte, padrao, aviso=None):
    """Sites com o plugin The Events Calendar, que publica uma API aberta."""
    saida, pagina = [], 1
    while True:
        d = buscar(f"https://{host}/wp-json/tribe/events/v1/events",
                   per_page=50, start_date=HOJE, page=pagina).json()
        for e in d.get("events", []):
            ini, fim = e["start_date"], e["end_date"]
            tit, cats = limpar(e["title"]), " ".join(c["name"] for c in e["categories"])
            # No IMS, "R$1" e "Livre" são ambíguos: preço fica como "não informado".
            custo = limpar(e.get("cost"))
            gratis = True if re.search(r"gr[aá]t|gratuit", custo, re.I) else None
            saida.append(evento(
                id=f"{cod}-{e['id']}", titulo=tit, linguagem=linguagem(cats, tit, padrao=padrao),
                inicio=ini[:10], fim=fim[:10], hora_inicio=ini[11:16], hora_fim=None if cod == "ims" else fim[11:16],  # IMS: fim é sempre +1h, sem valor
                gratis=gratis, preco_min=0 if gratis else None, link=e["url"], aviso=aviso,
                texto=f"{cats} {limpar(e.get('excerpt'))}", **base(cod, natureza, fonte)))
        if pagina >= d.get("total_pages", 0):
            return saida
        pagina += 1


def ims():
    return calendario_wp("ims", "ims.com.br", "privado", "Instituto Moreira Salles", "Cinema",
                         "Confirme a unidade e o preço no site: a fonte não informa.")


def mis():
    return calendario_wp("mis", "mis-sp.org.br", "público estadual", "MIS", "Outros")


def cinemateca():
    return calendario_wp("cinemateca", "cinemateca.org.br", "público federal",
                         "Cinemateca Brasileira", "Cinema")


def ccsp():
    api = "https://centrocultural.sp.gov.br/wp-json/wp/v2"
    cats = {c["id"]: c["name"] for c in buscar(f"{api}/categoria_evento", per_page=100).json()}
    evs = {}
    for p in (1, 2):
        for e in buscar(f"{api}/evento", per_page=100, page=p).json():
            evs[limpar(e["title"]["rendered"]).lower()] = e
    saida = []
    for s in buscar(f"{api}/sessao", per_page=100).json():
        m = s["meta"]
        if not m.get("data_inicio"):
            continue
        # As datas vêm como meia-noite UTC do dia do evento.
        dia = lambda x: datetime.fromtimestamp(x, timezone.utc).date().isoformat()
        ini = dia(m["data_inicio"])
        fim = dia(m["recorrencia_fim"]) if m.get("recorrencia_fim") else ini
        if fim < HOJE:
            continue
        tit = limpar(s["title"]["rendered"])
        e = evs.get(tit.lower(), {})
        cat = " ".join(cats.get(c, "") for c in e.get("categoria_evento", []))
        valor = str(m.get("valor_ingresso") or "")
        num = re.search(r"\d+(?:[.,]\d+)?", valor)
        gratis = True if re.search(r"gr[aá]t|gratuit", valor, re.I) else None
        semana = [datetime.fromisoformat(ini).weekday()] if m["recorrencia_tipo"] == "semanal" else None
        saida.append(evento(
            id=f"ccsp-{s['id']}", titulo=tit, linguagem=linguagem(cat, tit),
            inicio=ini, fim=fim, hora_inicio=m.get("horario_inicio") or None,
            hora_fim=m.get("horario_termino") or None, dias_semana=semana, gratis=gratis,
            preco_min=0 if gratis else float(num[0].replace(",", ".")) if num else None,
            link=e.get("link") or s["link"],
            texto=f"{cat} {limpar(e.get('excerpt', {}).get('rendered'))}",
            **base("ccsp", "público municipal", "Centro Cultural São Paulo")))
    return saida


def masp():
    t = buscar("https://masp.org.br/exposicoes").text
    rx = re.compile(r'<h3 class="title">(.*?)</h3>\s*<h5 class="sub-title">\s*(\d+)\.(\d+)\.(\d{4})'
                    r'\s*[–—-]\s*(\d+)\.(\d+)\.(\d{4})\s*</h5>.*?href="(https://masp\.org\.br/exposicoes/[^"]+)"', re.S)
    saida, vistos = [], set()
    for tit, d1, m1, a1, d2, m2, a2, link in rx.findall(t):
        ini, fim = f"{a1}-{int(m1):02}-{int(d1):02}", f"{a2}-{int(m2):02}-{int(d2):02}"
        if fim < HOJE or link in vistos:
            continue
        vistos.add(link)
        pag = limpar(buscar(link).text)
        i = pag.find("Curadoria")
        saida.append(evento(
            id="masp-" + link.rsplit("/", 1)[-1], titulo=limpar(tit), linguagem="Exposições",
            inicio=ini, fim=fim, link=link, texto="exposição arte museu " + (pag[i:i + 900] if i > 0 else ""),
            aviso="Confira dias, horários e gratuidade no site.", **base("masp", "privado", "MASP")))
    return saida


def agenda_viva(limite=32):
    """Agenda estadual. O robots.txt pede 15 s entre páginas; por isso o limite por rodada."""
    sm = buscar("https://agendavivasp.com.br/sitemap.xml").text
    urls = re.findall(r"<loc>(\S*?/event/([0-9a-f]{24}))</loc>", sm)
    urls = sorted(set(urls), key=lambda u: u[1], reverse=True)[:limite]  # id maior = mais recente
    saida = []
    for url, cod in urls:
        try:
            t = buscar(url).text
            partes = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', t, re.S)
            s = "".join(json.loads(f'"{p}"', strict=False) for p in partes)
            i = s.find('{"@context":"https://schema.org","@type":"Event"')
            if i < 0:
                continue
            d = json.JSONDecoder().raw_decode(s[i:])[0]
        except Exception as x:
            print("  agenda_viva", cod, type(x).__name__, x, file=sys.stderr)
            continue
        pl = d.get("location") or {}
        pl = pl.get("name") if isinstance(pl.get("name"), dict) else pl
        if pl.get("city") != "São Paulo":
            continue
        loc = lambda x: datetime.fromisoformat(x.replace("Z", "+00:00")).astimezone(SP)
        ini, fim = loc(d["startDate"]), loc(d.get("endDate") or d["startDate"])
        if fim.date().isoformat() < HOJE:
            continue
        of = d.get("offers") or {}
        of = of[0] if isinstance(of, list) and of else of
        preco = of.get("price") if isinstance(of, dict) else None
        try:
            preco = float(str(preco).replace(",", "."))
        except ValueError:
            preco = None
        g = d.get("isAccessibleForFree")
        gratis = g if isinstance(g, bool) else (True if preco == 0 else None)
        geo = (pl.get("geometry") or {}).get("location") or {}
        desc = limpar(d.get("description"))
        saida.append(evento(
            id=f"viva-{cod}", titulo=limpar(d["name"]), linguagem=linguagem(limpar(d["name"]), desc),
            inicio=ini.date().isoformat(), fim=fim.date().isoformat(),
            hora_inicio=ini.strftime("%H:%M") if ini.hour else None, gratis=gratis,
            preco_min=0 if gratis else preco, local=pl.get("name"),
            endereco=", ".join(x for x in (pl.get("address"), pl.get("streetNumber"), pl.get("sublocality")) if x),
            lat=geo.get("lat"), lon=geo.get("lng"), natureza="agenda estadual colaborativa",
            fonte="Agenda Viva SP", link=url, texto=desc,
            aviso="Confira os dias exatos no site." if ini.date() != fim.date() else None))
    return saida


FONTES = {f.__name__: f for f in (ims, mis, cinemateca, ccsp, masp, agenda_viva)}

if __name__ == "__main__":
    BRUTO.mkdir(parents=True, exist_ok=True)
    falhas = 0
    for nome in sys.argv[1:] or FONTES:
        try:
            r = FONTES[nome]()
            (BRUTO / f"{nome}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
            print(f"{nome}: {len(r)} eventos")
        except Exception as x:   # uma fonte fora do ar não derruba as outras
            falhas += 1
            print(f"{nome}: FALHOU {type(x).__name__}: {x}", file=sys.stderr)
    sys.exit(1 if falhas else 0)
