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
import escala_prevista as escala
import jornada_escopo as escopos
import jornada_he as nucleo
import ponto_regras as regras
import ponto_simulado as simulado
from database.database import SessionLocal
import folgas
from folgas import _dia, _escopo, ler_colecao, roster

bp = Blueprint("ponto_diario", __name__)

erro = nucleo.erro
responder = nucleo.responder

JANELA = 8  # dias para trás: a sequência, o descanso entre jornadas e a rotina da pessoa
HORIZONTE = 14  # dias à frente da escala planejada, para revisar
HORIZONTE_MAX = 45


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


def montar(pessoas, linhas, dia, limites=regras.LIMITES, ausentes=None, previstos=None):
    """Junta quem é a pessoa, o que bateu e o que a CLT diz, no dia pedido.
    'ausentes' é {chapa normalizada: tipo} de quem está de férias ou afastado
    no dia: não bater o ponto, nesse caso, não é falta.
    'previstos' é {chapa normalizada: {data: dia da Escala do mês}} (escala_prevista.py):
    quando a pessoa tem escala montada, o previsto, o turno e a base do dia vêm dela e
    não do arquivo de ponto."""
    ausentes = ausentes or {}
    previstos = previstos or {}
    por_chapa = {}
    for r in linhas:
        chave = escopos.chp(r["chapa"])
        da_escala = previstos.get(chave, {}).get(r["data"])
        por_chapa.setdefault(chave, []).append({
            "data": r["data"], "p": list(r["batidas"] or []),
            "s": list(da_escala["s"]) if da_escala else list(r["previsto"] or [0, 0, 0, 0]),
            "hb": da_escala["hb"] if da_escala else r["hbase"], "ht": r["htrab"],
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
        chave = escopos.chp(pessoa["chapa"])
        escala_da_pessoa = previstos.get(chave, {})
        ausencia = ausentes.get(chave)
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
            "sugestoes": regras.sugestoes(
                [x for x in lista if x["data"] <= dia], limites,
                ajustados.get(dia + timedelta(days=1)) or escala_da_pessoa.get(dia + timedelta(days=1)),
            ),
            "historico": [
                {"data": x["data"].isoformat(), "batidas": x["p"], "previsto": x["s"],
                 "ht": regras.horas(x), "hb": x.get("hb"), "alertas": [a["codigo"] for a in achados.get(x["data"], [])]}
                for x in sorted(ajustados.values(), key=lambda x: x["data"]) if x["data"] <= dia
            ],
            "amanha": amanha["s"] if (amanha := escala_da_pessoa.get(dia + timedelta(days=1))
                                       or ajustados.get(dia + timedelta(days=1))) else None,
            "origem_previsto": "escala" if escala_da_pessoa.get(dia) else "ponto",
            "turno": (escala_da_pessoa.get(dia) or {}).get("turno"),
            "codigo_escala": (escala_da_pessoa.get(dia) or {}).get("cod"),
        })
    return saida, resumo


def _horizonte(escala_da_pessoa, dia, quantos):
    """A escala dos próximos dias com os alertas da CLT sobre o planejado
    (interjornada, jornada longa, dias seguidos): o que revisar antes de acontecer."""
    if not quantos or not escala_da_pessoa:
        return []
    ate = dia + timedelta(days=quantos)
    # os dias de antes entram só para a sequência e o descanso do primeiro dia à frente
    corrido = [escala_da_pessoa[d] for d in sorted(escala_da_pessoa) if dia - timedelta(days=JANELA) <= d <= ate]
    achados = regras.analisar_escala(corrido)
    return [
        {"data": d["data"].isoformat(), "cod": d["cod"], "turno": d["turno"], "s": d["s"], "hb": d["hb"],
         "alertas": [{"codigo": a["codigo"], "nivel": a["nivel"], "detalhe": a["detalhe"]} for a in achados.get(d["data"], [])]}
        for d in corrido if d["data"] > dia
    ]


def montar_horizonte(pessoas, previstos, dia, quantos):
    """Todo mundo que tem escala montada, com os próximos dias e os alertas do planejado."""
    saida = []
    for pessoa in pessoas:
        dias = _horizonte(previstos.get(escopos.chp(pessoa["chapa"]), {}), dia, quantos)
        if dias:
            saida.append({
                "chapa": pessoa["chapa"], "nome": pessoa["nome"], "funcao": pessoa["funcao"], "base": pessoa["base"],
                "setor": pessoa["setor"], "supervisor": pessoa["supervisor"], "equipe": pessoa["equipe"], "dias": dias,
            })
    saida.sort(key=lambda x: (-sum(bool(d["alertas"]) for d in x["dias"]), x["nome"]))
    return saida


