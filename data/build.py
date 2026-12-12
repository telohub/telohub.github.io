#!/usr/bin/env python3
"""Documento Vivo — motor v1.2.0 — build.py

Motor dos documentos vivos: monta uma página HTML autocontida a partir de
template.html + um documento.xml (validado contra documento.xsd com xmllint).

Uso:
    python3 build.py [--doc caminho/documento.xml] [--admin] [saída.html]
    python3 build.py [--doc caminho/documento.xml] --de-json exportado.json

Sem --doc, usa o documento.xml ao lado deste script. Sem saída, escreve
<slug>.html (ou <slug>-admin.html) na pasta do documento.
"""
import hashlib
import html
import json
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
DOMAINS = ("meta", "modelo", "blocos", "normas", "notas", "siglas")

# O vocabulário do documento (quais grupos/raias, sistemas de contexto e
# etiquetas de elo existem) mora em modelo.json — é dado, não código. Só duas
# coisas continuam fixas aqui porque espelham o template:
#   COR_SLOTS  os "slots" de paleta que o CSS sabe pintar (--cat-<slot> e
#              --cat-<slot>-soft, com variantes de modo escuro). Um grupo
#              escolhe um slot; não existe cor livre. Novo slot = mudança de CSS.
#   TIPOS_ELO  "bloco": a etiqueta é o id de um bloco (ex.: e1…e10);
#              "agregado": etiqueta que reúne vários (ex.: auxiliar, apoio).
COR_SLOTS = {"principal", "sup", "aux", "apoio", "neutro"}
TIPOS_ELO = {"bloco", "agregado"}
# Atalhos que o campo "elos" da tabela de normas já entende por conta própria.
ATALHOS_ELOS = {"todos", "t"}
# Vistas (modelo.vistas): o TIPO é código (um renderizador no template); o
# resto — nome no menu, título, introdução, colunas, rótulos — é dado.
#   diagrama  o diagrama da cadeia (raias e/ou anéis do ecossistema); no máx. 1
#   normas    a tabela de normas com busca e filtros; no máx. 1
#   cartoes   cartões com os blocos de um grupo (campo "grupo"); quantas quiser
#   lista     lista editável de itens (campo "fonte"); quantas quiser
TIPOS_VISTA = {"diagrama", "normas", "cartoes", "lista"}
VISTAS_UNICAS = {"diagrama", "normas"}  # ids de DOM únicos no template
COMPONENTES_DIAGRAMA = {"ecossistema", "raias"}
FONTES_LISTA = {"notas"}
COLUNAS_NORMAS = ("esfera", "norma", "resumo", "elos")
ROTULOS_NORMAS = ("busca", "buscaAria", "contagem", "adicionar", "filtroElo", "aConferir", "verElo", "verAplicavel")
RE_ID_VISTA = re.compile(r"^[a-z][a-z0-9-]*$")
RE_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
RE_SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
RE_IDIOMA = re.compile(r"^[a-z]{2,3}(-[A-Z]{2})?$")  # ex.: pt-BR, fr, en-GB
IDIOMA_PADRAO = "pt-BR"
# Textos da interface que o VISITANTE vê (o painel de administração fica em
# português). Estes são os padrões; um documento troca qualquer um deles em
# meta.interface (<interface><rotulo chave="…">…</rotulo></interface>), por
# exemplo para outro idioma. {nome} marca um valor inserido pela página: a
# tradução tem de manter os mesmos marcadores. Chave desconhecida = erro.
INTERFACE_PADRAO = {
    "nomeIdioma": "Português",
    "idiomas": "Idiomas",
    "abrirMenu": "Abrir menu",
    "fechar": "Fechar",
    "sobre": "Sobre este documento",
    "versao": "Versão {versao}",
    "editar": "✎ Editar conteúdo",
    "concluir": "✓ Concluir edição",
    "exportarXml": "Exportar dados (XML)",
    "restaurar": "Restaurar conteúdo original",
    "restaurarConfirma": "Restaurar todo o conteúdo para a versão original? Isso substitui as edições atuais.",
    "desfazer": "↺ Desfazer importação/restauração/adoção",
    "siteInstitucional": "Site institucional ↗",
    "adicionarItem": "+ adicionar",
    "removerItem": "remover item",
    "removerNorma": "remover norma",
    "fonte": "fonte",
    "sistemaContexto": "Sistema de contexto",
    "itensRelacionados": "Itens relacionados neste projeto",
    "nenhumItem": "Nenhum item mapeado",
    "campoEsfera": "Esfera",
    "campoTitulo": "Título",
    "campoResumo": "Resumo",
    "campoFonte": "Fonte (link da norma)",
    "campoElos": "Elos (ids separados por vírgula)",
    "campoElosSufixo": "{coluna} (ids separados por vírgula)",
    "campoNome": "Nome",
    "campoItem": "Item",
    "campoPosicao": "{campo} ({lista}, item {n})",
    "salvando": "Salvando…",
    "salvo": "Salvo",
    "salvoLocal": "Salvo neste navegador",
    "naoSalvou": "Não foi possível salvar",
    "semSalvamento": "Alterações não são salvas nesta janela",
    "sincronizado": "Sincronizado com a versão publicada.",
    "usandoLocais": "Usando as suas alterações locais.",
    "avisoLocalTitulo": "Você tem alterações locais",
    "avisoLocalTexto": "O conteúdo salvo neste navegador difere da versão publicada, por edições feitas aqui.",
    "avisoVersaoTitulo": "Este documento foi atualizado",
    "avisoVersaoTexto": "A versão publicada mudou desde a última vez que você editou este documento neste navegador. As suas alterações locais são de uma versão anterior.",
    "avisoOpcoes": "Você pode exportá-las num arquivo (que pode ser enviado à equipe responsável como proposta de mudança) e então passar para a versão publicada, passar direto para a versão publicada, descartando-as, ou continuar com elas.",
    "sincronizarSemExportar": "Sincronizar sem exportar",
    "continuarAlteracoes": "Continuar com minhas alterações",
    "exportarESincronizar": "Exportar minhas alterações e sincronizar",
}
RE_MARCADOR = re.compile(r"\{(\w+)\}")
# Chaves que já existiram e foram trocadas: um documento que ainda as traga
# continua passando no build (com um aviso), mas o texto delas não é usado.
INTERFACE_OBSOLETAS = {"exportarJson": "exportarXml"}  # motor v1.2.0: o visitante exporta XML


