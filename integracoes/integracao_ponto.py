"""Integração com o Pegasus: o ponto de uma equipe, só os totais por dia.

    GET /api/integracao/ponto-equipe?prefixo=MA-BCB-O006M&de=AAAA-MM-DD&ate=AAAA-MM-DD

Só leitura. Quem chama manda a chave do Pegasus (variável INTEGRACAO_TOKEN_PEGASUS)
em "Authorization: Bearer <chave>"; é uma chave própria, separada da INTEGRACAO_TOKEN
do módulo Horas Extras, para poder trocar uma sem mexer na outra. Sem a variável
configurada, a rota fica desligada.

A resposta tem SÓ totais da equipe por dia (quantas pessoas bateram, média trabalhada e
horas extras). Nenhum nome, chapa ou horário individual sai daqui.

A hora extra de cada pessoa é o saldo do Ponto Diário (trabalhado menos o previsto do
dia) acima da tolerância de 10 minutos; até a tolerância conta zero, acima dela conta tudo.
A composição usada é a atual da equipe: o Gerenciador não guarda a de dias passados.
"""

import hmac
import os
from datetime import date, timedelta

from flask import Blueprint, jsonify, request

from jornada import jornada_escopo as escopos
from jornada import jornada_he as nucleo
from ponto import ponto_diario
from ponto import ponto_regras as regras
from database.database import SessionLocal
from ferias.folgas import _dia, ler_colecao, roster

bp = Blueprint("integracao_ponto", __name__)

VARIAVEL_DA_CHAVE = "INTEGRACAO_TOKEN_PEGASUS"
MAX_DIAS = 45


def _chave_confere(enviada):
    esperada = os.getenv(VARIAVEL_DA_CHAVE, "")
    if not esperada or not enviada:
        return False
    return hmac.compare_digest(enviada.encode(), esperada.encode())


def _chave_da_requisicao():
    cabecalho = request.headers.get("Authorization", "")
    prefixo = "Bearer "
    return cabecalho[len(prefixo):].strip() if cabecalho.startswith(prefixo) else ""


def da_equipe(pessoas, prefixo):
    """As pessoas cuja equipe tem este prefixo (sem diferenciar maiúsculas nem espaços)."""
    alvo = str(prefixo or "").strip().upper()
    if not alvo:
        return []
    return [p for p in pessoas if str(p.get("equipe") or "").strip().upper() == alvo]


def calcular(pessoas, linhas, previstos, ausentes, de, ate, limites=regras.LIMITES):
    """Por dia de 'de' a 'ate' em que alguém da equipe bateu o ponto: quantas pessoas,
    a média trabalhada e as horas extras (total e por pessoa), tudo em minutos."""
    tolerancia = limites["tolerancia_marcacao"]
    dias = []
    dia = de
    while dia <= ate:
        saida, _ = ponto_diario.montar(pessoas, linhas, dia, limites=limites, ausentes=ausentes, previstos=previstos)
        com_ponto = [p for p in saida if p["trabalhado"] is not None]
        if com_ponto:
            extras = sum(p["saldo"] for p in com_ponto if p["saldo"] is not None and p["saldo"] > tolerancia)
            dias.append({
                "data": dia.isoformat(),
                "pessoas_com_ponto": len(com_ponto),
                "trabalhado_medio_min": round(sum(p["trabalhado"] for p in com_ponto) / len(com_ponto)),
                "extras_total_min": extras,
                "extras_medio_min": round(extras / len(com_ponto)),
            })
        dia += timedelta(days=1)
    return dias


def validar_pedido(prefixo, de, ate):
    """(prefixo, de, ate) ou ValueError. Até MAX_DIAS dias, para a consulta não pesar."""
    prefixo = str(prefixo or "").strip()
    if not prefixo:
        raise ValueError("Informe o prefixo da equipe.")
    try:
        inicio, fim = date.fromisoformat(str(de)), date.fromisoformat(str(ate))
    except ValueError:
        raise ValueError("Informe de e ate no formato AAAA-MM-DD.") from None
    if fim < inicio or (fim - inicio).days + 1 > MAX_DIAS:
        raise ValueError(f"O período vai de 1 a {MAX_DIAS} dias.")
    return prefixo, inicio, fim


def montar_resposta(prefixo, pessoas, dias, ponto_ate, ultima_carga):
    return {
        "equipe": {"prefixo": prefixo, "pessoas": len(pessoas)},
        "ponto_ate": ponto_ate.isoformat() if ponto_ate else None,
        "ultima_carga": ultima_carga,
        "dias": dias,
    }


def _ler_do_banco(session, prefixo, de, ate):
    """(pessoas da equipe, dias calculados, último dia com batida, quando foi a última carga)."""
    pessoas = da_equipe(roster(session), prefixo)
    ponto_ate = nucleo.consulta_posicional(session, "select max(data) as ate from he_batidas")[0]["ate"]
    carga = nucleo.consulta_posicional(
        session, "select max(concluida_em) as quando from he_cargas where tipo = 'batidas' and concluida_em is not null")[0]["quando"]
    ultima_carga = carga.isoformat() if carga else None
    if not pessoas or not ponto_ate:
        return pessoas, [], ponto_ate, ultima_carga
    janela = timedelta(days=ponto_diario.JANELA)
    chapas = sorted({c for p in pessoas for c in (p["chapa"], escopos.chp(p["chapa"]))})
    linhas = ponto_diario._ler(session, de - janela, ate + timedelta(days=1), chapas)
    previstos = ponto_diario.carregar_escala(session, pessoas, de - janela, ate + timedelta(days=1))
    ausentes = {
        escopos.chp(a["chapa"]): a["tipo"]
        for a in ler_colecao(session, "ausencia").values()
        if _dia(a["inicio"]) <= ate and _dia(a["fim"]) >= de
    }
    return pessoas, calcular(pessoas, linhas, previstos, ausentes, de, ate), ponto_ate, ultima_carga


@bp.route("/api/integracao/ponto-equipe", methods=["GET"])
def ponto_equipe():
    if not os.getenv(VARIAVEL_DA_CHAVE):
        return jsonify({"erro": "Integração não configurada."}), 503
    if not _chave_confere(_chave_da_requisicao()):
        return jsonify({"erro": "Chave da integração inválida."}), 401
    try:
        prefixo, de, ate = validar_pedido(request.args.get("prefixo"), request.args.get("de"), request.args.get("ate"))
    except ValueError as motivo:
        return jsonify({"erro": str(motivo)}), 400

    session = SessionLocal()
    try:
        pessoas, dias, ponto_ate, ultima_carga = _ler_do_banco(session, prefixo, de, ate)
        resposta = jsonify(montar_resposta(prefixo, pessoas, dias, ponto_ate, ultima_carga))
        resposta.headers["Cache-Control"] = "no-store"
        return resposta
    except Exception as erro:
        print(f"[ERRO] integracao_ponto.ponto_equipe: {erro}")
        return jsonify({"erro": "Não foi possível montar o ponto da equipe."}), 500
    finally:
        session.close()