def carregar_escala(session, pessoas, de, ate):
    """{chapa: {data: dia previsto}} para quem tem escala montada (emps/<chapa>)."""
    import cadastros  # tardio: cadastros usa este módulo

    quer = {escopos.chp(p["chapa"]) for p in pessoas}
    docs = {}
    for col in ("emps", "cic", "aj"):
        docs[col] = nucleo.consulta(session, "select id, data from jornada_docs where col = :c", c=col)
    ciclos = escala.ciclos_da_escala([folgas._doc(r["data"]) for r in docs["cic"]])
    ajustes = {escopos.chp(r["id"]): (folgas._doc(r["data"]) or {}).get("m") or {} for r in docs["aj"]}
    feriados = {(f["data"], f["base"]) for f in cadastros.lista_feriados(ler_colecao(session, "feriado"))}
    ausencias = {}
    for a in ler_colecao(session, "ausencia").values():
        ausencias.setdefault(escopos.chp(a["chapa"]), []).append(a)
    previstos = {}
    for r in docs["emps"]:
        e = folgas._doc(r["data"]) or {}
        chave = escopos.chp(e.get("mat") or r["id"])
        if chave in quer and e.get("ciclo"):
            dias = escala.periodo(e, ciclos, de, ate, ajustes.get(chave), ausencias.get(chave, ()), feriados)
            previstos[chave] = {d["data"]: d for d in dias}
    return previstos


@bp.route("/api/ponto-diario", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def dados():
    usuario = auth.usuario_logado()
    session = SessionLocal()
    try:
        escopo = _escopo(session, usuario)
        pessoas = [p for p in roster(session, com_livres=True) if escopos.no_escopo(escopo, p["chapa"])]
        if simulado.ativo():
            return _simulado(pessoas)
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
        quantos = min(HORIZONTE_MAX, max(0, int(request.args.get("horizonte", HORIZONTE)))) if str(request.args.get("horizonte", "14")).isdigit() else HORIZONTE
        previstos = carregar_escala(session, pessoas, dia - timedelta(days=JANELA), dia + timedelta(days=quantos + 1))
        saida, resumo = montar(pessoas, linhas, dia, ausentes=ausentes, previstos=previstos)
        saida.sort(key=lambda x: (-sum(a["nivel"] == "grave" for a in x["alertas"]), -len(x["alertas"]), x["nome"]))
        return responder({
            "dia": dia.isoformat(), "de": periodo["de"], "ate": periodo["ate"], "horizonte": quantos,
            "pessoas": saida, "resumo": dict(resumo), "limites": regras.LIMITES,
            "artigos": regras.ARTIGOS, "escala": montar_horizonte(pessoas, previstos, dia, quantos),
        })
    finally:
        session.close()


def _simulado(pessoas):
    """Servidor de teste (PONTO_SIMULADO=1 e SQLite): batidas fictícias, sem tocar no banco."""
    linhas, ausentes, cenarios, ate, previstos = simulado.gerar(pessoas, date.today())
    de = ate - timedelta(days=simulado.DIAS - 1)
    dia = _data(request.args.get("dia")) or ate
    if not de <= dia <= ate:
        return erro("Não há batidas simuladas neste dia.", 400)
    quantos = min(HORIZONTE_MAX, int(request.args.get("horizonte", HORIZONTE))) if str(request.args.get("horizonte", "14")).isdigit() else HORIZONTE
    saida, resumo = montar(pessoas, linhas, dia, ausentes=ausentes, previstos=previstos)
    horizonte = montar_horizonte(pessoas, previstos, dia, quantos)
    por_chapa = {escopos.chp(h["chapa"]): h for h in horizonte}
    for x in saida:
        c = cenarios.get(escopos.chp(x["chapa"]))
        if c:
            obtido = sorted({a["codigo"] for a in x["alertas"]})
            sug = sorted({s["tipo"] for s in x["sugestoes"]})
            na_escala = sorted({a["codigo"] for d in por_chapa.get(escopos.chp(x["chapa"]), {}).get("dias", []) for a in d["alertas"]})
            x["cenario"] = {**c, "obtido": obtido, "sugestao_obtida": sug, "na_escala_obtida": na_escala,
                            "confere": dia != ate or (obtido == c["esperado"] and sug == c["sugestao"] and na_escala == c["na_escala"])}
    saida.sort(key=lambda x: (-sum(a["nivel"] == "grave" for a in x["alertas"]), -len(x["alertas"]), x["nome"]))
    return responder({
        "dia": dia.isoformat(), "de": de.isoformat(), "ate": ate.isoformat(), "simulado": True,
        "pessoas": saida, "resumo": dict(resumo), "limites": regras.LIMITES, "artigos": regras.ARTIGOS,
        "horizonte": quantos, "escala": horizonte,
    })