def _txt(v):
    return isinstance(v, str) and v.strip() != ""


def _ids(lista):
    return [x.get("id") for x in lista if isinstance(x, dict)]


def _em(v, conjunto):
    """`v in conjunto` que não levanta TypeError com valor não hashable (uma
    lista ou objeto no lugar de um texto, vindo de dados malformados): só
    textos pertencem a estes conjuntos de ids/valores."""
    return isinstance(v, str) and v in conjunto


def validate_modelo(modelo, bloco_ids):
    """Valida o próprio modelo.json: formas, tipos e ids únicos. Devolve a
    lista de erros (vazia = ok). Não levanta exceção com dados malformados:
    cada checagem tolera o que a anterior reprovou."""
    errors = []
    if not isinstance(modelo, dict):
        return ["modelo: deve ser um objeto"]

    def lista(nome):
        v = modelo.get(nome)
        if not isinstance(v, list) or not v:
            errors.append(f"modelo.{nome}: deve ser uma lista não vazia")
            return []
        out = []
        for i, x in enumerate(v):
            if isinstance(x, dict):
                out.append(x)
            else:
                errors.append(f"modelo.{nome}[{i}]: deve ser um objeto")
        return out

    def ids_unicos(nome, itens):
        vistos = set()
        for x in itens:
            i = x.get("id")
            if not _txt(i):
                errors.append(f"modelo.{nome}: item sem 'id' (texto não vazio): {x!r}")
            elif i in vistos:
                errors.append(f"modelo.{nome}: id duplicado {i!r}")
            if isinstance(i, str):
                vistos.add(i)

    grupos, sistemas, elos = lista("grupos"), lista("sistemas"), lista("elos")
    ids_unicos("grupos", grupos)
    ids_unicos("sistemas", sistemas)
    ids_unicos("elos", elos)
    elo_ids = {x.get("id") for x in elos if isinstance(x.get("id"), str)}

    for g in grupos:
        gid = g.get("id")
        if not _txt(g.get("etiqueta")):
            errors.append(f"modelo.grupos {gid!r}: falta 'etiqueta'")
        if not _em(g.get("cor"), COR_SLOTS):
            errors.append(f"modelo.grupos {gid!r}: cor {g.get('cor')!r} não é um slot de paleta ({sorted(COR_SLOTS)})")
        for campo in ("sequencial", "raia"):
            if not isinstance(g.get(campo), bool):
                errors.append(f"modelo.grupos {gid!r}: '{campo}' deve ser true ou false")
        if g.get("raia") is True:
            for campo in ("nome", "icone", "subtitulo"):
                if not _txt(g.get(campo)):
                    errors.append(f"modelo.grupos {gid!r}: grupo com raia precisa de '{campo}'")
        fe = g.get("filtroElo")
        if fe is not None and not _em(fe, elo_ids):
            errors.append(f"modelo.grupos {gid!r}: filtroElo {fe!r} não existe em modelo.elos")

    for s in sistemas:
        for campo in ("nome", "desc"):
            if not _txt(s.get(campo)):
                errors.append(f"modelo.sistemas {s.get('id')!r}: falta '{campo}'")

    tokens = {}  # texto digitável -> id do elo, pra detectar ambiguidade
    for e in elos:
        eid = e.get("id")
        if not _em(e.get("tipo"), TIPOS_ELO):
            errors.append(f"modelo.elos {eid!r}: tipo {e.get('tipo')!r} inválido ({sorted(TIPOS_ELO)})")
        if not _txt(e.get("abrev")):
            errors.append(f"modelo.elos {eid!r}: falta 'abrev'")
        if e.get("tipo") == "bloco" and not _em(eid, bloco_ids):
            errors.append(f"modelo.elos {eid!r}: elo do tipo 'bloco' sem bloco correspondente em blocos.json")
        if e.get("tipo") == "agregado" and not _txt(e.get("rotulo")):
            errors.append(f"modelo.elos {eid!r}: elo 'agregado' precisa de 'rotulo'")
        apelidos = e.get("apelidos", [])
        if not isinstance(apelidos, list) or not all(_txt(a) for a in apelidos):
            errors.append(f"modelo.elos {eid!r}: 'apelidos' deve ser uma lista de textos não vazios")
            apelidos = []
        for t in [eid, e.get("abrev")] + apelidos:
            if not _txt(t):
                continue
            t = t.strip().lower()
            if t in ATALHOS_ELOS:
                errors.append(f"modelo.elos {eid!r}: {t!r} é um atalho reservado do campo de elos")
            elif t in tokens and tokens[t] != eid:
                errors.append(f"modelo.elos: o texto {t!r} identificaria dois elos ({tokens[t]!r} e {eid!r})")
            tokens[t] = eid

    eco = modelo.get("ecossistema")
    if not isinstance(eco, dict):
        errors.append("modelo.ecossistema: deve ser um objeto")
    else:
        for campo in ("nucleo", "nota", "semItem", "dicaChip"):
            if not _txt(eco.get(campo)):
                errors.append(f"modelo.ecossistema: falta '{campo}'")

    errors += validate_vistas(modelo.get("vistas"), {g.get("id") for g in grupos if isinstance(g.get("id"), str)})
    return errors


