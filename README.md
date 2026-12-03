# Observatório do Açaí — v1.2.0

Um documento vivo sobre a cadeia produtiva do açaí (*Euterpe oleracea*) no Amapá — do açaizal ao consumidor — e o quadro normativo federal, estadual (Amapá, Pará, Amazonas) e municipal (Macapá e outras capitais) que a regula.

**Site publicado:** https://telohub.github.io (em francês: https://telohub.github.io/?lang=fr)

**Idiomas (v1.2.0).** O Observatório é bilíngue, numa só página: português (`documento.xml`, o principal) e francês (`documento.fr.xml`, com os textos da interface em `meta.interface`). O build junta os dois sozinho, e o seletor fica no pé do menu. Na versão francesa, as normas mantêm o título oficial em português, com resumo em francês, e as siglas trazem o nome oficial em português seguido de uma glosa francesa. A estrutura dos dois arquivos tem de ser idêntica (o build confere); qualquer mudança de conteúdo ou de estrutura se faz nos dois, e uma versão nova sai nos dois ao mesmo tempo.

## Sobre o projeto

O projeto nasceu como um diagrama LaTeX/TikZ da cadeia produtiva e evoluiu em três fases:

1. **Levantamento normativo** — pesquisa e fact-check de ~90 normas (federais, estaduais, municipais e técnicas) aplicáveis à cadeia, cada uma com fonte linkada ou sinalizada como "a conferir".
2. **Website interativo** — "Observatório do Açaí": interface inspirada em Edward Tufte (clareza, poucos adornos, notas de margem), com padrão visual de SaaS comercial e edição de conteúdo in-place.
3. **Remodelagem conceitual** — adoção da metodologia de Blumenschein (2004, tese de doutorado UnB) para reorganizar a cadeia em cadeia de suprimentos / cadeia principal (de processos) / cadeia auxiliar, situadas dentro de um ecossistema de sete sistemas de contexto (normas, legislação ambiental, sanitário, trabalhista, tributário, educacional, legislação urbana), desenhado como círculos concêntricos clicáveis.


Este documento é feito com o [motor de documentos vivos](../../motor/README.md): todo o conteúdo está em `documento.xml`, nesta pasta. Para gerar a página:

```bash
cd ../../motor
python3 build.py --doc ../documentos/observatorio-acai/documento.xml            # observatorio-acai.html (publicado)
python3 build.py --doc ../documentos/observatorio-acai/documento.xml --admin    # observatorio-acai-admin.html (administração)
```

Os arquivos de origem do diagrama (`cadeia_acai_amapa.tex` / `.pdf`) estão na raiz do repositório.

## Modelo conceitual

Seguindo Blumenschein (2004), a cadeia é lida em quatro grupos (o quarto, "circular", é extensão própria deste projeto — economia circular de subprodutos e funções de apoio sem equivalente direto na indústria da construção):

- **Cadeia de suprimentos** (7 blocos) — tudo que antecede a transformação do fruto: produção primária, colheita, transporte primário e comercialização do fruto (`e1`…`e4`, desde 2026-11-04) mais insumos, máquinas, energia e utilidades. Os blocos aparecem como cartões soltos, sem numeração.
- **Cadeia principal / de processos** (6 blocos, `e5`…`e10`) — do beneficiamento ao consumo final, em sequência numerada.
- **Cadeia auxiliar** (3 blocos) — conhecimento, pesquisa, consultoria, transporte.
- **Economia circular e de apoio** (8 blocos) — subprodutos (caroço, fibras, efluentes) e funções de apoio (mão de obra, crédito, mercados).

Essas cadeias existem dentro de um ecossistema de **7 sistemas de contexto**, representados como círculos concêntricos clicáveis na tela "Cadeia":

| sistema | cobre |
|---|---|
| Sistema de Normas Técnicas | padrões de identidade, qualidade e registro — MAPA, DIAGRO |
| Legislação Urbana | uso e ocupação do solo urbano — sem equivalente direto nesta cadeia rural/extrativista (anel propositalmente vazio) |
| Legislação Ambiental | licenciamento, manejo, território — SEMA, IBAMA, ICMBio, INCRA, SPU |
| Sistema Sanitário | vigilância sanitária de alimentos — Anvisa e vigilância estadual/municipal |
| Sistema Trabalhista | segurança e direitos no trabalho rural — MTE, NRs |
| Sistema Tributário | tributos e obrigações fiscais — SEFAZ, Receita Federal |
| Sistema Educacional | pesquisa, ATER, capacitação — Embrapa, universidades, Sebrae, Senar, Senai |

Um bloco institucional (6 ao todo) também pode pertencer a mais de um sistema ao mesmo tempo — por isso `sistemas` é armazenado como lista diretamente no bloco, em vez de um mapa externo bloco→sistema: a relação é N:N, e um mapa parcial de 1:1 esconde silenciosamente os casos que não cobre. `validate()` em `build.py` é o equivalente barato, em tempo de build, do que um checador de tipos somados (p. ex. Elixir/Dialyzer) faria em tempo de compilação — e é o motivo de essa linguagem estar cogitada como próximo passo.

## Status atual

- **30 blocos** — 6 cadeia principal · 7 suprimentos · 8 circular/apoio · 3 auxiliar · 6 institucional.
- **92 normas** — 53 federais · 10 Amapá · 8 Pará · 6 Macapá · 5 técnicas · 4 Manaus · 3 outros estados · 2 Belém · 1 Amazonas. 17 ainda marcadas `conferir`.
- **97 siglas** cadastradas — 59 com status `ok`, 38 ainda `conferir` (em geral, o link institucional, não a expansão).

### Lacunas conhecidas (ver `<notas>` em `documento.xml` para a lista completa)

- Vigência da Lei 0869/2004 (AP) frente às Leis 3.426/2026 e 3.428/2026 — Portaria DIAGRO de dez/2025 ainda citava a lei de 2004.
- Alcance do Decreto 12.709/2025 sobre outros decretos federais já citados aqui.
- Amazonas sem lei/decreto estadual específico sobre açaí identificado.
- Número do Código Sanitário de Macapá ainda não confirmado.
- Status de sanção do PL 169/2024 (Pará) não confirmado.
- Tributário (ICMS, IBS/CBS), exportação, navegação e regime de várzeas ainda não cobertos.
- Siglas ainda sem entrada em `<siglas>` de `documento.xml` (nome oficial incerto): Sipeagro, ACTB, DAPP/RAP/RAPC, SVS-GEA, SEDCON, SLIM.

## Próximos passos

- Fechar as lacunas listadas acima conforme novas fontes forem localizadas.

## Fontes principais

- Blumenschein, R. N. (2004). *A Sustentabilidade na Cadeia Produtiva da Indústria da Construção*. Tese de doutorado, Universidade de Brasília — modelo de cadeias + ecossistema de círculos concêntricos (Figura 2, p. 47).
- Embrapa Amapá — material sobre processamento, utensílios e uso tradicional do termo "vinho" para a polpa batida.
- Diário Oficial da União, do Amapá, do Pará, do Amazonas e dos municípios — fonte primária de cada norma citada em `<normas>` de `documento.xml`.
