# ADR-0001: a busca roda no aparelho da pessoa
**Data:** 2026-12-24 · **Situação:** adotada no protótipo

**Contexto.** O GitHub Pages não tem servidor. Uma chave de IA generativa colocada na página ficaria exposta.

**Decisão.** Tabela de 20 mil palavras com vetores de 128 dimensões, extraída do modelo aberto potion-multilingual-128M (MIT). Regras simples reconhecem datas, preço, lugar e negação; um dicionário editável (`ref/humores.json`) traduz humores em temas.

**Consequências.** Custo zero, cerca de 2,8 MB de dados e privacidade. Em troca, não conversa e pode errar frases ambíguas. Uma IA generativa seria camada opcional, com servidor intermediário e limite de gasto.
