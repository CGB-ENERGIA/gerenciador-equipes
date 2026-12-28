"""Ponto Diário: o espelho da Escala do mês com as batidas de cada dia.

    GET /api/ponto-diario?dia=AAAA-MM-DD&inicio=AAAA-MM-DD&horizonte=31

Lê as batidas que a aba Horas Extras já carrega (he_batidas), cruza com o
previsto de cada dia e devolve, por pessoa, as batidas, o saldo, os alertas
da CLT (ponto/ponto_regras.py) e as sugestões de ajuste para os dias seguintes.
Só leitura. Respeita o escopo da conta, como Folgas e a Jornada.
"""

from collections import Counter
from datetime import date, timedelta

from flask import Blueprint, request

import auth
from jornada import escala_prevista as escala
from jornada import jornada_escopo as escopos
from jornada import jornada_he as nucleo
from ponto import ponto_regras as regras
from ponto import ponto_simulado as simulado
from database.database import SessionLocal
from ferias import folgas
from ferias.folgas import _dia, _escopo, ler_colecao, roster

bp = Blueprint("ponto_diario", __name__)

erro = nucleo.erro
responder = nucleo.responder

ADIANTE = 2  # dias para a frente: a saída da madrugada, e se o dia que a recebe também vira a noite
JANELA = 8  # dias para trás: a sequência, o descanso entre jornadas e a rotina da pessoa
HORIZONTE = 31  # dias do calendário: um período, do dia 16 ao dia 15
HORIZONTE_MAX = 45
RANKING_MAX = 92  # dias que o ranking dos motivos soma de uma vez


def _data(valor):
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _ler(session, de, ate, chapas):
    return nucleo.consulta_posicional(
        session,
        """select chapa, data, batidas, previsto, hbase, htrab, origem from he_batidas
            where data between $1::date and $2::date and chapa = any($3::text[])
            order by chapa, data""",
        [de, ate, chapas],
    )


def _faixas(session, chapas):
    """({chapa normalizada: (primeiro, último dia com registro)}, último dia com batidas na base)."""
    linhas = nucleo.consulta_posicional(
        session,
        """select chapa, min(data) as de, max(data) as ate,
                  (select max(data) from he_batidas where jsonb_array_length(batidas) > 0) as fim
             from he_batidas where chapa = any($1::text[]) group by chapa""",
        [chapas],
    )
    faixas = {}
    for r in linhas:
        chave = escopos.chp(r["chapa"])
        de, ate = faixas.get(chave, (r["de"], r["ate"]))
        faixas[chave] = (min(de, r["de"]), max(ate, r["ate"]))
    return faixas, (linhas[0]["fim"] if linhas else None)


def sem_registro(linhas, previstos, faixas, fim, de, ate):
    """As linhas dos dias da Escala que o ponto não tem, de 'de' a 'ate': o relógio não cria linha
    para quem não bateu. Mesma regra das Horas Extras (sql_horas._sem_registro): dia já encerrado,
    depois do primeiro registro da pessoa e até 15 dias do último."""
    tem = {(escopos.chp(r["chapa"]), r["data"]) for r in linhas}
    novas = []
    for chave, dias in previstos.items():
        if chave not in faixas or not fim:
            continue
        primeiro, ultimo = faixas[chave]
        for data in dias:
            if de <= data <= ate and data < fim and primeiro <= data <= ultimo + timedelta(days=15) and (chave, data) not in tem and _da_escala(dias, data):
                novas.append({"chapa": chave, "data": data, "batidas": [], "previsto": dias[data]["s"], "hbase": dias[data]["hb"],
                              "htrab": None, "origem": "sem registro"})
    return novas


def _da_escala(escala_da_pessoa, data):
    """O dia da Escala só vale a partir de INICIO_PREVISTO_ESCALA; antes, o previsto é o da planilha de batidas."""
    dia = escala_da_pessoa.get(data) if data >= escala.INICIO_PREVISTO_ESCALA else None
    return None if dia and dia["cod"] == "BR" else dia  # dia em branco na Escala: fica o da planilha


