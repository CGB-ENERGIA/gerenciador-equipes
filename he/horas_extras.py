"""Horas Extras: as rotas da tela Horas Extras (veio da Gestão
Administrativa, com os mesmos parâmetros e respostas).

    /api/he-analise   totais e detalhe dia a dia (quem vê HE, no escopo)
    /api/he-dados     leituras do módulo (idem)
    /api/he-carga     cargas de planilha em lotes (gerenciar)

Ler respeita o escopo da conta (jornada/jornada_escopo.py). Gravar é trabalho de quem
tem gerenciar_horas_extras (só o Administrador), que vale para a base toda.
"""

import json
import re
from collections import Counter
from datetime import date, timedelta

from flask import Blueprint, request

import auth
from he import acionamentos
from he import he_bruto as bruto
from he import he_regras as regras
from jornada import jornada_escopo as escopos
from jornada import jornada_he as nucleo
from he import sql_horas as SQL
from he import vinculo
from database.database import SessionLocal
from nucleo.gerentes import gerentes_por_chapa

bp = Blueprint("horas_extras", __name__)

erro = nucleo.erro
responder = nucleo.responder

MAX_LOTE_CARGA = 1500
PAGINA = 6000
LIMITE_CHAPAS = 5000
COLUNAS_EXPORTAR = ("chapa", "data", "p", "s", "ht", "hb", "ab", "ader", "fora", "sem_j", "parc", "ent", "alm", "sai", "fal", "tot", "desc_", "neg", "origem")


def consulta(session, sql, parametros=()):
    return nucleo.consulta_posicional(session, sql, parametros)


def _corpo():
    corpo = request.get_json(silent=True)
    return corpo if isinstance(corpo, dict) else None


def _escopo(session):
    return nucleo._escopo(session, auth.usuario_logado(), False)


def _chapas_permitidas(session, escopo, pedidas):
    """A lista que vai para a consulta: o que foi pedido, dentro do escopo.
    None quer dizer todas."""
    if escopo is None:
        return pedidas
    if pedidas is None:
        pedidas = [r["chapa"] for r in consulta(
            session, "select distinct chapa from he_batidas union select chapa from he_cadastro"
        )]
    return [c for c in pedidas if escopos.no_escopo(escopo, c)]


def _inativos(session):
    """Chapas com batidas que ficam fora do indicador: sem cadastro ou desligadas.
    As batidas continuam guardadas. Com o cadastro vazio, ninguém é excluído."""
    return {r["chapa"] for r in consulta(session, """
        select distinct b.chapa from he_batidas b
         where exists (select 1 from he_base)
           and not exists (select 1 from he_base a
                            where a.chapa = b.chapa and coalesce(a.desligamento, '') = '')""")}


def _previsto_da_jornada(session, de, ate, chapas):
    """Horário previsto da Escala do mês (jornada) de cada dia, em JSON:
    [{c: chapa sem zeros, d: dia, s0..s3: previsto, hb: horas da jornada}] (folga = zeros).
    Vale a partir de escala_prevista.INICIO_PREVISTO_ESCALA; antes disso o previsto é o da planilha de batidas.
    Só entra quem tem escala montada e só os dias já lançados: os demais ficam com o da planilha."""
    from jornada import escala_prevista
    from ponto import ponto_diario  # tardio: ponto_diario importa este módulo

    faixa = consulta(session, "select min(data) as de, max(data) as ate from he_batidas")[0]
    primeiro = date.fromisoformat(str(de)[:10]) if de else faixa["de"]
    fim = date.fromisoformat(str(ate)[:10]) if ate else faixa["ate"]
    if not primeiro or not fim:  # nenhuma batida carregada
        return "[]"
    inicio = max(primeiro, escala_prevista.INICIO_PREVISTO_ESCALA)
    if fim < inicio:
        return "[]"
    if chapas is None:
        chapas = [r["chapa"] for r in consulta(session, "select distinct chapa from he_batidas where data between $1::date and $2::date", [inicio, fim])]
    previstos = ponto_diario.carregar_escala(session, [{"chapa": x} for x in chapas], inicio, fim + timedelta(days=1))
    linhas = [
        {"c": chave, "d": dia["data"].isoformat(), "s0": dia["s"][0], "s1": dia["s"][1], "s2": dia["s"][2], "s3": dia["s"][3], "hb": dia["hb"]}
        for chave, dias in previstos.items() for dia in dias.values()
        if inicio <= dia["data"] <= fim and dia["cod"] != "BR"  # dia em branco na Escala (ainda não lançado): fica o da planilha
    ]
    return json.dumps(linhas)


def _dias_refeitos(session, de, ate, chapas, previsto):
    """Os dias com saída depois da meia-noite ou acionamento, refeitos (he/acionamentos.py).
    'previsto' é o JSON de _previsto_da_jornada. Só vêm do banco os dias que podem mudar."""
    linhas = consulta(session, """
        select chapa, data, batidas, previsto, htrab, hbase, origem from he_batidas h
         where ($1::date is null or data >= $1::date - 8) and ($2::date is null or data <= $2::date + 2)
           and ($3::text[] is null or chapa = any($3::text[]))
           and (jsonb_array_length(batidas) % 2 = 1 or jsonb_array_length(batidas) >= 4 or (batidas->>0)::int < 360
             or (origem = 'bruto' and (batidas->>-1)::int < (batidas->>0)::int)
             or (jsonb_array_length(batidas) = 0 and hbase > 0
                 and (coalesce((previsto->>0)::int, 0) = 0 or hbase > 1440 - (previsto->>0)::int) and exists (select 1 from he_batidas v
                   where v.chapa = h.chapa and v.data = h.data - 1 and (v.batidas->>-1)::int < (v.batidas->>0)::int))
             or (origem = 'tratado' and (batidas->>0)::int < 720 and (batidas->>-1)::int >= 1020 and exists (select 1 from he_batidas v
                   where v.chapa = h.chapa and v.data between h.data - 4 and h.data - 1
                   and (jsonb_array_length(v.batidas) % 2 = 1 or (v.batidas->>0)::int < 360)))
             or (origem = 'tratado' and exists (select 1 from he_batidas v where v.chapa = h.chapa and v.data = h.data - 1
                   and v.origem = 'bruto' and v.batidas->>-1 = h.batidas->>0)))""", [de, ate, chapas])
    return acionamentos.refazer(linhas, {(x["c"], x["d"]): x for x in json.loads(previsto)})