def validate_vistas(vistas, grupo_ids):
    """Regras de modelo.vistas (menu + corpo de cada vista)."""
    if not isinstance(vistas, list) or not vistas:
        return ["modelo.vistas: deve ser uma lista não vazia"]
    errors = []
    vistos, por_tipo = set(), {}
    for i, v in enumerate(vistas):
        if not isinstance(v, dict):
            errors.append(f"modelo.vistas[{i}]: deve ser um objeto")
            continue
        vid, tipo = v.get("id"), v.get("tipo")
        nome = f"modelo.vistas {vid!r}"
        if not (isinstance(vid, str) and RE_ID_VISTA.fullmatch(vid)):
            errors.append(f"modelo.vistas[{i}]: id {vid!r} inválido (minúsculas, dígitos e hífen; começa por letra)")
        elif vid in vistos:
            errors.append(f"{nome}: id duplicado")
        if isinstance(vid, str):
            vistos.add(vid)
        if not _em(tipo, TIPOS_VISTA):
            errors.append(f"{nome}: tipo {tipo!r} inválido ({sorted(TIPOS_VISTA)})")
            continue
        por_tipo[tipo] = por_tipo.get(tipo, 0) + 1
        for campo in ("rotulo", "icone", "titulo"):
            if not _txt(v.get(campo)):
                errors.append(f"{nome}: falta '{campo}'")
        if not isinstance(v.get("intro"), str):
            errors.append(f"{nome}: 'intro' deve ser um texto (pode ser vazio)")
        if tipo == "diagrama":
            comp = v.get("componentes")
            if not (isinstance(comp, list) and comp and all(_em(c, COMPONENTES_DIAGRAMA) for c in comp) and len(set(comp)) == len(comp)):
                errors.append(f"{nome}: 'componentes' deve ser uma lista sem repetição de {sorted(COMPONENTES_DIAGRAMA)}")
        elif tipo == "normas":
            col = v.get("colunas")
            if not (isinstance(col, dict) and all(_txt(col.get(k)) for k in COLUNAS_NORMAS)):
                errors.append(f"{nome}: 'colunas' deve ter textos para {list(COLUNAS_NORMAS)}")
            esf = v.get("ordemEsferas")
            if not (isinstance(esf, list) and all(_txt(e) for e in esf)):
                errors.append(f"{nome}: 'ordemEsferas' deve ser uma lista de textos")
            rot = v.get("rotulos")
            if not (isinstance(rot, dict) and all(_txt(rot.get(k)) for k in ROTULOS_NORMAS)):
                errors.append(f"{nome}: 'rotulos' deve ter textos para {list(ROTULOS_NORMAS)}")
            elif "{total}" not in rot["contagem"] or "{visiveis}" not in rot["contagem"]:
                errors.append(f"{nome}: rotulos.contagem deve conter {{total}} e {{visiveis}}")
        elif tipo == "cartoes":
            if not _em(v.get("grupo"), grupo_ids):
                errors.append(f"{nome}: grupo {v.get('grupo')!r} não existe em modelo.grupos")
        elif tipo == "lista":
            if not _em(v.get("fonte"), FONTES_LISTA):
                errors.append(f"{nome}: fonte {v.get('fonte')!r} inválida ({sorted(FONTES_LISTA)})")
    for t in VISTAS_UNICAS:
        if por_tipo.get(t, 0) > 1:
            errors.append(f"modelo.vistas: no máximo uma vista do tipo {t!r} (há {por_tipo[t]})")
    return errors


