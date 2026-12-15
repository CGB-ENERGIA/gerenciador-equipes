"""Ponto Diário: o espelho da Escala do mês com as batidas de cada dia.

    GET /api/ponto-diario?dia=AAAA-MM-DD

Lê as batidas que a aba Horas Extras já carrega (he_batidas), cruza com o
previsto de cada dia e devolve, por pessoa, as batidas, o saldo, os alertas
da CLT (ponto_regras.py) e as sugestões de ajuste para os dias seguintes.
Só leitura. Respeita o escopo da conta, como Folgas e a Jornada.
"""

from collections import Counter
from datetime import date, timedelta

from flask import Blueprint, request

import auth
import jornada_escopo as escopos
import jornada_he as nucleo
import ponto_regras as regras
from database.database import SessionLocal
from folgas import _dia, _escopo, ler_colecao, roster

bp = Blueprint("ponto_diario", __name__)

erro = nucleo.erro
responder = nucleo.responder

JANELA = 8  # dias para trás: a sequência, o descanso entre jornadas e a rotina da pessoa


def _data(valor):
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _ler(session, de, ate, chapas):
    return nucleo.consulta_posicional(
        session,
        """select chapa, data, batidas, previsto, hbase, htrab from he_batidas
            where data between $1::date and $2::date and chapa = any($3::text[])
            order by chapa, data""",
        [de, ate, chapas],
    )


def montar(pessoas, linhas, dia, limites=regras.LIMITES, ausentes=None):
    """Junta quem é a pessoa, o que bateu e o que a CLT diz, no dia pedido.
    'ausentes' é {chapa normalizada: tipo} de quem está de férias ou afastado
    no dia: não bater o ponto, nesse caso, não é falta."""
    ausentes = ausentes or {}
    por_chapa = {}
    for r in linhas:
        por_chapa.setdefault(escopos.chp(r["chapa"]), []).append({
            "data": r["data"], "p": list(r["batidas"] or []),
            "s": list(r["previsto"] or [0, 0, 0, 0]), "hb": r["hbase"], "ht": r["htrab"],
        })

    saida, resumo = [], Counter()
    for pessoa in pessoas:
        dias = por_chapa.get(escopos.chp(pessoa["chapa"]))
        if not dias:
            continue
        achados = regras.analisar(dias, limites)
        lista = regras.ajustar_viradas(dias, limites)
        ajustados = {d["data"]: d for d in lista}
        d = ajustados.get(dia)
        if d is None:
            continue
        ht = regras.horas(d)
        ausencia = ausentes.get(escopos.chp(pessoa["chapa"]))
        alertas = [a for a in achados.get(dia, []) if not (ausencia and a["codigo"] == "sem_batida")]
        for a in alertas:
            resumo[a["codigo"]] += 1
        saida.append({
            "chapa": pessoa["chapa"], "nome": pessoa["nome"], "funcao": pessoa["funcao"],
            "base": pessoa["base"], "setor": pessoa["setor"], "coordenador": pessoa["coordenador"],
            "supervisor": pessoa["supervisor"], "equipe": pessoa["equipe"],
            "batidas": d["p"], "previsto": d["s"], "base_do_dia": d["hb"],
            "trabalhado": ht if d["p"] else None,
            "saldo": ht - d["hb"] if d["p"] and d["hb"] is not None else None,
            "alertas": alertas, "ausencia": ausencia,
            "sugestoes": regras.sugestoes([x for x in lista if x["data"] <= dia], limites),
            "historico": [
                {"data": x["data"].isoformat(), "batidas": x["p"], "previsto": x["s"],
                 "ht": regras.horas(x), "alertas": [a["codigo"] for a in achados.get(x["data"], [])]}
                for x in sorted(ajustados.values(), key=lambda x: x["data"])
            ],
        })
    return saida, resumo


@bp.route("/api/ponto-diario", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def dados():
    usuario = auth.usuario_logado()
    session = SessionLocal()
    try:
        escopo = _escopo(session, usuario)
        pessoas = [p for p in roster(session, com_livres=True) if escopos.no_escopo(escopo, p["chapa"])]
        periodo = nucleo.consulta_posicional(session, "select min(data) as de, max(data) as ate from he_batidas")[0]
        if not periodo["ate"]:
            return responder({"dia": None, "de": None, "ate": None, "pessoas": [], "resumo": {}, "limites": regras.LIMITES})
        dia = _data(request.args.get("dia")) or periodo["ate"]
        if not periodo["de"] <= dia <= periodo["ate"]:
            return erro("Não há batidas carregadas neste dia.", 400)

        # a chapa do ponto pode vir sem os zeros à esquerda: pede as duas formas
        chapas = {c for p in pessoas for c in (p["chapa"], escopos.chp(p["chapa"]))}
        linhas = _ler(session, dia - timedelta(days=JANELA), dia + timedelta(days=1), sorted(chapas))
        # o dia seguinte só serve para a saída da madrugada; não vira linha da tela
        ausentes = {
            escopos.chp(a["chapa"]): a["tipo"]
            for a in ler_colecao(session, "ausencia").values()
            if _dia(a["inicio"]) <= dia <= _dia(a["fim"])
        }
        saida, resumo = montar(pessoas, linhas, dia, ausentes=ausentes)
        saida.sort(key=lambda x: (-sum(a["nivel"] == "grave" for a in x["alertas"]), -len(x["alertas"]), x["nome"]))
        return responder({
            "dia": dia.isoformat(), "de": periodo["de"], "ate": periodo["ate"],
            "pessoas": saida, "resumo": dict(resumo), "limites": regras.LIMITES,
            "artigos": regras.ARTIGOS,
        })
    finally:
        session.close()