def _previsto_e_refeitos(session, de, ate, chapas):
    """Os dois últimos parâmetros das consultas da análise."""
    previsto = _previsto_da_jornada(session, de, ate, chapas)
    return [previsto, json.dumps(_dias_refeitos(session, de, ate, chapas, previsto))]


def _impares(session, de, ate, chapas):
    """Os dias que ficam com número ímpar de batidas mesmo depois de refeitos."""
    linhas = consulta(session, """
        select chapa, data::text as data, batidas from he_batidas
         where jsonb_array_length(batidas) % 2 = 1
           and ($1::date is null or data >= $1::date) and ($2::date is null or data <= $2::date)
           and ($3::text[] is null or chapa = any($3::text[]))""", [de, ate, chapas])
    dias = {(x["chapa"], x["data"]): x for x in linhas}
    for x in _dias_refeitos(session, de, ate, chapas, "[]"):
        if (not de or x["d"] >= str(de)[:10]) and (not ate or x["d"] <= str(ate)[:10]):
            dias[(x["c"], x["d"])] = {"chapa": x["c"], "data": x["d"], "batidas": x["p"]}
    impares = sorted((x for x in dias.values() if len(x["batidas"]) % 2), key=lambda x: x["chapa"])
    return sorted(impares, key=lambda x: x["data"], reverse=True)[:3000]


def _lendo(funcao):
    """Leitura com o vínculo em dia com o Gerenciador."""
    def em_dia(session):
        vinculo.atualizar(session)
        return funcao(session)

    return _com_sessao(em_dia)


def _com_sessao(funcao):
    session = SessionLocal()
    try:
        return funcao(session)
    finally:
        session.close()


# ------------------------------------------------------------
# Análise
# ------------------------------------------------------------

def _inicio_do_periodo(referencia):
    """O período vai do dia 16 ao dia 15."""
    ano, mes, dia = (int(x) for x in referencia.split("-"))
    if dia < 16:
        ano, mes = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    return f"{ano:04d}-{mes:02d}-16"


@bp.route("/api/he-analise", methods=["POST"])
@auth.exige_permissao(auth.VER_HORAS_EXTRAS)
def analise():
    c = _corpo()
    if c is None:
        return erro("Envie os dados em JSON.", 400)
    if any(c.get(k) and not regras.data_real(c.get(k)) for k in ("de", "ate")):
        return erro("Período inválido: confira as datas.", 400)
    de, ate = c.get("de") or None, c.get("ate") or None
    tol = regras.inteiro(c.get("tol"), 0, 1440)
    tol = 10 if tol is None else tol
    acao = c.get("acao")

    pedidas = None
    if acao in ("impares", "quando", "resumo", "exportar") and c.get("chapas") is not None:
        lista = c["chapas"]
        if not isinstance(lista, list) or len(lista) > LIMITE_CHAPAS:
            return erro("Lista de colaboradores inválida.", 400)
        pedidas = [x for x in (regras.texto(v, 20) for v in lista) if x]

    def executar(session):
        escopo = _escopo(session)
        fora = _inativos(session) if acao in ("banco", "impares", "quando", "resumo", "exportar") else set()

        if acao == "dias":
            chapa = regras.texto(c.get("chapa"), 20)
            if not chapa:
                return erro("Informe a chapa.", 400)
            if not escopos.no_escopo(escopo, chapa):
                return erro(f"{nucleo.FORA_DO_ESCOPO}.", 403)
            return responder({"dias": consulta(session, SQL.SQL_DIAS, [de, ate, tol, [chapa], *_previsto_e_refeitos(session, de, ate, [chapa])])})

        if acao == "banco":
            ref = regras.data_real(c.get("ref"))
            if not ref:
                return erro("Informe a data de referência (AAAA-MM-DD).", 400)
            inicio = _inicio_do_periodo(ref)
            linhas = consulta(session, SQL.SQL_BANCO_DIN, [inicio, None, tol, None, ref, *_previsto_e_refeitos(session, inicio, None, None)])
            ultimo = consulta(session, "select max(data)::text as ate from he_batidas where data > $1::date", [ref])
            colunas = ("chapa", "nome", "funcao", "ea", "aa", "ee", "ae", "he_ate", "he_apos")
            return responder({
                "ref": ref, "de": inicio, "ate": ultimo[0]["ate"],
                "linhas": [[x[k] for k in colunas] for x in linhas
                           if x["chapa"] not in fora and escopos.no_escopo(escopo, x["chapa"])],
            })

        if acao not in ("impares", "quando", "resumo", "exportar"):
            return erro("Ação inválida.", 400)
        if acao == "exportar" and pedidas is None:
            return erro("Informe as chapas.", 400)  # a base toda não cabe numa resposta: a tela pede em partes
        chapas = _chapas_permitidas(session, escopo, pedidas)
        if fora:
            if chapas is None:
                chapas = [r["chapa"] for r in consulta(session, "select distinct chapa from he_batidas")]
            chapas = [x for x in chapas if x not in fora]

        if acao == "exportar":
            linhas = consulta(session, SQL.SQL_EXPORTAR, [de, ate, tol, chapas, *_previsto_e_refeitos(session, de, ate, chapas)])
            return responder({"colunas": COLUNAS_EXPORTAR, "linhas": [[x[k] for k in COLUNAS_EXPORTAR] for x in linhas]})

        if acao == "impares":
            return responder({"linhas": _impares(session, de, ate, chapas)})

        if acao == "quando":
            tipo = "semana" if c.get("tipo") == "semana" else "dow"
            valor = str(c.get("valor") if c.get("valor") is not None else "")
            valido = regras.data_real(valor) if tipo == "semana" else valor in "0123456" and len(valor) == 1
            if not valido:
                return erro("Valor inválido.", 400)
            return responder({"linhas": consulta(session, SQL.SQL_QUANDO, [de, ate, tol, chapas, valor, tipo, *_previsto_e_refeitos(session, de, ate, chapas)])})

        r = consulta(session, SQL.SQL_RESUMO, [de, ate, tol, chapas, *_previsto_e_refeitos(session, de, ate, chapas)])[0]
        return responder({k: r[k] for k in ("colabs", "sem", "dow") if k in r})

    return _lendo(executar)