def validate_meta(meta):
    """Identidade do documento (meta.json)."""
    if not isinstance(meta, dict):
        return ["meta: deve ser um objeto"]
    errors = []
    if not (isinstance(meta.get("slug"), str) and RE_SLUG.fullmatch(meta["slug"])):
        errors.append(f"meta.slug {meta.get('slug')!r} inválido (minúsculas, dígitos e hífen; vira prefixo do armazenamento e nome do arquivo exportado)")
    for campo in ("titulo", "icone", "subtitulo"):
        if not _txt(meta.get(campo)):
            errors.append(f"meta: falta '{campo}'")
    if "versao" in meta and not (isinstance(meta["versao"], str) and RE_SEMVER.fullmatch(meta["versao"])):
        errors.append(f"meta.versao {meta['versao']!r} inválida (versionamento semântico: MAJOR.MINOR.PATCH, ex.: 1.0.0)")
    if "idioma" in meta and not (isinstance(meta["idioma"], str) and RE_IDIOMA.fullmatch(meta["idioma"])):
        errors.append(f"meta.idioma {meta['idioma']!r} inválido (código de idioma, ex.: pt-BR, fr, en-GB)")
    if "apresentacao" in meta:
        errors += validate_apresentacao(meta["apresentacao"])
    if "interface" in meta:
        errors += validate_interface(meta["interface"])
    return errors


def validate_interface(itf):
    """meta.interface (opcional): textos da interface que trocam os padrões
    (INTERFACE_PADRAO), por chave, com os mesmos marcadores {…}."""
    if not isinstance(itf, dict):
        return ["meta.interface: deve ser um mapa chave -> texto"]
    errors = []
    for k, v in itf.items():
        if k in INTERFACE_OBSOLETAS:
            print(f"aviso: meta.interface.{k} está obsoleta e é ignorada; use {INTERFACE_OBSOLETAS[k]}", file=sys.stderr)
        elif k not in INTERFACE_PADRAO:
            errors.append(f"meta.interface: chave desconhecida {k!r} (as válidas estão em INTERFACE_PADRAO, no build.py)")
        elif not _txt(v):
            errors.append(f"meta.interface.{k}: texto vazio")
        elif sorted(RE_MARCADOR.findall(v)) != sorted(RE_MARCADOR.findall(INTERFACE_PADRAO[k])):
            errors.append(f"meta.interface.{k}: precisa dos marcadores {sorted(set(RE_MARCADOR.findall(INTERFACE_PADRAO[k])))} e só deles")
    return errors


def validate_apresentacao(a):
    """meta.apresentacao (opcional): o texto mostrado na primeira visita (e em
    "Sobre este documento"): {titulo, paragrafos[], links[{rotulo, url}], botao}."""
    nome = "meta.apresentacao"
    if not isinstance(a, dict):
        return [f"{nome}: deve ser um objeto"]
    errors = [f"{nome}: falta '{k}'" for k in ("titulo", "botao") if not _txt(a.get(k))]
    ps = a.get("paragrafos")
    if not (isinstance(ps, list) and ps and all(_txt(p) for p in ps)):
        errors.append(f"{nome}.paragrafos: deve ser uma lista não vazia de textos")
    links = a.get("links", [])
    if not isinstance(links, list):
        errors.append(f"{nome}.links: deve ser uma lista")
    else:
        for i, l in enumerate(links):
            if not (isinstance(l, dict) and _txt(l.get("rotulo")) and isinstance(l.get("url"), str) and re.match(r"https?://", l["url"])):
                errors.append(f"{nome}.links[{i}]: precisa de 'rotulo' e de 'url' http(s)")
    return errors