def _dia_do_ponto(r, da_escala):
    """A linha de he_batidas no formato das regras, com o previsto da Escala quando ela vale."""
    previsto = list(da_escala["s"]) if da_escala else list(r["previsto"] or [0, 0, 0, 0])
    base = da_escala["hb"] if da_escala else r["hbase"]
    return {
        "data": r["data"], "p": regras.batidas_do_ponto(r), "s": previsto, "hb": base,
        "ht": regras.horas_do_ponto(r, previsto), "bruto": r.get("origem") == "bruto",
        "folga": regras.folga_prevista(da_escala, previsto, base),
        "reg12": bool(da_escala and da_escala.get("reg12")),
        # sem registro e sem jornada (folga, férias): só aparece no histórico da pessoa
        "so_historico": r.get("origem") == "sem registro" and not base,
    }


def dia_de_abertura(contagens):
    """O dia em que a tela abre: o último já completo. 'contagens' é [{data, bateu, impares}].
    O dia em andamento fica de fora: quase ninguém bateu, ou a maioria só tem a entrada."""
    com_batida = [c for c in contagens if c["bateu"]]
    cheio = max((c["bateu"] for c in com_batida), default=0)
    completos = [c["data"] for c in com_batida if c["bateu"] >= cheio * 0.05 and c["impares"] * 2 < c["bateu"]]
    return max(completos or [c["data"] for c in com_batida], default=None)


def _contar_dias(session, ate):
    return nucleo.consulta_posicional(
        session,
        """select data, count(*) filter (where jsonb_array_length(batidas) > 0) as bateu,
                  count(*) filter (where jsonb_array_length(batidas) % 2 = 1) as impares
             from he_batidas where data between $1::date and $2::date group by data""",
        [ate - timedelta(days=JANELA), ate],
    )


# estes dois alertas não valem para quem está de férias ou afastado
SO_DE_QUEM_ESTA_ATIVO = {"sem_batida", "folga_trabalhada"}