# ------------------------------------------------------------
# Leituras
# ------------------------------------------------------------

@bp.route("/api/he-dados", methods=["GET"])
@auth.exige_permissao(auth.VER_HORAS_EXTRAS)
def dados():
    args = request.args
    tipo = args.get("tipo")

    def executar(session):
        if tipo == "resumo":
            r = consulta(session, "select count(*)::int as linhas, count(distinct chapa)::int as colaboradores, "
                                  "min(data)::text as de, max(data)::text as ate from he_batidas")[0]
            cadastro = consulta(session, "select count(*)::int as chapas from he_cadastro")[0]
            bancos = consulta(session, "select periodo::text as periodo, count(*)::int as linhas, count(distinct chapa)::int as colaboradores from he_banco group by periodo order by periodo desc")
            dins = consulta(session, "select referencia::text as periodo, count(*)::int as colaboradores from he_banco_din group by referencia order by referencia desc")
            return responder({**r, "cadastro": cadastro["chapas"], "bancos": bancos, "dins": dins})

        if tipo == "bases":
            # por mês o que há no relógio e no ponto tratado; a linha sem mês é o total
            colunas = """count(*)::int as registros, count(distinct pessoa)::int as pessoas, count(distinct dia)::int as dias,
                min(dia)::text as de, max(dia)::text as ate"""
            por_mes = f"select to_char(dia, 'YYYY-MM') as mes, {colunas} from x group by grouping sets ((1), ()) order by 1 desc nulls last"

            def base(origem):
                linhas = consulta(session, f"with x as ({origem}) {por_mes}")
                return {"total": next((x for x in linhas if x["mes"] is None), None), "meses": [x for x in linhas if x["mes"]]}

            return responder({
                # marcação com data depois da gravação não aconteceu (bruto.marcacao_valida)
                "bruto": base("select cpf as pessoa, marcada_em::date as dia from he_marcacoes where marcada_em <= gravada_em + interval '12 hours'"),
                # dia em aberto no tratado que hoje mostra o relógio também veio na planilha
                "tratado": base("select chapa as pessoa, data as dia from he_batidas where origem = 'tratado' or carga_id is not null")})

        if tipo == "bruto_resumo":
            return responder(_resumo_bruto(session))

        if tipo == "metas":
            return responder({"metas": _ler_metas(session)})

        escopo = _escopo(session)

        def visiveis(linhas):
            return [x for x in linhas if escopos.no_escopo(escopo, x["chapa"])]

        if tipo == "banco":
            periodo = regras.data_real(args.get("periodo"))
            if not periodo:
                return erro("Informe o período (AAAA-MM-DD).", 400)
            anterior = consulta(session, "select max(periodo)::text as p from he_banco where periodo < $1::date", [periodo])[0]["p"]
            linhas = consulta(session, """
              with a as (
                select chapa, max(nome) as nome, sum(greatest(saldo, 0))::int as m,
                  (array_agg(funcao order by perc_rat desc nulls last))[1] as funcao,
                  (array_agg(upper(btrim(ccusto)) order by perc_rat desc nulls last))[1] as ccusto,
                  (array_agg(upper(btrim(secao)) order by perc_rat desc nulls last))[1] as secao
                from he_banco where periodo = $1::date group by chapa
              ), b as (
                select chapa, sum(greatest(saldo, 0))::int as m from he_banco where periodo = $2::date group by chapa
              )
              select a.chapa, a.nome, a.funcao, pp.valor as processo, pb.valor as base, a.m as atual, coalesce(b.m, 0) as anterior
              from a left join b on b.chapa = a.chapa
                left join he_premissas pp on pp.tipo = 'processo' and pp.chave = a.ccusto
                left join he_premissas pb on pb.tipo = 'base' and pb.chave = a.secao
              order by a.nome""", [periodo, anterior])
            cfg = {x["chave"]: x["valor"] for x in consulta(session, "select chave, valor from he_config")}
            colunas = ("chapa", "nome", "funcao", "processo", "base", "atual", "anterior")
            fora = _inativos(session)
            return responder({
                "periodo": periodo, "anterior": anterior,
                "he_dia_horas": float(cfg.get("he_dia_horas") or 2), "dias_periodo": float(cfg.get("dias_periodo") or 5.5),
                "linhas": [[x[k] for k in colunas] for x in visiveis(linhas) if x["chapa"] not in fora],
            })

        if tipo == "colabs":
            linhas = consulta(session, "select distinct on (chapa) chapa, nome, funcao from he_batidas order by chapa, data desc")
            fora, vistas = _inativos(session), visiveis(linhas)
            return responder({"colabs": [[x["chapa"], x["nome"], x["funcao"]] for x in vistas if x["chapa"] not in fora],
                              "fora": sum(1 for x in vistas if x["chapa"] in fora)})

        if tipo == "cadastro":
            gerentes = gerentes_por_chapa(session)
            linhas = [{**x, "ger": gerentes.get(x["chapa"], "")} for x in consulta(session, SQL_CADASTRO)]
            return responder({"cadastro": visiveis(linhas)})

        if tipo == "batidas":
            de, ate = regras.data_real(args.get("de")), regras.data_real(args.get("ate"))
            partes = (args.get("apos") or "|").split("|")
            apos = partes[:2] if len(partes) > 1 and regras.data_real(partes[1]) else ["", "0001-01-01"]
            linhas = consulta(session, f"""
                select chapa, data::text as data, batidas, previsto, htrab, hbase, x_ent, x_alm, x_sai, x_ent2, x_sai2
                  from he_batidas where ($1::date is null or data >= $1::date) and ($2::date is null or data <= $2::date)
                   and (chapa, data) > ($3, $4::date)
                 order by chapa, data limit {PAGINA}""", [de, ate, apos[0], apos[1]])
            colunas = ("chapa", "data", "batidas", "previsto", "htrab", "hbase", "x_ent", "x_alm", "x_sai", "x_ent2", "x_sai2")
            proximo = f"{linhas[-1]['chapa']}|{linhas[-1]['data']}" if len(linhas) == PAGINA else None
            return responder({"linhas": [[x[k] for k in colunas] for x in visiveis(linhas)], "proximo": proximo})

        if tipo == "ajustes_banco":
            return responder({"ajustes": visiveis(consulta(session, """
                select a.carga_id::text as carga, a.periodo::text as periodo, a.chapa, (select max(nome) from he_banco b where b.chapa = a.chapa) as nome,
                       a.campos, a.antes, a.depois, a.em from he_banco_ajustes a order by a.id desc limit 200"""))})

        if tipo == "ajustes":
            return responder({"ajustes": visiveis(consulta(session, """
                select a.carga_id::text as carga, a.chapa, (select nome from he_batidas b where b.chapa = a.chapa limit 1) as nome,
                       a.data::text as data, a.campos, a.antes, a.depois, a.em from he_ajustes a order by a.id desc limit 200"""))})

        return erro("Tipo inválido.", 400)

    return _lendo(executar)