def validate(seed):
    """Referential-integrity checks across the bloco/norma relations.

    bloco.grupo, bloco.sistemas and norma.elos are relations stored as ids on
    each record; the sets of valid ids come from modelo.json. A list is just
    strings to Python, so nothing stops a typo'd id from compiling — this
    function is what catches it instead, at build time rather than as a
    silently-empty drawer the user finds by clicking around.

    siglas is a dict keyed by the exact acronym text the page matches against
    (template.html builds one case-sensitive regex straight from these keys),
    so a blank key or a missing expansion would silently show an empty or
    broken tooltip instead of failing the build.
    """
    errors = []

    ids = [b["id"] for b in seed["blocos"]]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        errors.append(f"blocos com id duplicado: {sorted(dupes)}")

    errors += validate_meta(seed["meta"])
    modelo = seed["modelo"]
    errors += validate_modelo(modelo, set(ids))

    def ids_de(nome):  # só ids que são texto (um id malformado já foi reportado por validate_modelo)
        if isinstance(modelo, dict) and isinstance(modelo.get(nome), list):
            return {i for i in _ids(modelo[nome]) if isinstance(i, str)}
        return set()

    grupo_ids, sistema_ids, elo_ids = ids_de("grupos"), ids_de("sistemas"), ids_de("elos")

    for b in seed["blocos"]:
        if not _em(b["grupo"], grupo_ids):
            errors.append(f"bloco {b['id']!r}: grupo desconhecido {b['grupo']!r}")
        for sid in b.get("sistemas", []):
            if not _em(sid, sistema_ids):
                errors.append(f"bloco {b['id']!r}: sistema desconhecido {sid!r}")

    for i, n in enumerate(seed["normas"]):
        for eid in n.get("elos", []):
            if not _em(eid, elo_ids):
                errors.append(f"norma #{i} ({n.get('titulo')!r}): elo desconhecido {eid!r}")

    for sigla, info in seed.get("siglas", {}).items():
        if not sigla.strip():
            errors.append("siglas: chave vazia ou só espaços")
        if not isinstance(info, dict) or not info.get("expansao", "").strip():
            errors.append(f"sigla {sigla!r}: falta 'expansao' (não vazia)")
        url = info.get("url") if isinstance(info, dict) else None
        if url and not (url.startswith("http://") or url.startswith("https://")):
            errors.append(f"sigla {sigla!r}: url {url!r} não parece um link http(s)")

    if errors:
        raise SystemExit("Falhas de integridade referencial:\n  - " + "\n  - ".join(errors))


# ---------- XML (Fase 7): conversão sem perdas JSON <-> documento.xml ----------
# Regra genérica: chave JSON = elemento de mesmo nome; texto = conteúdo do
# elemento. As exceções são declaradas aqui, por CAMINHO (chaves separadas por
# ponto, sem índices de lista) — um caminho novo que não esteja nestas tabelas
# derruba a conversão com mensagem, em vez de virar algo ambíguo:
#   LISTAS  caminho -> nome de cada item (invólucro vazio = lista vazia)
#   BOOLS   caminhos booleanos (true/false)
#   MAPAS   caminho -> (nome do item, atributo com a chave) — as siglas e meta.interface
XML_LISTAS = {
    "meta.margem": "p", "meta.apresentacao.paragrafos": "p", "meta.apresentacao.links": "link",
    "modelo.grupos": "grupo", "modelo.sistemas": "sistema", "modelo.elos": "elo",
    "modelo.elos.apelidos": "apelido", "modelo.vistas": "vista",
    "modelo.vistas.componentes": "componente", "modelo.vistas.ordemEsferas": "esfera",
    "blocos": "bloco", "blocos.secoes": "secao", "blocos.secoes.itens": "item",
    "blocos.sistemas": "sistema", "normas": "norma", "normas.elos": "elo", "notas": "nota",
}
XML_BOOLS = {"modelo.grupos.sequencial", "modelo.grupos.raia", "blocos.secoes.margem"}
XML_MAPAS = {"siglas": ("sigla", "chave"), "meta.interface": ("rotulo", "chave")}


def _filho(caminho, k):
    """Caminho da chave k dentro do objeto em `caminho` (um item de lista termina em "[]")."""
    return (caminho[:-2] if caminho.endswith("[]") else caminho) + "." + k


