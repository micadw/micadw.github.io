"""Funções comuns: requisição educada, limpeza de texto e esquema único."""
import html
import re
import time
import unicodedata
import urllib.robotparser
from urllib.parse import urlparse

import requests

UA = "agenda-cultural-sp/0.1 (projeto pessoal; micadatawise@gmail.com)"
_robos, _ultimo = {}, {}

CAMPOS = ["id", "titulo", "linguagem", "inicio", "fim", "hora_inicio", "hora_fim",
          "dias_semana", "preco_min", "gratis", "classificacao", "local", "endereco",
          "lat", "lon", "natureza", "fonte", "link", "aviso"]


def buscar(url, **params):
    """GET que respeita robots.txt e o intervalo pedido por cada site."""
    host = urlparse(url).netloc
    if host not in _robos:
        rp = urllib.robotparser.RobotFileParser()
        r = requests.get(f"https://{host}/robots.txt", headers={"User-Agent": UA}, timeout=30)
        # Sem robots.txt (404) = permitido; erro ou bloqueio = não coletar.
        if r.status_code == 404:
            rp.parse([])
        elif r.ok:
            rp.parse(r.text.splitlines())
        else:
            raise PermissionError(f"{host}: robots.txt respondeu {r.status_code}")
        _robos[host] = rp
    rp = _robos[host]
    if not rp.can_fetch(UA, url):
        raise PermissionError(f"{host}: coleta não permitida pelo robots.txt")
    espera = float(rp.crawl_delay(UA) or 2)
    falta = espera - (time.time() - _ultimo.get(host, 0))
    if falta > 0:
        time.sleep(falta)
    r = requests.get(url, params=params or None, headers={"User-Agent": UA}, timeout=90)
    _ultimo[host] = time.time()
    r.raise_for_status()
    return r


def limpar(t):
    t = re.sub(r"<(script|style).*?</\1>", " ", t or "", flags=re.S)
    t = html.unescape(html.unescape(re.sub(r"<[^>]+>", " ", t)))
    return re.sub(r"\s+", " ", t).strip()


def chave(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def evento(**k):
    e = {c: None for c in CAMPOS}
    e.update(k)
    e.setdefault("texto", "")   # só para calcular a busca; nunca é publicado
    return e


REGRAS = [
    ("Cursos e oficinas", r"curso|oficina|workshop|forma[cç][aã]o|aula|enquadramento"),
    ("Cinema", r"cinema|filme|sess[aã]o de|cineclube"),
    ("Teatro", r"teatro|espet[aá]culo|pe[cç]a|mon[oó]logo|com[eé]dia|circo"),
    ("Dança", r"dan[cç]a|bal[eé]|ballet|coreogr"),
    ("Exposições", r"exposi|museu|mostra de arte|artes visuais|acervo"),
    ("Literatura", r"literat|livro|poesia|sarau|leitura|bibliotec"),
    ("Conversas", r"palestra|debate|semin[aá]rio|conversa"),
    ("Música", r"m[uú]sica|show|concerto|banda|piano|festival|forr[oó]|samba|orquestra"),
    ("Infantil", r"infantil|crian[cç]a"),
]


def linguagem(*textos, padrao="Outros"):
    """Procura primeiro nos textos mais confiáveis (categoria, título) e só depois nos demais."""
    for t in textos:
        for nome, rx in REGRAS:
            if t and re.search(rx, t, flags=re.I):
                return nome
    return padrao