# ------------------------------------------------------------
# Cadastro unificado (he_base)
# ------------------------------------------------------------

# cadastro das Horas Extras como a tela lê. Indireto não tem equipe: o coordenador é o
# responsável e o "tipo de equipe" é o setor (sem abrir por subsetor)
SQL_CADASTRO = """
  select c.chapa, c.grupo, c.base, c.setor,
         case when c.grupo = 'Indireto' and coalesce(c.coord, '—') = '—' then c.sup else c.coord end as coord,
         c.sup, c.eq,
         case when c.grupo = 'Indireto' then coalesce(nullif(b.setor, ''), 'ADMINISTRATIVO')
              when c.grupo = 'Não alocado' and coalesce(c.teq, '—') = '—' then 'NÃO ALOCADO'
              else c.teq end as teq,
         c.tf, c.manual
    from he_cadastro c left join he_base b on b.chapa = c.chapa"""


# ------------------------------------------------------------
# Cargas de planilha
# ------------------------------------------------------------

_SQL_DA_CARGA = {
    "batidas": SQL.SQL_BATIDAS, "cadastro": SQL.SQL_CADASTRO, "banco": SQL.SQL_BANCO,
    "premissas": SQL.SQL_PREMISSAS, "bancodin": SQL.SQL_DIN,
}
COM_PERIODO = ("banco", "bancodin")


def _existentes(session, tipo, linhas, periodo):
    chapas = [o.get("chapa") for o in linhas]
    if tipo == "batidas":
        return consulta(session, """select chapa, data::text as data, batidas as p, previsto as s, htrab as ht, hbase as hb, x_ent as xe, x_alm as xa, x_sai as xs, x_ent2 as xe2, x_sai2 as xs2, abono as ab, origem
            from he_batidas where (chapa, data) in (select * from unnest($1::text[], $2::date[]))""", [chapas, [o["data"] for o in linhas]])
    if tipo == "banco":
        return consulta(session, """select chapa, codccusto, ccusto, secao, perc_rat as perc, extra_ant as ea, falta_ant as fa, atraso_ant as aa, saldo_ant as sa, extra_atu as ee, falta_atu as fe, atraso_atu as ae, saldo as s
            from he_banco where periodo = $3::date and (chapa, codccusto) in (select * from unnest($1::text[], $2::text[]))""",
            [chapas, [o["codccusto"] for o in linhas], periodo])
    if tipo == "bancodin":
        return consulta(session, """select chapa, ant_real as ar, ant_atr as aa, ant_saldo as "as", atu_real as tr, atu_atr as ta, atu_saldo as ts, positivas as pos, negativas as neg
            from he_banco_din where referencia = $2::date and chapa = any($1::text[])""", [chapas, periodo])
    if tipo == "cadastro":
        return consulta(session, SQL_CADASTRO + " where c.chapa = any($1::text[])", [chapas])
    return consulta(session, "select tipo, chave, valor from he_premissas where (tipo, chave) in (select * from unnest($1::text[], $2::text[]))",
                    [[o["tipo"] for o in linhas], [o["chave"] for o in linhas]])


def _separar(tipo, brutas):
    """(linhas únicas, erros por linha, duplicadas). A última repetição vence."""
    unicas, erros, duplicadas = {}, [], 0
    for bruta in brutas:
        o = regras.NORMALIZAR[tipo](bruta)
        if not o:
            r = bruta if isinstance(bruta, dict) else {}
            erros.append({
                "linha": regras.inteiro(r.get("n"), 0, 10**9),
                "chapa": regras.texto(r.get("chapa") if r.get("chapa") is not None else r.get("chave"), 40),
                "nome": regras.texto(r.get("nome"), 60),
                "erro": regras.motivo_invalida(tipo, bruta),
            })
            continue
        chave = regras.CHAVE[tipo](o)
        duplicadas += chave in unicas
        unicas[chave] = o
    return list(unicas.values()), erros, duplicadas


def _erro_de_lote(c):
    if not isinstance(c.get("linhas"), list) or not c["linhas"]:
        return erro("Lote vazio.", 400)
    if len(c["linhas"]) > MAX_LOTE_CARGA:
        return erro(f"O lote aceita até {MAX_LOTE_CARGA} linhas.", 400)
    return None


