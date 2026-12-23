"""Integração com o Pegasus: o ponto de uma equipe, só os totais por dia.

    GET /api/integracao/ponto-equipe?prefixo=MA-BCB-O006M&de=AAAA-MM-DD&ate=AAAA-MM-DD
    GET /api/integracao/ponto-pessoas?(os mesmos parâmetros)

Só leitura. Quem chama manda a chave do Pegasus (variável INTEGRACAO_TOKEN_PEGASUS)
em "Authorization: Bearer <chave>"; é uma chave própria, separada da INTEGRACAO_TOKEN
do módulo Horas Extras, para poder trocar uma sem mexer na outra. Sem a variável
configurada, a rota fica desligada.

A ponto-equipe tem SÓ totais da equipe por dia (quantas pessoas bateram, média trabalhada
e horas extras), sem nome. A ponto-pessoas abre o mesmo total por pessoa: nome, função,
entrada, saída, trabalhado, intervalo e hora extra de cada dia. Chapa, alertas e motivo de ausência
não saem daqui.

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


def _extra(p, limites):
    """A hora extra da pessoa no dia: o saldo inteiro quando passa da tolerância; senão, zero."""
    return p["saldo"] if p["saldo"] is not None and p["saldo"] > limites["tolerancia_marcacao"] else 0


def _dias_com_ponto(pessoas, linhas, previstos, ausentes, de, ate, limites):
    """(dia, quem bateu o ponto nele), de 'de' a 'ate'. As duas rotas partem daqui: a soma das pessoas é o total."""
    dia = de
    while dia <= ate:
        saida, _ = ponto_diario.montar(pessoas, linhas, dia, limites=limites, ausentes=ausentes, previstos=previstos)
        yield dia, [p for p in saida if p["trabalhado"] is not None]
        dia += timedelta(days=1)


def calcular(pessoas, linhas, previstos, ausentes, de, ate, limites=regras.LIMITES):
    """Por dia de 'de' a 'ate' em que alguém da equipe bateu o ponto: quantas pessoas,
    a média trabalhada e as horas extras (total e por pessoa), tudo em minutos."""
    dias = []
    for dia, com_ponto in _dias_com_ponto(pessoas, linhas, previstos, ausentes, de, ate, limites):
        if com_ponto:
            extras = sum(_extra(p, limites) for p in com_ponto)
            dias.append({
                "data": dia.isoformat(),
                "pessoas_com_ponto": len(com_ponto),
                "trabalhado_medio_min": round(sum(p["trabalhado"] for p in com_ponto) / len(com_ponto)),
                "extras_total_min": extras,
                "extras_medio_min": round(extras / len(com_ponto)),
            })
    return dias


def por_pessoa(pessoas, linhas, previstos, ausentes, de, ate, limites=regras.LIMITES):
    """Cada pessoa da equipe, em ordem de nome, com os dias em que bateu o ponto. Quem não bateu vem sem dias."""
    dias = {escopos.chp(p["chapa"]): [] for p in pessoas}
    for dia, com_ponto in _dias_com_ponto(pessoas, linhas, previstos, ausentes, de, ate, limites):
        for p in com_ponto:
            batidas = p["batidas"]
            completo = len(batidas) % 2 == 0
            dias[escopos.chp(p["chapa"])].append({
                "data": dia.isoformat(),
                "entrada": regras.hora(batidas[0]),
                "saida": regras.hora(batidas[-1]) if completo else None,
                "vira_a_noite": completo and batidas[-1] >= 1440,
                "completo": completo,
                "trabalhado_min": p["trabalhado"],
                "extra_min": _extra(p, limites),
                # o que ficou entre a entrada e a saída sem contar como trabalho: zero é jornada sem almoço descontado
                "intervalo_min": max(batidas[-1] - batidas[0] - p["trabalhado"], 0) if completo else None,
                # batido pela pessoa, ou só o previsto: em dia com SI não há almoço, e o Pegasus devolve o previsto
                "almoco_batido": len(batidas) >= 4,
                "base_min": p["base_do_dia"],
            })
    return [
        {"nome": p["nome"], "funcao": p["funcao"], "dias": dias[escopos.chp(p["chapa"])]}
        for p in sorted(pessoas, key=lambda p: p["nome"] or "")
    ]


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


def _material(session, prefixo, de, ate):
    """O que as contas usam: (pessoas da equipe, batidas, escala, ausentes, último dia com batida, última carga)."""
    pessoas = da_equipe(roster(session), prefixo)
    ponto_ate = nucleo.consulta_posicional(session, "select max(data) as ate from he_batidas")[0]["ate"]
    carga = nucleo.consulta_posicional(
        session, "select max(concluida_em) as quando from he_cargas where tipo = 'batidas' and concluida_em is not null")[0]["quando"]
    ultima_carga = carga.isoformat() if carga else None
    if not pessoas or not ponto_ate:
        return pessoas, [], {}, {}, ponto_ate, ultima_carga
    janela = timedelta(days=ponto_diario.JANELA)
    chapas = sorted({c for p in pessoas for c in (p["chapa"], escopos.chp(p["chapa"]))})
    linhas = ponto_diario._ler(session, de - janela, ate + timedelta(days=1), chapas)
    previstos = ponto_diario.carregar_escala(session, pessoas, de - janela, ate + timedelta(days=1))
    ausentes = {
        escopos.chp(a["chapa"]): a["tipo"]
        for a in ler_colecao(session, "ausencia").values()
        if _dia(a["inicio"]) <= ate and _dia(a["fim"]) >= de
    }
    return pessoas, linhas, previstos, ausentes, ponto_ate, ultima_carga


def _ler_do_banco(session, prefixo, de, ate):
    """(pessoas da equipe, dias calculados, último dia com batida, quando foi a última carga)."""
    pessoas, linhas, previstos, ausentes, ponto_ate, ultima_carga = _material(session, prefixo, de, ate)
    return pessoas, calcular(pessoas, linhas, previstos, ausentes, de, ate), ponto_ate, ultima_carga


def _responder(montar):
    """Confere a chave e o pedido, abre o banco e devolve o que 'montar(session, prefixo, de, ate)' fizer."""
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
        resposta = jsonify(montar(session, prefixo, de, ate))
        resposta.headers["Cache-Control"] = "no-store"
        return resposta
    except Exception as erro:
        print(f"[ERRO] integracao_ponto.{montar.__name__}: {erro}")
        return jsonify({"erro": "Não foi possível montar o ponto da equipe."}), 500
    finally:
        session.close()


def _totais(session, prefixo, de, ate):
    pessoas, dias, ponto_ate, ultima_carga = _ler_do_banco(session, prefixo, de, ate)
    return montar_resposta(prefixo, pessoas, dias, ponto_ate, ultima_carga)


def _pessoas(session, prefixo, de, ate):
    pessoas, linhas, previstos, ausentes, ponto_ate, _ = _material(session, prefixo, de, ate)
    return {
        "ponto_ate": ponto_ate.isoformat() if ponto_ate else None,
        "pessoas": por_pessoa(pessoas, linhas, previstos, ausentes, de, ate),
    }


@bp.route("/api/integracao/ponto-equipe", methods=["GET"])
def ponto_equipe():
    return _responder(_totais)


@bp.route("/api/integracao/ponto-pessoas", methods=["GET"])
def ponto_pessoas():
    return _responder(_pessoas)
