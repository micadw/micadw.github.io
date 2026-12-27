"""Prévia em arquivo único. Uso: python src/previa.py SAIDA [--hospedada]

--hospedada: sem ruas no mapa e sem localização, para páginas que bloqueiam recursos externos.
"""
import base64
import json
import re
import sys
from pathlib import Path

d = {f.name: base64.b64encode(f.read_bytes()).decode() for f in Path("../../agenda-cultural/dados").iterdir()}
t = Path("../../agenda-cultural/index.html").read_text()


def troca(a, b):
    global t
    assert t.count(a) == 1, (t.count(a), a)
    t = t.replace(a, b)


if "--hospedada" in sys.argv:
    troca("<title>Agenda Cultural SP</title>", '<title>Agenda Cultural SP</title><meta name="claude:search" content="Agenda cultural da cidade de São Paulo com eventos públicos e privados. A pessoa descreve o que procura ou como está se sentindo, filtra, ordena e agrupa por data, valor, tema e região, e busca em volta de um ponto no mapa. Tem tema claro, escuro e colorido, com paletas de datas festivas.">')
    troca('class="chip" id="eu">', 'class="chip" id="eu" hidden>')
    troca("function perto(){", "function perto(){$('dm').open=true;return aviso('Nesta prévia não há localização automática. Toque no mapa para escolher um ponto.');")
    t, n = re.subn(r"L\.tileLayer\(.*?\)\.addTo\(mapa\);", "", t)
    assert n == 1
    troca("L.geoJSON(GEO,{interactive:false,", "L.geoJSON(GEO,{interactive:false,onEachFeature:(f,l)=>l.bindTooltip(f.properties.nome,{permanent:true,direction:'center',className:'rot'}),")
    troca("[hidden]{display:none!important}", "[hidden]{display:none!important}.rot{background:none;border:0;box-shadow:none;color:var(--mu);font-size:11px;padding:0}")
troca("/*DADOS*/", "window.DADOS=" + json.dumps(d))
Path(sys.argv[1]).write_text(t)