def _previa(session, c):
    tipo = c.get("tipo")
    if tipo not in regras.NORMALIZAR:
        return erro("Tipo de carga inválido.", 400)
    falha = _erro_de_lote(c)
    if falha:
        return falha
    periodo = regras.data_real(c.get("periodo")) if tipo in COM_PERIODO else None
    if tipo in COM_PERIODO and not periodo:
        return erro("Informe a data de referência do banco de horas.", 400)
    linhas, erros, duplicadas = _separar(tipo, c["linhas"])
    r = {"linhas": len(linhas), "novas": 0, "alteradas": 0, "iguais": 0, "protegidas": 0, "duplicadas": duplicadas,
         "erros": erros[:200], "totalErros": len(erros), "criados": [], "atualizados": []}
    if not linhas:
        return responder(r)
    existentes = {regras.CHAVE[tipo](x): x for x in _existentes(session, tipo, linhas, periodo)}
    for o in linhas:
        atual = existentes.get(regras.CHAVE[tipo](o))
        if atual is None:
            r["novas"] += 1
            if len(r["criados"]) < 100:
                r["criados"].append(regras.MOSTRA[tipo](o))
            continue
        if tipo == "cadastro" and atual.get("manual"):
            r["protegidas"] += 1
            continue
        # dia incompleto no tratado não troca as batidas do relógio (SQL.RELOGIO_FICA)
        if tipo == "batidas" and atual.get("origem") == "bruto" and len(atual["p"]) > len(o["p"]) and bruto.tratado_incompleto(o["p"], o["ht"]):
            r["iguais"] += 1
            continue
        mudancas = regras.mudancas_da_carga(tipo, o, atual)
        if not mudancas:
            r["iguais"] += 1
            continue
        r["alteradas"] += 1
        if len(r["atualizados"]) < 300:
            r["atualizados"].append({**regras.MOSTRA[tipo](o), "mudancas": mudancas})
    return responder(r)


# ------------------------------------------------------------
# Ponto bruto (AFD do relógio): entra como provisório até o tratado chegar
# ------------------------------------------------------------

LOTE_BRUTO = 3000


def _resumo_bruto(session):
    r = consulta(session, """select
        (select count(*)::int from he_marcacoes) as marcacoes,
        (select min(marcada_em)::date::text from he_marcacoes) as marcacoes_de,
        (select max(marcada_em)::date::text from he_marcacoes) as marcacoes_ate,
        (select count(*)::int from he_batidas where origem = 'bruto') as dias_bruto,
        (select min(data)::text from he_batidas where origem = 'bruto') as bruto_de,
        (select max(data)::text from he_batidas where origem = 'bruto') as bruto_ate,
        (select max(data)::text from he_batidas where origem = 'tratado') as tratado_ate""")[0]
    return r


def _pendentes_de_chapa(session):
    return consulta(session, """select cpf, nome from he_cpf where chapa is null
        and cpf in (select distinct cpf from he_marcacoes) order by nome""")


def _chapas_do_ponto(session):
    """[{chapa, nome, primeiro, data}]: nome mais recente, primeiro e último dia tratado."""
    return consulta(session, """select chapa, (array_agg(nome order by data desc))[1] as nome,
        min(data)::text as primeiro, max(data)::text as data
        from he_batidas where nome is not null and (origem = 'tratado' or carga_id is not null) group by chapa""")


def _chapas_do_cadastro(session):
    """[{chapa, nome, data}] de Colaboradores, com a admissão no lugar do último dia de ponto."""
    return [{**x, "cadastro": True} for x in consulta(session, """select trim("CHAPA"::text) as chapa, "NOME" as nome,
        coalesce("ADMISSÃO"::date::text, '') as data from colaboradores where "NOME" is not null""")]


def _ligados(session):
    return consulta(session, "select cpf, chapa, anteriores, recusadas from he_cpf where chapa is not null")


def _chapas_da_pessoa(p):
    return {p["chapa"], *(x["chapa"] for x in p.get("anteriores") or [])} - {None}


def _sugestoes_de_chapa(session, pendentes, ponto, ligados):
    if not pendentes:
        return {}
    ligadas = set().union(*(_chapas_da_pessoa(p) for p in ligados))
    no_ponto = {x["chapa"] for x in ponto}
    novas = [x for x in _chapas_do_cadastro(session) if x["chapa"] not in no_ponto]
    return bruto.sugerir_chapas(pendentes, [*ponto, *novas], ligadas)


def _ligar_cpf(session, cpf, chapa):
    """Liga o CPF à chapa informada; devolve a mensagem de erro, ou None. Sem commit."""
    if not re.fullmatch(r"\d{11}", cpf) or not chapa:
        return "Informe o CPF e a chapa."
    existe = consulta(session, "select 1 from he_batidas where chapa = $1 limit 1", [chapa]) or consulta(
        session, "select 1 from he_cadastro where chapa = $1 limit 1", [chapa]) or consulta(
        session, 'select 1 from colaboradores where trim("CHAPA"::text) = $1 limit 1', [chapa])
    if not existe:
        return "Chapa não encontrada no ponto nem no cadastro."
    antes = (consulta(session, "select cpf, chapa, anteriores from he_cpf where cpf = $1", [cpf]) or [{"chapa": None}])[0]
    consulta(session, """insert into he_cpf (cpf, chapa, origem) values ($1, $2, 'manual')
        on conflict (cpf) do update set chapa = excluded.chapa, anteriores = '[]', origem = 'manual', atualizado_em = now()""", [cpf, chapa])
    _apagar_provisorios_fora_de_lugar(session, cpf, _chapas_da_pessoa(antes) | {chapa}, chapa, [])
    return None


def _apagar_provisorios(session, dias):
    """O dia que só o relógio tinha é apagado; o que o tratado trouxe incompleto volta a ficar em branco."""
    if dias:
        consulta(session, """update he_batidas b set batidas = '[]', htrab = 0, hash = '', origem = 'tratado', atualizado_em = now()
            from jsonb_to_recordset($1::jsonb) as e(chapa text, data date)
            where b.origem = 'bruto' and b.carga_id is not null and b.chapa = e.chapa and b.data = e.data""", [json.dumps(dias)])
        consulta(session, """delete from he_batidas b using jsonb_to_recordset($1::jsonb) as e(chapa text, data date)
            where b.origem = 'bruto' and b.chapa = e.chapa and b.data = e.data""", [json.dumps(dias)])


