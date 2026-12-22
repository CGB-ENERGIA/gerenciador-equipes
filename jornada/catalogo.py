"""Equipes da escala da Jornada: ciclo do tipo e data de início.

Ficam na jornada_docs (coleção 'cic' e documento tp/cfg), onde a tela da
Jornada lê. As regras de nome repetem tkey e grupoDe do motor da Jornada (motor.js).
tests/test_catalogo.py acusa diferença na lista de ciclos.
"""

import json
import re
import unicodedata

from sqlalchemy import text

from he import he_regras as regras
from jornada import jornada_escopo as escopos

# os ciclos que o motor da Jornada traz; os demais vêm da coleção 'cic'
CICLOS_PADRAO = ("12x36", "5x2-SD", "DS-SEG", "SS-ROD", "SS-QZ", "PL16-4x2", "PL16-6S", "PL8-2x1", "PL8-4x2")
CICLO_COMUM = "5x2-SD"
CICLO_DO_TIPO = {"emerg 16h": "PL16-4x2", "emerg 8h": "PL8-2x1"}
ADMINISTRATIVO = "ADMINISTRATIVO"


def normal(texto):
    """O nrm da tela: sem acento, minúsculas, só letras, números e um espaço."""
    sem = "".join(c for c in unicodedata.normalize("NFD", str(texto or "")) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", sem.lower())).strip()


def chave_do_tipo(tipo):
    return normal(tipo).replace(" ", "_") or "sem_tipo"


def grupo_de(pessoa):
    """(tipo, 'base|equipe') como a Jornada agrupa: turnos M e T juntos,
    administrativos pelo responsável."""
    base = pessoa.get("base_origem", pessoa.get("base")) or ""
    if pessoa.get("indireto"):
        tipo, equipe = ADMINISTRATIVO, pessoa.get("supervisor") or escopos.SEM_RESPONSAVEL
    else:
        tipo, equipe = pessoa.get("tipo_equipe") or "", pessoa.get("equipe") or ""
    if equipe.lower().startswith("folguista"):
        return tipo, f"{base}|FOLGUISTA {tipo.upper()}"
    return tipo, f"{base}|" + re.sub(r"[MT]$", "", equipe.upper())


def _doc(valor):
    return json.loads(valor) if isinstance(valor, str) else valor


def ler(session):
    """(ids dos ciclos, configuração tp/cfg)."""
    ciclos, cfg = set(CICLOS_PADRAO), {}
    for col, identificador, dados in session.execute(text(
        "select col, id, data from jornada_docs where col = 'cic' or (col = 'tp' and id = 'cfg')"
    )):
        dados = _doc(dados) or {}
        if col == "tp":
            cfg = dados.get("t") or {}
        elif dados.get("excl"):
            ciclos.discard(identificador)
        else:
            ciclos.add(identificador)
    return ciclos, cfg


def ciclo_do_tipo(cfg, ciclos, tipo):
    escolhido = (cfg.get(chave_do_tipo(tipo)) or {}).get("ciclo")
    if escolhido in ciclos:
        return escolhido
    return CICLO_DO_TIPO.get(normal(tipo), CICLO_COMUM)


def inicio_do_grupo(cfg):
    """{'base|equipe' normalizado: data} a partir das chaves 'ini|...'."""
    return {
        escopos._chave_normal(k[4:]): v.get("ini")
        for k, v in cfg.items() if k.startswith("ini|") and v and v.get("ini")
    }


def equipes(pessoas, ciclos, cfg):
    """Uma linha por equipe da escala, com o ciclo do tipo e a data de início."""
    inicios = inicio_do_grupo(cfg)
    saida = {}
    for p in pessoas:
        tipo, grupo = grupo_de(p)
        base, _, equipe = grupo.partition("|")
        linha = saida.setdefault(grupo, {
            "grupo": grupo, "base": regras.padronizar_base(base), "equipe": equipe, "tipo": tipo,
            "ciclo": ciclo_do_tipo(cfg, ciclos, tipo),
            "inicio": inicios.get(escopos._chave_normal(grupo)), "pessoas": 0})
        linha["pessoas"] += 1
    return sorted(saida.values(), key=lambda x: (x["base"], x["equipe"]))


def gravar_cfg(session, chaves, autor):
    """Acrescenta chaves em tp/cfg sem mexer nas outras."""
    if not chaves:
        return
    valores = {"dados": json.dumps({"t": chaves}, ensure_ascii=False), "por": autor}
    if session.get_bind().dialect.name == "postgresql":
        novo = "jornada_merge(jornada_docs.data, excluded.data)"
        parametro = "cast(:dados as jsonb)"
    else:  # SQLite dos testes
        atual = session.execute(text("select data from jornada_docs where col = 'tp' and id = 'cfg'")).first()
        junto = {**((_doc(atual[0]) or {}).get("t") or {}), **chaves} if atual else chaves
        session.execute(text("delete from jornada_docs where col = 'tp' and id = 'cfg'"))
        session.execute(text("insert into jornada_docs (col, id, data, atualizado_por) values ('tp', 'cfg', :dados, :por)"),
                        {"dados": json.dumps({"t": junto}, ensure_ascii=False), "por": autor})
        return
    session.execute(text(
        f"""insert into jornada_docs (col, id, data, atualizado_por) values ('tp', 'cfg', {parametro}, :por)
            on conflict (col, id) do update set data = {novo},
              atualizado_por = excluded.atualizado_por, atualizado_em = now()"""), valores)


def gravar_inicio(session, grupos, dia, autor):
    """Data em que a equipe começa o dia 1 do ciclo. Aproveita a chave que já
    existe para o grupo, mesmo escrita com outra acentuação."""
    _, cfg = ler(session)
    existentes = {escopos._chave_normal(x[4:]): x for x in cfg if x.startswith("ini|")}
    chaves = {existentes.get(escopos._chave_normal(g), f"ini|{g}"): {"ini": dia} for g in grupos}
    gravar_cfg(session, chaves, autor)
    return chaves