def montar(pessoas, linhas, dia, limites=regras.LIMITES, ausentes=None, previstos=None, sem_linha=None):
    """Junta quem é a pessoa, o que bateu e o que a CLT diz, no dia pedido.
    'ausentes' é {chapa normalizada: tipo} de quem está de férias ou afastado
    no dia: não bater o ponto, nesse caso, não é falta.
    'previstos' é {chapa normalizada: {data: dia da Escala do mês}} (jornada/escala_prevista.py):
    quando a pessoa tem escala montada, o previsto, o turno e a base do dia vêm dela e
    não do arquivo de ponto.
    'sem_linha', quando é uma lista, recebe quem tem ponto nos dias anteriores mas nenhum
    no dia pedido: não entra na tabela do dia (nem nos alertas), mas a caixa da pessoa
    abre com o histórico de batidas que ela tem."""
    ausentes = ausentes or {}
    previstos = previstos or {}
    por_chapa = {}
    for r in linhas:
        chave = escopos.chp(r["chapa"])
        da_escala = _da_escala(previstos.get(chave, {}), r["data"])
        por_chapa.setdefault(chave, []).append(_dia_do_ponto(r, da_escala))

    saida, resumo = [], Counter()
    for pessoa in pessoas:
        dias = por_chapa.get(escopos.chp(pessoa["chapa"]))
        if not dias:
            continue
        # as viradas saem dos dias todos: cortado antes, o primeiro dia da janela perderia a véspera
        lista = [d for d in regras.ajustar_viradas(dias, limites) if d["data"] >= dia - timedelta(days=JANELA)]
        if not lista:
            continue
        achados = regras.analisar(lista, limites, ajustados=True)
        ajustados = {d["data"]: d for d in lista}
        d = ajustados.get(dia)
        chave = escopos.chp(pessoa["chapa"])
        escala_da_pessoa = previstos.get(chave, {})
        fora_do_dia = d is None or bool(d.get("so_historico"))
        if fora_do_dia:
            if sem_linha is None:
                continue
            prevista = _da_escala(escala_da_pessoa, dia)
            d = {"data": dia, "p": [], "ht": None, "s": list(prevista["s"]) if prevista else [0, 0, 0, 0],
                 "hb": prevista["hb"] if prevista else None}
        ht = regras.horas(d)
        ausencia = ausentes.get(chave)
        alertas = [a for a in achados.get(dia, []) if not (ausencia and a["codigo"] in SO_DE_QUEM_ESTA_ATIVO)]
        if not fora_do_dia:
            for a in alertas:
                resumo[a["codigo"]] += 1
        (sem_linha if fora_do_dia else saida).append({
            "chapa": pessoa["chapa"], "nome": pessoa["nome"], "funcao": pessoa["funcao"],
            "base": pessoa["base"], "setor": pessoa["setor"], "gerente": pessoa.get("gerente", ""),
            "coordenador": pessoa["coordenador"],
            "supervisor": pessoa["supervisor"], "equipe": pessoa["equipe"],
            "tipo_equipe": pessoa.get("tipo_equipe", ""),
            "batidas": d["p"], "previsto": d["s"], "base_do_dia": d["hb"],
            "trabalhado": ht if d["p"] else None,
            "saldo": ht - d["hb"] if d["p"] and d["hb"] is not None else None,
            "alertas": alertas, "ausencia": ausencia,
            "sugestoes": regras.sugestoes(
                [x for x in lista if x["data"] <= dia], limites,
                ajustados.get(dia + timedelta(days=1)) or _da_escala(escala_da_pessoa, dia + timedelta(days=1)),
            ),
            "historico": [
                {"data": x["data"].isoformat(), "batidas": x["p"], "previsto": x["s"],
                 "ht": regras.horas(x), "hb": x.get("hb"), "alertas": [a["codigo"] for a in achados.get(x["data"], [])]}
                for x in sorted(ajustados.values(), key=lambda x: x["data"]) if x["data"] <= dia
            ],
            "amanha": amanha["s"] if (amanha := escala_da_pessoa.get(dia + timedelta(days=1))
                                       or ajustados.get(dia + timedelta(days=1))) else None,
            "origem_previsto": "escala" if _da_escala(escala_da_pessoa, dia) else "ponto",
            "turno": (_da_escala(escala_da_pessoa, dia) or {}).get("turno"),
            "codigo_escala": (escala_da_pessoa.get(dia) or {}).get("cod"),
            "sobreaviso": bool((escala_da_pessoa.get(dia) or {}).get("sobreaviso")),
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


def inicio_do_ciclo(hoje):
    """O dia 16 que abre o período em que 'hoje' está (16 a 15)."""
    if hoje.day >= 16:
        return hoje.replace(day=16)
    return (hoje.replace(day=1) - timedelta(days=1)).replace(day=16)


def _de_folga(e, x):
    """O dia era de folga? 'e' é o dia da Escala e 'x', o do ponto (qualquer um pode faltar)."""
    if e and not e.get("trabalha", True) and e["cod"] not in regras.FOLGAS:  # férias não é folga
        return False
    return x["folga"] if x else bool(e and e["cod"] in regras.FOLGAS)


def menos_folga(linhas, previstos, de, dia, limites=regras.LIMITES):
    """{chapa: alerta} de quem, de 'de' a 'dia', folgou menos dias do que o previsto. É a mesma
    conta da coluna Folga do calendário (montar_calendario e utils/ponto/folga.js)."""
    por_chapa = {}
    for r in linhas:
        chave = escopos.chp(r["chapa"])
        por_chapa.setdefault(chave, []).append(_dia_do_ponto(r, _da_escala(previstos.get(chave, {}), r["data"])))
    saida = {}
    for chave, dias in por_chapa.items():
        ajustados = {d["data"]: d for d in regras.ajustar_viradas(dias, limites)}
        escala_da_pessoa = previstos.get(chave, {})
        datas = [de + timedelta(days=n) for n in range((dia - de).days + 1)]
        previstas = [d for d in datas if _de_folga(escala_da_pessoa.get(d), ajustados.get(d))]
        trabalhou = [d for d in previstas if d in ajustados and ajustados[d]["p"]]
        if trabalhou:
            quais = ", ".join(f"{d:%d/%m}" for d in trabalhou)
            saida[chave] = regras.alerta_menos_folga(
                f"De {de:%d/%m} a {dia:%d/%m}, folgou {len(previstas) - len(trabalhou)} de {len(previstas)} dia(s) previstos. "
                f"Trabalhou na folga de {quais}.")
    return saida


def montar_calendario(pessoas, previstos, linhas, inicio, quantos, limites=regras.LIMITES, ate=None):
    """O calendário: por pessoa, cada dia a partir de 'inicio' com o código da Escala,
    as batidas quando já existem e os alertas (do ponto até o último dia carregado;
    do planejado dali para a frente)."""
    fim = inicio + timedelta(days=quantos - 1)
    # o "ponto carregado" vai até o último dia com alguma batida; linha vazia depois disso é só agenda
    # 'ate' é o último dia que o ponto pode cobrir (no simulado há saídas de madrugada no dia seguinte)
    ultimo = max((r["data"] for r in linhas if r["batidas"] and (ate is None or r["data"] <= ate)), default=None)
    por_chapa = {}
    for r in linhas:
        if ultimo and r["data"] <= ultimo:
            por_chapa.setdefault(escopos.chp(r["chapa"]), {})[r["data"]] = r

    saida = []
    for pessoa in pessoas:
        chave = escopos.chp(pessoa["chapa"])
        escala_da_pessoa, ponto = previstos.get(chave, {}), por_chapa.get(chave, {})
        no_periodo = lambda datas: any(inicio <= d <= fim for d in datas)
        if not (no_periodo(escala_da_pessoa) or no_periodo(ponto)):
            continue
        batidos = []
        for data in sorted(ponto):
            batidos.append(_dia_do_ponto(ponto[data], _da_escala(escala_da_pessoa, data)))
        achados = regras.analisar(batidos, limites) if batidos else {}
        ajustados = {d["data"]: d for d in regras.ajustar_viradas(batidos, limites)}
        corrido = [escala_da_pessoa[d] for d in sorted(escala_da_pessoa) if inicio - timedelta(days=JANELA) <= d <= fim]
        planejados = regras.analisar_escala(corrido) if corrido else {}

        dias = []
        folgas_previstas = []  # posições dos dias de folga até o último ponto carregado; folga com batida não foi tirada
        for n in range(quantos):
            data = inicio + timedelta(days=n)
            e, x = escala_da_pessoa.get(data), ajustados.get(data)
            if ultimo and data <= ultimo:
                alertas = achados.get(data, [])
                if e and not e.get("trabalha", True):  # férias, folga ou afastamento: não bater não é falta
                    alertas = [a for a in alertas if a["codigo"] != "sem_batida"
                               and (a["codigo"] != "folga_trabalhada" or e["cod"] in regras.FOLGAS)]
            else:
                alertas = planejados.get(data, [])
            bateu = bool(x and x["p"])
            if ultimo and data <= ultimo:
                if _de_folga(e, x):
                    folgas_previstas.append(n)
            dias.append({
                "data": data.isoformat(), "cod": e["cod"] if e else "", "turno": e["turno"] if e else None,
                "sobreaviso": bool(e and e.get("sobreaviso")),
                "s": e["s"] if e else (x["s"] if x else [0, 0, 0, 0]),
                "hb": e["hb"] if e else (x.get("hb") if x else None),
                "batidas": x["p"] if bateu else [], "ht": regras.horas(x) if bateu else None,
                "alertas": [{"codigo": a["codigo"], "nivel": a["nivel"], "detalhe": a["detalhe"]} for a in alertas],
            })
        saida.append({
            **{k: pessoa.get(k, "") for k in ("chapa", "nome", "funcao", "base", "setor", "gerente", "coordenador", "supervisor", "equipe", "tipo_equipe")},
            "dias": dias, "folgas_previstas": folgas_previstas,
        })
    saida.sort(key=lambda x: (x["base"] or "", x["equipe"] or "", x["nome"]))
    return saida


def periodo_do_ranking(inicio, dia, primeiro):
    """De quando o ranking soma, até 'dia': a data "A partir de" da tela. Sem ela, ou quando ela
    vem depois do dia, é o dia 16 do período em que o dia está."""
    de = inicio if inicio and inicio <= dia else inicio_do_ciclo(dia)
    return max(de, primeiro, dia - timedelta(days=RANKING_MAX - 1))


def contar_alertas(pessoas, linhas, de, ate, previstos=None, ausencias=None, limites=regras.LIMITES):
    """Quem teve alerta de 'de' a 'ate' e em que dias teve cada um: [{chapa, nome..., alertas: {código: [dias]}}],
    com cada dia contado a partir de 'de' (0 é o próprio 'de').
    São os mesmos alertas que montar() dá em cada um desses dias.
    'ausencias' é {chapa normalizada: [(início, fim)]} de férias e afastamentos."""
    previstos, ausencias = previstos or {}, ausencias or {}
    por_chapa = {}
    for r in linhas:
        chave = escopos.chp(r["chapa"])
        por_chapa.setdefault(chave, []).append(_dia_do_ponto(r, _da_escala(previstos.get(chave, {}), r["data"])))
    saida = []
    for pessoa in pessoas:
        chave = escopos.chp(pessoa["chapa"])
        dias = {}
        for data, alertas in regras.analisar(por_chapa.get(chave, []), limites).items():
            if not de <= data <= ate:
                continue
            ausente = any(i <= data <= f for i, f in ausencias.get(chave, ()))
            for a in alertas:
                if not (ausente and a["codigo"] in SO_DE_QUEM_ESTA_ATIVO):
                    dias.setdefault(a["codigo"], []).append((data - de).days)
        if dias:
            saida.append({
                **{k: pessoa.get(k, "") for k in ("chapa", "nome", "funcao", "base", "setor", "gerente", "coordenador", "supervisor", "equipe", "tipo_equipe")},
                "alertas": dias,
            })
    return saida


def enxugar(calendario):
    """O calendário para a viagem: o planejado e os alertas, que se repetem em milhares de
    dias, vão uma vez só e cada dia aponta para eles. A data de cada dia é a posição dele a
    partir de 'inicio'. Quem abre é frontend/src/utils/ponto/calendario.js."""
    planejados, alertas = {}, {}
    pessoas = []
    for pessoa in calendario:
        dias = []
        for d in pessoa["dias"]:
            n = planejados.setdefault((d["cod"], d["turno"], tuple(d["s"]), d["hb"], d["sobreaviso"]), len(planejados))
            quais = [alertas.setdefault((a["codigo"], a["nivel"], a["detalhe"]), len(alertas)) for a in d["alertas"]]
            if quais:
                dias.append([n, d["batidas"], d["ht"], quais])
            elif d["batidas"]:
                dias.append([n, d["batidas"], d["ht"]])
            else:
                dias.append(n)
        pessoas.append({**pessoa, "dias": dias})
    return {"planejados": list(planejados), "alertas": list(alertas), "pessoas": pessoas}


def _ler_ajustes(session, chapas, de, ate):
    """{chapa: {data: ajuste}} de quem tem escala. O documento aj guarda o histórico
    inteiro da pessoa: no Postgres vêm só estas chapas e os dias de 'de' a 'ate'."""
    if not chapas:
        return {}
    if session.get_bind().dialect.name == "postgresql":
        linhas = nucleo.consulta(
            session,
            r"""select id, jsonb_build_object('m', coalesce((
                    select jsonb_object_agg(dia, ajuste) from jsonb_each(data->'m') as x(dia, ajuste)
                    where dia between :de and :ate), '{}'::jsonb)) as data
                from jornada_docs
                where col = 'aj' and ltrim(regexp_replace(id, '\D', '', 'g'), '0') = any(:chapas)""",
            de=de.isoformat(), ate=ate.isoformat(), chapas=chapas,
        )
    else:  # servidor de teste (SQLite)
        linhas = nucleo.consulta(session, "select id, data from jornada_docs where col = 'aj'")
    return {escopos.chp(r["id"]): (folgas._doc(r["data"]) or {}).get("m") or {} for r in linhas}


def carregar_escala(session, pessoas, de, ate):
    """{chapa: {data: dia previsto}} para quem tem escala montada (emps/<chapa>)."""
    return ler_escala(session, pessoas, de, ate)["previstos"]


def ler_escala(session, pessoas, de, ate):
    """O previsto de carregar_escala e de onde ele saiu: {previstos, emps, ciclos, ajustes}, por chapa.
    O '_id' de cada emps é a chapa como está nos documentos da pessoa."""
    from jornada import cadastros  # tardio: cadastros usa este módulo

    quer = {escopos.chp(p["chapa"]) for p in pessoas}
    docs = {}
    for col in ("emps", "cic"):
        docs[col] = nucleo.consulta(session, "select id, data from jornada_docs where col = :c", c=col)
    ciclos = escala.ciclos_da_escala([folgas._doc(r["data"]) for r in docs["cic"]])
    feriados = {(f["data"], f["base"]) for f in cadastros.lista_feriados(ler_colecao(session, "feriado"))}
    ausencias = {}
    for a in ler_colecao(session, "ausencia").values():
        ausencias.setdefault(escopos.chp(a["chapa"]), []).append(a)
    com_ciclo = {}
    for r in docs["emps"]:
        e = folgas._doc(r["data"]) or {}
        chave = escopos.chp(e.get("mat") or r["id"])
        if chave in quer and e.get("ciclo"):
            com_ciclo[chave] = {**e, "_id": e.get("mat") or r["id"]}
    ajustes = _ler_ajustes(session, sorted(com_ciclo), de, ate)
    previstos = {}
    for chave, e in com_ciclo.items():
        dias = escala.periodo(e, ciclos, de, ate, ajustes.get(chave), ausencias.get(chave, ()), feriados)
        previstos[chave] = {d["data"]: d for d in dias}
    return {"previstos": previstos, "emps": com_ciclo, "ciclos": ciclos, "ajustes": ajustes}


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
        dia = _data(request.args.get("dia")) or dia_de_abertura(_contar_dias(session, periodo["ate"])) or periodo["ate"]
        inicio, quantos, fim = _periodo_pedido()
        if not periodo["de"] <= dia <= periodo["ate"]:
            return erro("Não há batidas carregadas neste dia.", 400)

        # "so" deixa a tela pedir só o que falta: o dia, o calendário ou o ranking (sem ele, vêm o dia e o calendário)
        so = request.args.get("so")
        com_dia, com_calendario = so != "calendario", so != "dia"
        corpo = {
            "dia": dia.isoformat(), "de": periodo["de"], "ate": periodo["ate"], "horizonte": quantos,
            "inicio": inicio.isoformat(), "limites": regras.LIMITES, "artigos": regras.ARTIGOS,
        }
        # a chapa do ponto pode vir sem os zeros à esquerda: pede as duas formas
        chapas = sorted({c for p in pessoas for c in (p["chapa"], escopos.chp(p["chapa"]))})
        faixas, com_ponto_ate = _faixas(session, chapas)

        def ler_completo(de, ate, previstos):
            linhas = _ler(session, de, ate, chapas)
            return sorted(linhas + sem_registro(linhas, previstos, faixas, com_ponto_ate, de, ate), key=lambda r: r["data"])

        if so == "ranking":
            de = periodo_do_ranking(_data(request.args.get("inicio")), dia, periodo["de"])
            antes, depois = de - timedelta(days=JANELA), dia + timedelta(days=ADIANTE)
            ausencias = {}
            for a in ler_colecao(session, "ausencia").values():
                ausencias.setdefault(escopos.chp(a["chapa"]), []).append((_dia(a["inicio"]), _dia(a["fim"])))
            previstos = carregar_escala(session, pessoas, antes, depois)
            return responder({
                "inicio": de.isoformat(), "fim": dia.isoformat(), "artigos": regras.ARTIGOS,
                "pessoas": contar_alertas(pessoas, ler_completo(antes, depois, previstos), de, dia, previstos, ausencias),
            })
        desde = periodo_do_ranking(_data(request.args.get("inicio")), dia, periodo["de"])  # de quando contar as folgas do dia
        primeiro = min(([dia, desde] if com_dia else []) + ([inicio] if com_calendario else []))
        ultimo = max(([dia + timedelta(days=1)] if com_dia else []) + ([fim] if com_calendario else []))
        previstos = carregar_escala(session, pessoas, primeiro - timedelta(days=(2 if com_dia else 1) * JANELA), ultimo)
        if com_calendario:
            corpo["calendario"] = montar_calendario(
                pessoas, previstos, ler_completo(inicio - timedelta(days=JANELA), fim + timedelta(days=ADIANTE), previstos),
                inicio, quantos, ate=periodo["ate"])
            if request.args.get("enxuto"):
                corpo["calendario"] = enxugar(corpo["calendario"])
        if com_dia:
            # os dias seguintes só servem para a saída da madrugada; não viram linha da tela
            # e os de antes da janela, para saber de que dia é a primeira batida dela (montar corta)
            do_periodo = ler_completo(min(dia - timedelta(days=JANELA), desde) - timedelta(days=JANELA), dia + timedelta(days=ADIANTE), previstos)
            ausentes = {
                escopos.chp(a["chapa"]): a["tipo"]
                for a in ler_colecao(session, "ausencia").values()
                if _dia(a["inicio"]) <= dia <= _dia(a["fim"])
            }
            sem_linha = []
            saida, resumo = montar(pessoas, do_periodo, dia, ausentes=ausentes, previstos=previstos, sem_linha=sem_linha)
            faltou = menos_folga(do_periodo, previstos, desde, dia)
            for x in saida + sem_linha:  # quem está de folga no dia também entra: a tela lista pelo alerta
                if alerta := faltou.get(escopos.chp(x["chapa"])):
                    x["alertas"] = [*x["alertas"], alerta]
            saida.sort(key=lambda x: (-sum(a["nivel"] == "grave" for a in x["alertas"]), -len(x["alertas"]), x["nome"]))
            corpo.update(pessoas=saida, resumo=dict(resumo), pessoas_sem_dia=sem_linha)
        return responder(corpo)
    finally:
        session.close()


def _periodo_pedido():
    """(início, quantos dias, fim) do calendário."""
    pedido = str(request.args.get("horizonte", HORIZONTE))
    quantos = min(HORIZONTE_MAX, max(1, int(pedido))) if pedido.isdigit() else HORIZONTE
    inicio = _data(request.args.get("inicio")) or inicio_do_ciclo(folgas._hoje())
    return inicio, quantos, inicio + timedelta(days=quantos - 1)


def _simulado(pessoas):
    """Servidor de teste (PONTO_SIMULADO=1 e SQLite): batidas fictícias, sem tocar no banco."""
    linhas, ausentes, cenarios, ate, previstos = simulado.gerar(pessoas, date.today())
    de = ate - timedelta(days=simulado.DIAS - 1)
    dia = _data(request.args.get("dia")) or ate
    if not de <= dia <= ate:
        return erro("Não há batidas simuladas neste dia.", 400)
    if request.args.get("so") == "ranking":
        inicio = periodo_do_ranking(_data(request.args.get("inicio")), dia, de)
        fora = {chave: [(dia, dia)] for chave in ausentes}
        return responder({"inicio": inicio.isoformat(), "fim": dia.isoformat(), "artigos": regras.ARTIGOS,
                          "pessoas": contar_alertas(pessoas, linhas, inicio, dia, previstos, fora)})
    inicio, quantos, _ = _periodo_pedido()
    saida, resumo = montar(pessoas, linhas, dia, ausentes=ausentes, previstos=previstos)
    calendario = montar_calendario(pessoas, previstos, linhas, inicio, quantos, ate=ate)
    por_chapa = {escopos.chp(p["chapa"]): _horizonte(previstos.get(escopos.chp(p["chapa"]), {}), dia, 14) for p in pessoas}
    for x in saida:
        c = cenarios.get(escopos.chp(x["chapa"]))
        if c:
            obtido = sorted({a["codigo"] for a in x["alertas"]})
            sug = sorted({s["tipo"] for s in x["sugestoes"]})
            na_escala = sorted({a["codigo"] for d in por_chapa.get(escopos.chp(x["chapa"]), []) for a in d["alertas"]})
            x["cenario"] = {**c, "obtido": obtido, "sugestao_obtida": sug, "na_escala_obtida": na_escala,
                            "confere": dia != ate or (obtido == c["esperado"] and sug == c["sugestao"] and na_escala == c["na_escala"])}
    saida.sort(key=lambda x: (-sum(a["nivel"] == "grave" for a in x["alertas"]), -len(x["alertas"]), x["nome"]))
    corpo = {
        "dia": dia.isoformat(), "de": de.isoformat(), "ate": ate.isoformat(), "simulado": True,
        "pessoas": saida, "resumo": dict(resumo), "limites": regras.LIMITES, "artigos": regras.ARTIGOS,
        "horizonte": quantos, "inicio": inicio.isoformat(),
        "calendario": enxugar(calendario) if request.args.get("enxuto") else calendario,
    }
    so = request.args.get("so")
    for chave in {"dia": ["calendario"], "calendario": ["pessoas", "resumo"]}.get(so, []):
        del corpo[chave]
    return responder(corpo)