def _apagar_provisorios_fora_de_lugar(session, cpf, chapas, atual, anteriores):
    """Dias provisórios que ficaram numa chapa que não era a da pessoa naquele dia. O
    tratado nunca é tocado, nem a chapa que também está ligada a outro CPF."""
    de_outros = set().union(*(_chapas_da_pessoa(p) for p in _ligados(session) if p["cpf"] != cpf))
    alvo = sorted(set(chapas) - de_outros - {None})
    dias = consulta(session, """select chapa, data::text as data from he_batidas
        where origem = 'bruto' and chapa = any($1::text[])""", [alvo]) if alvo else []
    errados = [x for x in dias if bruto.chapa_do_dia(x["data"], atual, anteriores) != x["chapa"]]
    _apagar_provisorios(session, errados)
    return len(errados)


def _ligar_por_nome(session):
    """CPF sem chapa recebe a chapa de quem tem o mesmo nome no ponto tratado ou no cadastro, se for um só."""
    pendentes = consulta(session, "select cpf, nome from he_cpf where chapa is null")
    if not pendentes:
        return 0
    ligadas = set().union(*(_chapas_da_pessoa(p) for p in _ligados(session)))
    achados = bruto.ligar_por_nome(pendentes, [*_chapas_do_ponto(session), *_chapas_do_cadastro(session)], ligadas)
    if achados:
        consulta(session, """update he_cpf f set chapa = a.chapa, atualizado_em = now()
            from jsonb_to_recordset($1::jsonb) as a(cpf text, chapa text) where f.cpf = a.cpf and f.chapa is null""",
                 [json.dumps(achados)])
    return len(achados)


def _derivar_bruto(session, de, ate):
    """Remonta os dias provisórios entre 'de' e 'ate' (dia do turno) a partir das marcações."""
    ligadas = _ligar_por_nome(session)
    linhas = consulta(session, """select m.cpf, f.chapa, f.anteriores, m.marcada_em, m.gravada_em from he_marcacoes m
        join he_cpf f on f.cpf = m.cpf and f.chapa is not null
        where m.marcada_em >= ($1::date - 1) and m.marcada_em < ($2::date + 2)""", [de, ate])
    por_pessoa, futuras = {}, 0
    for x in linhas:
        if not bruto.marcacao_valida(x["marcada_em"], x["gravada_em"]):
            futuras += 1
            continue
        por_pessoa.setdefault(x["cpf"], (x, []))[1].append(x["marcada_em"])
    chapas = sorted(set().union(*(_chapas_da_pessoa(p) for p, _ in por_pessoa.values())))
    tratados = {(x["chapa"], x["data"]) for x in consulta(
        session, f"select chapa, data::text as data from he_batidas where origem = 'tratado' and {SQL.TRATADO_FECHADO} and data between $1::date and $2::date", [de, ate])}
    nomes = {x["chapa"]: x for x in consulta(
        session, "select distinct on (chapa) chapa, nome, funcao from he_batidas where chapa = any($1::text[]) order by chapa, data desc", [chapas])}
    novas, mantidos = {}, 0
    for pessoa, marcas in por_pessoa.values():
        for turno in bruto.agrupar_turnos(marcas):
            dia = turno[0].date().isoformat()
            if not de <= dia <= ate:
                continue
            chapa = bruto.chapa_do_dia(dia, pessoa["chapa"], pessoa.get("anteriores"))
            ficha = nomes.get(chapa) or {}
            if (chapa, dia) in tratados:
                mantidos += 1
                continue
            linha = bruto.linha_do_turno(chapa, ficha.get("nome"), ficha.get("funcao"), turno)
            # dois turnos começando no mesmo dia: fica o mais completo (uma marcação solta não vale)
            if linha and len(linha["p"]) > len((novas.get((chapa, dia)) or {"p": []})["p"]):
                novas[(chapa, dia)] = linha
    # dia provisório que as marcações não formam mais: a batida solta da manhã passa a ser a
    # saída da véspera quando chega o arquivo com a entrada
    antigos = consulta(session, """select chapa, data::text as data from he_batidas
        where origem = 'bruto' and chapa = any($1::text[]) and data between $2::date and $3::date""", [chapas, de, ate])
    _apagar_provisorios(session, [x for x in antigos if (x["chapa"], x["data"]) not in novas])
    novas = list(novas.values())
    criados = alterados = 0
    for i in range(0, len(novas), 1000):
        r = consulta(session, SQL.SQL_BRUTO, [json.dumps(novas[i:i + 1000], ensure_ascii=False)])[0]
        criados += r["novas"]
        alterados += r["alteradas"]
    session.commit()
    return {"ligadas_agora": ligadas, "dias_novos": criados, "dias_atualizados": alterados, "dias_tratados_mantidos": mantidos,
            "marcacoes_com_data_futura": futuras, "pendentes": len(_pendentes_de_chapa(session))}


