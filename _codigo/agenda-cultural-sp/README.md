# Agenda Cultural SP

Programação cultural pública e privada da cidade de São Paulo em uma busca só.

**Página:** <https://micadw.github.io/agenda-cultural/> · **Status:** protótipo público, em andamento

## O que a página faz
- **Busca por humor ou ideia:** "cansado, quero algo calmo", "filme de terror", "show até R$ 30 no sábado".
- **Busca no mapa:** perto de mim ou em volta de um ponto, com raio de 1 a 20 km, e por subprefeitura.
- **Filtros:** período, horário, valor, tema, natureza (pública ou privada) e região.
- **Ordenar e agrupar** a lista por data, tema, local, região e outros.
- **Cores:** claro, escuro ou colorido; o colorido usa a paleta da data comemorativa do dia ou dos próximos 6 dias.

A busca roda no aparelho da pessoa. Não há chave de API, cadastro nem envio do texto digitado.

## Como reproduzir
```bash
pip install -r requirements.txt
# baixe minishlab/potion-multilingual-128M (licença MIT) do Hugging Face para modelo/
python src/coletores.py        # coleta, respeitando o robots.txt de cada site
python src/montar.py modelo ../../agenda-cultural/dados
python -m http.server -d ../../agenda-cultural  # abre em localhost:8000
```

## Dados
Publicamos só fatos (título, data, local, preço, link). Sinopses são usadas para calcular a busca e não são publicadas. Fontes e situação de cada uma: [`ref/fontes.csv`](ref/fontes.csv).

## Aviso
Projeto pessoal com dados abertos; não representa posição oficial da PMSP. Sem uso comercial.

Código: MIT. Textos: CC BY 4.0. Contato: micadatawise@gmail.com