def json_para_xml(seed):
    """dict do documento (as 6 partes de DOMAINS) -> texto XML indentado."""
    import xml.etree.ElementTree as ET

    def put(pai, nome, valor, caminho):
        e = ET.SubElement(pai, nome)
        if caminho in XML_MAPAS:
            item, attr = XML_MAPAS[caminho]
            for k, v in valor.items():
                put(e, item, v, caminho + "." + item).set(attr, k)
        elif caminho in XML_LISTAS:
            if not isinstance(valor, list):
                raise SystemExit(f"XML: {caminho} deveria ser uma lista")
            for v in valor:
                put(e, XML_LISTAS[caminho], v, caminho + "[]")
        elif caminho in XML_BOOLS:
            if not isinstance(valor, bool):
                raise SystemExit(f"XML: {caminho} deveria ser true/false")
            e.text = "true" if valor else "false"
        elif isinstance(valor, dict):
            for k, v in valor.items():
                put(e, k, v, _filho(caminho, k))
        elif isinstance(valor, str):
            e.text = valor
        else:
            raise SystemExit(f"XML: tipo não previsto em {caminho}: {type(valor).__name__} (declare em XML_LISTAS/XML_BOOLS)")
        return e

    raiz = ET.Element("documento")
    for parte in DOMAINS:
        put(raiz, parte, seed[parte], parte)
    ET.indent(raiz, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(raiz, encoding="unicode") + "\n"


def xml_para_json(texto):
    """texto XML -> dict do documento (inverso exato de json_para_xml)."""
    import xml.etree.ElementTree as ET

    def get(e, caminho):
        if caminho in XML_MAPAS:
            item, attr = XML_MAPAS[caminho]
            out = {}
            for f in e:
                if f.tag != item or f.get(attr) is None:
                    raise SystemExit(f"XML: em {caminho}, esperado <{item} {attr}=\"…\">, achado <{f.tag}>")
                out[f.get(attr)] = get(f, caminho + "." + item)
            return out
        if caminho in XML_LISTAS:
            item = XML_LISTAS[caminho]
            for f in e:
                if f.tag != item:
                    raise SystemExit(f"XML: em {caminho}, esperado <{item}>, achado <{f.tag}>")
            return [get(f, caminho + "[]") for f in e]
        if caminho in XML_BOOLS:
            if (e.text or "") not in ("true", "false"):
                raise SystemExit(f"XML: {caminho} deve ser true ou false")
            return e.text == "true"
        if len(e):
            out = {}
            for f in e:
                if f.tag in out:
                    raise SystemExit(f"XML: <{f.tag}> repetido em {caminho}")
                out[f.tag] = get(f, _filho(caminho, f.tag))
            return out
        return e.text or ""

    raiz = ET.fromstring(texto)
    if raiz.tag != "documento" or [f.tag for f in raiz] != list(DOMAINS):
        raise SystemExit("XML: a raiz deve ser <documento> com " + ", ".join(f"<{d}>" for d in DOMAINS) + ", nesta ordem")
    return {f.tag: get(f, f.tag) for f in raiz}


def validar_xsd(xml_path, xsd_path=None):
    """Valida o XML contra documento.xsd com o xmllint (libxml2). Devolve a lista de erros."""
    import shutil
    import subprocess
    xsd_path = xsd_path or os.path.join(HERE, "documento.xsd")
    if not shutil.which("xmllint"):
        raise SystemExit("xmllint não encontrado: instale libxml2 (ex.: apt install libxml2-utils; macOS já traz)")
    r = subprocess.run(["xmllint", "--noout", "--schema", xsd_path, xml_path], capture_output=True, text=True)
    if r.returncode == 0:
        return []
    return [ln for ln in r.stderr.splitlines() if ln.strip() and not ln.endswith(" validates")]


DOC_PADRAO = os.path.join(HERE, "documento.xml")


def ler_documento(xml_path):
    """Lê, converte e valida (regras em Python e XSD) um documento.xml."""
    with open(xml_path, encoding="utf-8") as f:
        seed = xml_para_json(f.read())
    validate(seed)
    erros = validar_xsd(xml_path)
    if erros:
        raise SystemExit(f"{xml_path} não passa em documento.xsd:\n  " + "\n  ".join(erros[:20]))
    return seed


def outros_idiomas(xml_path):
    """As traduções de um documento: os arquivos <nome>.<idioma>.xml ao lado de
    <nome>.xml (ex.: documento.fr.xml ao lado de documento.xml), em ordem."""
    pasta, nome = os.path.split(xml_path)
    base = nome[:-4] if nome.endswith(".xml") else nome
    achados = []
    for f in sorted(os.listdir(pasta or ".")):
        meio = f[len(base) + 1:-4] if f.startswith(base + ".") and f.endswith(".xml") else ""
        if RE_IDIOMA.fullmatch(meio):
            achados.append((meio, os.path.join(pasta, f)))
    return achados


def estrutura(seed):
    """O esqueleto que as traduções de um documento têm de compartilhar: ids,
    ligações, cores, contagens e fontes — tudo menos os textos (e as siglas,
    que são um glossário de cada idioma)."""
    m = seed["modelo"]
    return {
        "slug": seed["meta"]["slug"], "versao": seed["meta"].get("versao"),
        "grupos": [(g["id"], g["cor"], g.get("raia"), g.get("sequencial"), g.get("filtroElo")) for g in m["grupos"]],
        "sistemas": [x["id"] for x in m["sistemas"]],
        "elos": [(e["id"], e["tipo"]) for e in m["elos"]],
        "vistas": [(v["id"], v["tipo"], v.get("grupo"), v.get("fonte"), v.get("componentes")) for v in m["vistas"]],
        "blocos": [(b["id"], b["grupo"], b.get("sistemas", []), [(bool(x.get("margem")), len(x["itens"])) for x in b["secoes"]]) for b in seed["blocos"]],
        "normas": [(n.get("fonte"), n.get("elos", []), n.get("status")) for n in seed["normas"]],
        "notas": len(seed["notas"]),
    }


def conferir_traducao(principal, traducao, nome):
    """Erro se a tradução não tem a mesma estrutura do documento principal."""
    a, b = estrutura(principal), estrutura(traducao)
    difs = []
    for k in a:
        if a[k] == b[k]:
            continue
        if isinstance(a[k], list) and len(a[k]) == len(b[k]):
            i = next(i for i, (x, y) in enumerate(zip(a[k], b[k])) if x != y)
            difs.append(f"{k} #{i + 1}: {a[k][i]!r} no principal, {b[k][i]!r} na tradução")
        elif isinstance(a[k], list):
            difs.append(f"{k}: {len(a[k])} no principal, {len(b[k])} na tradução")
        else:
            difs.append(f"{k}: {a[k]!r} no principal, {b[k]!r} na tradução")
    if difs:
        raise SystemExit(f"{nome}: a tradução não tem a mesma estrutura do documento principal "
                         "(só os textos podem mudar):\n  - " + "\n  - ".join(difs))


def build(admin=False, xml_path=DOC_PADRAO):
    with open(os.path.join(HERE, "template.html"), encoding="utf-8") as f:
        template = f.read()

    # Fonte única dos dados: um documento.xml (Fase 7; qual, desde a Fase 8, é
    # parâmetro: o motor serve a qualquer documento). Primeiro a conversão
    # (estrutura), depois as regras em Python (mensagens em português), por fim
    # o XSD (tipos, enumerações e referências) — erros de qualquer etapa param o build.
    seed = ler_documento(xml_path)

    # Traduções (documento.<idioma>.xml ao lado): cada uma é um documento
    # completo, com o mesmo esqueleto do principal; todas vão para a mesma
    # página, que escolhe o idioma ao abrir (ver escolherVariante no template).
    idioma = seed["meta"].get("idioma", IDIOMA_PADRAO)
    sementes = [(idioma, seed)]
    for sufixo, caminho in outros_idiomas(xml_path):
        t = ler_documento(caminho)
        if t["meta"].get("idioma") != sufixo:
            raise SystemExit(f"{caminho}: meta.idioma deve ser {sufixo!r} (o idioma do nome do arquivo)")
        if any(sufixo == i for i, _ in sementes):
            raise SystemExit(f"{caminho}: o idioma {sufixo!r} já é o do documento principal")
        conferir_traducao(seed, t, caminho)
        sementes.append((sufixo, t))

    variantes = []
    for idioma_v, s in sementes:
        s_json = json.dumps(s, ensure_ascii=False)
        # Hash do CONTEÚDO (não um timestamp): dois builds com os mesmos dados
        # geram a mesma versão, então reconstruir o site sem mudar nada em
        # meta/modelo/blocos/normas/notas/siglas não invalida à toa o que já estiver
        # salvo no navegador de quem visitou antes. template.html (init()) usa
        # isto pra saber se uma cópia salva no localStorage/db já está
        # desatualizada em relação ao conteúdo que este build publica.
        versao = hashlib.sha256(s_json.encode("utf-8")).hexdigest()[:12]
        nome = s["meta"].get("interface", {}).get("nomeIdioma") or (INTERFACE_PADRAO["nomeIdioma"] if idioma_v == IDIOMA_PADRAO else idioma_v)
        variantes.append('{"idioma": %s, "nome": %s, "versao": "%s", "semente": %s}' % (
            json.dumps(idioma_v), json.dumps(nome, ensure_ascii=False), versao, s_json))

    def inject(tpl, placeholder, value):
        count = tpl.count(placeholder)
        if count != 1:
            raise SystemExit(f"expected exactly 1 occurrence of {placeholder!r}, found {count}")
        return tpl.replace(placeholder, value, 1)

    template = inject(template, "__VARIANTES__", "[" + ", ".join(variantes) + "]")
    # Build de administração (--admin): mesmo documento, mesmos dados e mesma
    # SEED_VERSION; só a interface oferece a mais Importar e a edição estrutural.
    template = inject(template, "__ADMIN__", "true" if admin else "false")
    # as regras de conversão para XML, para a página exportar documento.xml idêntico ao deste build
    # os textos padrão da interface (os do documento, se houver, vêm em meta.interface) e o idioma da página
    template = inject(template, "__INTERFACE_PADRAO__", json.dumps(INTERFACE_PADRAO, ensure_ascii=False))
    template = inject(template, "__IDIOMA__", html.escape(idioma, quote=True))
    tabelas = {"listas": XML_LISTAS, "bools": sorted(XML_BOOLS), "mapas": XML_MAPAS, "dominios": list(DOMAINS)}
    template = inject(template, "__XML_TABELAS__", json.dumps(tabelas, ensure_ascii=False))

    # Identidade no <head> (título da aba, descrição e favicon). Vem do meta.json
    # e é escapada aqui; em runtime o template também atualiza document.title
    # a partir de state.meta.titulo.
    meta = seed["meta"]
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'>"
           f"<text y='.9em' font-size='90'>{html.escape(meta['icone'], quote=False)}</text></svg>")
    favicon = "data:image/svg+xml," + urllib.parse.quote(svg, safe="/:='")
    template = inject(template, "__TITULO__", html.escape(meta["titulo"], quote=False))
    template = inject(template, "__DESCRICAO__", html.escape(meta["subtitulo"], quote=True))
    template = inject(template, "__FAVICON__", html.escape(favicon, quote=True))
    return template


