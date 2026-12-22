"""Cadastros da Jornada: feriados, férias (que também alimentam Folgas e
Férias) e o início da escala de cada equipe.

    GET  /api/cadastros          feriados, lançamentos e as pessoas da conta
    POST /api/cadastros {acao}   feriado, excluir_feriado   (configurar_jornada)
                                 ausencia, excluir_ausencia, inicio (editar_escala)

Ficam na folgas_docs (colunas 'feriado' e 'ausencia'). A Jornada os lê como as
coleções 'fer' e 'aus' de /api/jornada, sem cópia.
"""

import hashlib
import json

from flask import Blueprint, request

import auth
from jornada import catalogo
from ferias import folgas
from he import he_regras as regras
from jornada import jornada_escopo as escopos
from jornada import jornada_he as nucleo
from database.database import SessionLocal

bp = Blueprint("cadastros", __name__)

# Nacionais e estadual já conhecidos; excluir um deles grava a marca 'excl'
FERIADOS_PADRAO = (
    ("2026-12-25", "Natal"),
    ("2027-01-01", "Confraternização Universal"),
    ("2027-03-26", "Sexta-feira Santa"),
    ("2027-04-21", "Tiradentes"),
    ("2027-05-01", "Dia do Trabalho"),
    ("2027-07-28", "Adesão do Maranhão à Independência (estadual)"),
    ("2027-09-07", "Independência"),
    ("2027-10-12", "Nossa Senhora Aparecida"),
    ("2027-11-02", "Finados"),
    ("2027-11-15", "Proclamação da República"),
    ("2027-11-20", "Consciência Negra"),
    ("2027-12-25", "Natal"),
    ("2028-01-01", "Confraternização Universal"),
)


def lista_feriados(guardados):
    """A lista que vale: os padrão, mais os lançados, menos os excluídos."""
    todos = {f"{dia}|Todas": {"data": dia, "base": "Todas", "desc": desc} for dia, desc in FERIADOS_PADRAO}
    for identificador, doc in (guardados or {}).items():
        if doc.get("excl"):
            todos.pop(identificador, None)
        else:
            todos[identificador] = doc
    return sorted(todos.values(), key=lambda f: (f["data"], f["base"]))


def lista_ausencias(guardadas, chapas=None):
    """'chapas' é o escopo da conta (None = todas)."""
    return sorted(
        ({"id": i, **a} for i, a in (guardadas or {}).items() if escopos.no_escopo(chapas, a["chapa"])),
        key=lambda a: (a["inicio"], a["chapa"]),
    )


def para_a_jornada(session, usuario, col):
    """{docs, v} no formato das coleções da Jornada."""
    if col == "fer":
        itens = [{"id": f"{f['data']}|{f['base']}", **f} for f in lista_feriados(folgas.ler_colecao(session, "feriado"))]
    else:
        escopo = nucleo._escopo(session, usuario, False)
        itens = lista_ausencias(folgas.ler_colecao(session, "ausencia"), escopo)
    docs = [{"id": x["id"], "data": x} for x in itens]
    versao = hashlib.md5(json.dumps(docs, sort_keys=True).encode("utf-8")).hexdigest()
    return {"docs": docs, "v": versao}


# ------------------------------------------------------------
# Gravações
# ------------------------------------------------------------

def ausencia(session, c, usuario):
    chapa, tipo = regras.texto(c.get("chapa"), 20), c.get("tipo")
    inicio, fim = folgas._data(c, "inicio"), folgas._data(c, "fim")
    if tipo not in folgas.TIPOS_DE_AUSENCIA:
        raise folgas.Recusa("Tipo de ausência inválido.")
    if fim < inicio:
        raise folgas.Recusa("O fim não pode ser antes do início.")
    folgas._exigir_pessoas(session, usuario, [chapa])
    identificador = f"{chapa}|{inicio}|{tipo}"
    doc = {"chapa": chapa, "tipo": tipo, "inicio": inicio, "fim": fim}
    antes = folgas.ler_um(session, "ausencia", identificador)
    # quem não manda o abono (a tela da Jornada) não apaga o que estava marcado
    if tipo == "FER" and (c["abono"] if "abono" in c else (antes or {}).get("abono")):
        if not folgas.cabe_abono(inicio, fim):
            raise folgas.Recusa("Com abono, as férias têm no máximo 20 dias (os outros 10 são vendidos).")
        doc["abono"] = True
    folgas.gravar(session, "ausencia", identificador, doc, usuario["nome"])
    registros = [folgas._registrar(usuario, "ausencia", identificador, antes, doc)]
    # reprogramação: as férias que estavam marcadas saem, para não ficarem duas na pessoa
    anterior = regras.texto(c.get("substitui"), 80)
    if anterior and anterior != identificador:
        velho = folgas.ler_um(session, "ausencia", anterior)
        if velho and velho.get("chapa") == chapa and velho.get("tipo") == tipo == "FER":
            folgas.apagar(session, "ausencia", anterior)
            registros.append(folgas._registrar(usuario, "excluir_ausencia", anterior, velho))
    return registros