@bp.route("/api/he-bruto", methods=["POST"])
@auth.exige_permissao(auth.GERENCIAR_HORAS_EXTRAS)
def ponto_bruto():
    c = _corpo()
    if c is None:
        return erro("Envie os dados em JSON.", 400)
    acao = c.get("acao")

    def executar(session):
        if acao == "status":
            pendentes = _pendentes_de_chapa(session)
            mostrados = pendentes[:300]
            ponto, ligados = _chapas_do_ponto(session), _ligados(session)
            sugestoes = _sugestoes_de_chapa(session, mostrados, ponto, ligados)
            return responder({**_resumo_bruto(session),
                              "pendentes": [{"cpf": x["cpf"], "nome": x["nome"], "sugestao": sugestoes.get(x["cpf"])} for x in mostrados],
                              "total_pendentes": len(pendentes),
                              "trocas": bruto.possiveis_trocas(ligados, ponto)})

        if acao == "lote":
            marcacoes, funcionarios = c.get("marcacoes") or [], c.get("funcionarios") or []
            if not isinstance(marcacoes, list) or not isinstance(funcionarios, list) or len(marcacoes) > LOTE_BRUTO or len(funcionarios) > LOTE_BRUTO:
                return erro("Lote inválido ou grande demais.", 400)
            limpas = []
            for m in marcacoes:
                if not isinstance(m, dict) or not re.fullmatch(r"\d{11}", str(m.get("cpf") or "")):
                    return erro("Marcação com CPF inválido.", 400)
                limpas.append({"cpf": m["cpf"], "m": str(m.get("m"))[:16], "g": str(m.get("g"))[:16],
                               "n": m.get("n") if isinstance(m.get("n"), int) else None,
                               "c": regras.texto(m.get("c"), 4), "o": bool(m.get("o"))})
            pessoas = [{"cpf": f["cpf"], "nome": regras.texto(f.get("nome"), 120)} for f in funcionarios
                       if isinstance(f, dict) and re.fullmatch(r"\d{11}", str(f.get("cpf") or ""))]
            novas = 0
            if limpas:
                novas = consulta(session, """with i as (
                    insert into he_marcacoes (cpf, marcada_em, gravada_em, nsr, coletor, online)
                    select cpf, m::timestamp, g::timestamp, n, c, o
                      from jsonb_to_recordset($1::jsonb) as r(cpf text, m text, g text, n bigint, c text, o boolean)
                    on conflict (cpf, marcada_em) do nothing returning 1) select count(*)::int as n from i""",
                                 [json.dumps(limpas)])[0]["n"]
            if pessoas:
                consulta(session, """insert into he_cpf (cpf, nome)
                    select cpf, nome from jsonb_to_recordset($1::jsonb) as r(cpf text, nome text)
                    on conflict (cpf) do update set nome = excluded.nome where he_cpf.nome is distinct from excluded.nome""",
                         [json.dumps(pessoas)])
            session.commit()
            return responder({"recebidas": len(limpas), "novas": novas})

        if acao == "derivar":
            de, ate = regras.data_real(c.get("de")), regras.data_real(c.get("ate"))
            if not de or not ate or ate < de or (date.fromisoformat(ate) - date.fromisoformat(de)).days > 62:
                return erro("Informe o período (de e até, no máximo 62 dias).", 400)
            return responder(_derivar_bruto(session, de, ate))

        if acao == "ligar":
            falha = _ligar_cpf(session, str(c.get("cpf") or ""), regras.texto(c.get("chapa"), 20))
            if falha:
                return erro(falha, 404 if "não encontrada" in falha else 400)
            session.commit()
            return responder({"ok": True})

        # as linhas preenchidas de uma vez: liga as boas e devolve o motivo das outras
        if acao == "ligar_varios":
            pares = c.get("pares")
            if not isinstance(pares, list) or not 0 < len(pares) <= 300 or not all(isinstance(x, dict) for x in pares):
                return erro("Informe as pessoas e as chapas.", 400)
            pares = [(str(x.get("cpf") or ""), regras.texto(x.get("chapa"), 20)) for x in pares]
            repetidas = {chapa for chapa, n in Counter(chapa for _, chapa in pares).items() if n > 1}
            donos = {chapa: p["cpf"] for p in _ligados(session) for chapa in _chapas_da_pessoa(p)}
            erros, ligadas = {}, 0
            for cpf, chapa in pares:
                if chapa in repetidas:
                    falha = "A mesma chapa foi informada para mais de uma pessoa."
                elif donos.get(chapa, cpf) != cpf:
                    falha = "Esta chapa já está ligada a outra pessoa do relógio."
                else:
                    falha = _ligar_cpf(session, cpf, chapa)
                if falha:
                    erros[cpf] = falha
                else:
                    ligadas += 1
            session.commit()
            return responder({"ligadas": ligadas, "erros": erros})

        # resposta ao aviso "possível troca de chapa"
        if acao in ("trocar", "recusar_troca"):
            cpf = str(c.get("cpf") or "")
            pessoa = consulta(session, "select cpf, chapa, anteriores, recusadas from he_cpf where cpf = $1 and chapa is not null for update", [cpf])
            aviso = next((x for x in bruto.possiveis_trocas(_ligados(session), _chapas_do_ponto(session))
                          if x["cpf"] == cpf and x["antiga"] == c.get("antiga") and x["nova"] == c.get("nova")), None) if pessoa else None
            if not aviso:
                return erro("Este aviso mudou. Atualize a página e confira de novo.", 409)
            pessoa = pessoa[0]
            if acao == "recusar_troca":
                consulta(session, "update he_cpf set recusadas = recusadas || $2::jsonb, atualizado_em = now() where cpf = $1",
                         [cpf, json.dumps([aviso["outra"]])])
                session.commit()
                return responder({"ok": True})
            # a chapa nova vale desde o primeiro dia em que aparece no ponto tratado
            anteriores = bruto.registrar_troca(pessoa["anteriores"], aviso["antiga"], aviso["nova"], aviso["desde"])
            # a chapa que veio depois da antiga pode não ser a última que a pessoa teve
            atual = aviso["nova"] if aviso["antiga"] == pessoa["chapa"] else pessoa["chapa"]
            if atual != aviso["nova"]:
                anteriores = sorted([*anteriores, *(x for x in pessoa["anteriores"] if x["chapa"] == aviso["nova"])], key=lambda x: x["ate"])
            consulta(session, "update he_cpf set chapa = $2, anteriores = $3::jsonb, origem = 'manual', atualizado_em = now() where cpf = $1",
                     [cpf, atual, json.dumps(anteriores)])
            apagados = _apagar_provisorios_fora_de_lugar(
                session, cpf, _chapas_da_pessoa({"chapa": atual, "anteriores": anteriores}), atual, anteriores)
            session.commit()
            return responder({"ok": True, "provisorios_apagados": apagados})
        return erro("Ação inválida.", 400)

    return _com_sessao(executar)


# ------------------------------------------------------------
# Meta de horas extras por coordenador (uma por mês, em he_config)
# ------------------------------------------------------------

PREFIXO_META = "meta|"
MES_META = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
META_MAXIMA = 99999