def de_json(json_path, destino=DOC_PADRAO):
    """Grava no documento.xml (destino) o conteúdo de um JSON exportado pela
    página (ex.: depois de adotar propostas no build de administração). Só o
    substitui se o resultado passar nas regras em Python e no XSD."""
    with open(json_path, encoding="utf-8") as f:
        obj = json.load(f)
    if not isinstance(obj, dict) or any(d not in obj for d in DOMAINS):
        raise SystemExit("o JSON precisa ter " + ", ".join(DOMAINS))
    seed = {d: obj[d] for d in DOMAINS}
    validate(seed)
    tmp = destino + ".novo"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json_para_xml(seed))
    erros = validar_xsd(tmp)
    if erros:
        os.remove(tmp)
        raise SystemExit("o conteúdo não passa em documento.xsd (documento.xml não foi alterado):\n  " + "\n  ".join(erros[:20]))
    os.replace(tmp, destino)
    print(f"wrote {destino}")


if __name__ == "__main__":
    # uso: python3 build.py [--doc documento.xml] [--admin] [saída]
    #      python3 build.py [--doc documento.xml] --de-json exportado.json
    # Sem --doc, usa o documento.xml ao lado deste script. Sem saída, escreve
    # <slug>.html (ou <slug>-admin.html) na pasta do documento.
    args = sys.argv[1:]
    doc = DOC_PADRAO
    if "--doc" in args:
        i = args.index("--doc")
        if i + 1 >= len(args):
            raise SystemExit("--doc precisa do caminho de um documento.xml")
        doc = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    if not os.path.isfile(doc):
        raise SystemExit(f"documento não encontrado: {doc}\n"
                         "indique qual montar: python3 build.py --doc caminho/documento.xml")
    if args[:1] == ["--de-json"] and len(args) == 2:
        de_json(args[1], doc)
        sys.exit(0)
    admin = "--admin" in args
    args = [a for a in args if a != "--admin"]
    if args:
        out_path = args[0]
    else:
        with open(doc, encoding="utf-8") as f:
            slug = xml_para_json(f.read())["meta"]["slug"]
        out_path = os.path.join(os.path.dirname(doc), slug + ("-admin" if admin else "") + ".html")
    html = build(admin, doc)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"wrote {out_path} ({len(html)} chars)")