def excluir_ausencia(session, c, usuario):
    identificador = regras.texto(c.get("id"), 80)
    antes = folgas.ler_um(session, "ausencia", identificador)
    if not antes:
        raise folgas.Recusa("Lançamento não encontrado.", 404)
    folgas._exigir_pessoas(session, usuario, [antes["chapa"]])
    folgas.apagar(session, "ausencia", identificador)
    return [folgas._registrar(usuario, "excluir_ausencia", identificador, antes)]


def feriado(session, c, usuario):
    dia, base = folgas._data(c, "data"), regras.texto(c.get("base"), 80) or "Todas"
    doc = {"data": dia, "base": base, "desc": regras.texto(c.get("desc"), 120)}
    folgas.gravar(session, "feriado", f"{dia}|{base}", doc, usuario["nome"])
    return [folgas._registrar(usuario, "feriado", f"{dia}|{base}", depois=doc)]


def excluir_feriado(session, c, usuario):
    dia, base = folgas._data(c, "data"), regras.texto(c.get("base"), 80)
    identificador = f"{dia}|{base}"
    antes = folgas.ler_um(session, "feriado", identificador)
    padrao = base == "Todas" and dia in {d for d, _ in FERIADOS_PADRAO}
    if padrao and not (antes or {}).get("excl"):
        folgas.gravar(session, "feriado", identificador, {"data": dia, "base": base, "excl": True}, usuario["nome"])
    elif antes and not antes.get("excl"):
        folgas.apagar(session, "feriado", identificador)
    else:
        raise folgas.Recusa("Feriado não encontrado.", 404)
    return [folgas._registrar(usuario, "excluir_feriado", identificador, antes)]


def inicio(session, c, usuario):
    # data vazia apaga o início (a tela da Jornada grava "" do mesmo jeito)
    grupo = regras.texto(c.get("grupo"), 200)
    dia = folgas._data(c, "inicio") if c.get("inicio") else ""
    membros = [p["chapa"] for p in folgas.roster(session) if catalogo.grupo_de(p)[1] == grupo]
    escopo = folgas._escopo(session, usuario)
    if not membros or not any(escopos.no_escopo(escopo, x) for x in membros):
        raise folgas.Recusa(f"{nucleo.FORA_DO_ESCOPO}.", 403)
    catalogo.gravar_inicio(session, [grupo], dia, usuario["nome"])
    return [folgas._registrar(usuario, "inicio", grupo, depois={"inicio": dia})]


def lista_equipes(session, pessoas):
    return catalogo.equipes(pessoas, *catalogo.ler(session))


ACOES = {
    "inicio": (inicio, auth.EDITAR_ESCALA),
    "ausencia": (ausencia, auth.EDITAR_ESCALA),
    "excluir_ausencia": (excluir_ausencia, auth.EDITAR_ESCALA),
    "feriado": (feriado, auth.CONFIGURAR_JORNADA),
    "excluir_feriado": (excluir_feriado, auth.CONFIGURAR_JORNADA),
}


@bp.route("/api/cadastros", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def dados():
    usuario = auth.usuario_logado()
    session = SessionLocal()
    try:
        escopo = folgas._escopo(session, usuario)
        todos = folgas.roster(session)
        pessoas = [p for p in todos if escopos.no_escopo(escopo, p["chapa"])]
        permissoes = set(usuario.get("permissoes") or ())
        return nucleo.responder({
            "feriados": lista_feriados(folgas.ler_colecao(session, "feriado")),
            "ausencias": lista_ausencias(folgas.ler_colecao(session, "ausencia"), escopo),
            "pessoas": [{k: p[k] for k in ("chapa", "nome", "funcao", "base", "equipe")} for p in pessoas],
            "equipes": lista_equipes(session, pessoas),
            "bases": sorted({p["base"] for p in todos if p["base"]}),
            "pode": {
                "ausencias": auth.EDITAR_ESCALA in permissoes,
                "inicio": auth.EDITAR_ESCALA in permissoes,
                "feriados": auth.CONFIGURAR_JORNADA in permissoes,
            },
        })
    finally:
        session.close()


@bp.route("/api/cadastros", methods=["POST"])
@auth.exige_permissao(auth.VER_JORNADA)
def gravacoes():
    return folgas.executar(ACOES, request.get_json(silent=True))