def _ler_metas(session):
    """[[mes, coordenador, horas]] de todos os meses."""
    saida = []
    for x in consulta(session, "select chave, valor from he_config where chave like 'meta|%' order by chave"):
        partes = x["chave"].split("|", 2)
        try:
            saida.append([partes[1], partes[2], float(x["valor"])])
        except (IndexError, ValueError):
            continue
    return saida


@bp.route("/api/he-metas", methods=["POST"])
@auth.exige_permissao(auth.GERENCIAR_HORAS_EXTRAS)
def gravar_metas():
    c = _corpo()
    if c is None:
        return erro("Envie os dados em JSON.", 400)
    mes = str(c.get("mes") or "")
    metas = c.get("metas")
    if not MES_META.match(mes):
        return erro("Informe o mês da meta (AAAA-MM).", 400)
    if not isinstance(metas, list) or len(metas) > 500:
        return erro("Lista de metas inválida.", 400)
    limpas = {}
    for m in metas:
        coord = regras.texto(m.get("coord") if isinstance(m, dict) else None, 120)
        if not coord or "|" in coord:
            return erro("Coordenador inválido na lista.", 400)
        bruto = m.get("horas")
        if bruto is None or str(bruto).strip() == "":
            limpas[coord] = None
            continue
        try:
            horas = round(float(str(bruto).replace(",", ".")), 2)
        except ValueError:
            return erro(f"Meta inválida para {coord}.", 400)
        if not 0 <= horas <= META_MAXIMA:
            return erro(f"A meta de {coord} deve ficar entre 0 e {META_MAXIMA} horas.", 400)
        limpas[coord] = horas

    def executar(session):
        for coord, horas in limpas.items():
            chave = f"{PREFIXO_META}{mes}|{coord}"
            if horas is None:
                consulta(session, "delete from he_config where chave = $1", [chave])
            else:
                consulta(session, """insert into he_config (chave, valor) values ($1, $2)
                    on conflict (chave) do update set valor = excluded.valor""", [chave, str(horas)])
        session.commit()
        return responder({"metas": _ler_metas(session)})

    return _com_sessao(executar)


@bp.route("/api/he-carga", methods=["POST"])
@auth.exige_permissao(auth.GERENCIAR_HORAS_EXTRAS)
def carga_de_planilha():
    usuario = auth.usuario_logado()
    c = _corpo()
    if c is None:
        return erro("Envie os dados em JSON.", 400)
    acao = c.get("acao")

    def executar(session):
        if acao == "previa":
            return _previa(session, c)

        if acao == "iniciar":
            tipo = c.get("tipo")
            if tipo not in regras.NORMALIZAR:
                return erro("Tipo de carga inválido.", 400)
            periodo = regras.data_real(c.get("periodo")) if tipo in COM_PERIODO else None
            if tipo in COM_PERIODO and not periodo:
                return erro("Informe a data de fechamento do período do banco de horas.", 400)
            r = consulta(session, "insert into he_cargas (tipo, arquivo, usuario_id, usuario_nome, periodo_ini, periodo_fim) values ($1, $2, $3, $4, $5::date, $5::date) returning id::text as id",
                         [tipo, regras.texto(c.get("arquivo"), 200), usuario["id"], usuario["nome"], periodo])
            session.commit()
            return responder({"carga": r[0]["id"]})

        identificador = regras.texto(c.get("carga"), 18)
        if not identificador.isdigit():
            return erro("Carga inválida.", 400)
        achada = consulta(session, "select id::text as id, tipo, usuario_id::text as usuario_id, concluida_em, periodo_fim::text as periodo_fim from he_cargas where id = $1", [identificador])
        if not achada or achada[0]["usuario_id"] != str(usuario["id"]):
            return erro("Carga não encontrada.", 404)
        atual = achada[0]
        if atual["concluida_em"]:
            return erro("Esta carga já foi concluída. Inicie outra.", 409)

        if acao == "lote":
            falha = _erro_de_lote(c)
            if falha:
                return falha
            tipo = atual["tipo"]
            linhas, erros, duplicadas = _separar(tipo, c["linhas"])
            if not linhas:
                return erro("Nenhuma linha válida neste lote.", 400)
            argumentos = [json.dumps(linhas, ensure_ascii=False), identificador]
            if tipo in COM_PERIODO:
                argumentos.append(atual["periodo_fim"])
            r = consulta(session, _SQL_DA_CARGA[tipo], argumentos)[0]
            if tipo == "cadastro":
                # o vínculo de quem está no Gerenciador vale sobre o da planilha
                consulta(session, SQL.SINCRONIZAR_FORCADO, [[x["chapa"] for x in linhas]])
            iguais = len(linhas) - r["novas"] - r["alteradas"]
            datas = sorted(x["data"] for x in linhas) if tipo == "batidas" else []
            consulta(session, """update he_cargas set linhas = linhas + $2, novas = novas + $3, alteradas = alteradas + $4, iguais = iguais + $5,
                periodo_ini = case when $6::date is null then periodo_ini else least(coalesce(periodo_ini, $6::date), $6::date) end,
                periodo_fim = case when $7::date is null then periodo_fim else greatest(coalesce(periodo_fim, $7::date), $7::date) end
              where id = $1""",
                [identificador, len(linhas), r["novas"], r["alteradas"], iguais,
                 datas[0] if datas else None, datas[-1] if datas else None])
            session.commit()
            return responder({"linhas": len(linhas), "novas": r["novas"], "alteradas": r["alteradas"], "iguais": iguais,
                              "duplicadas": duplicadas, "invalidas": len(erros), "erros": erros[:50]})

        if acao == "concluir":
            r = consulta(session, """update he_cargas set concluida_em = now() where id = $1
                returning id::text as id, tipo, arquivo, linhas, novas, alteradas, iguais, periodo_ini::text as periodo_ini, periodo_fim::text as periodo_fim""", [identificador])
            session.commit()
            return responder(r[0])
        return erro("Ação inválida.", 400)

    return _com_sessao(executar)
