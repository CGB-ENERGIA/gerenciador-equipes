"""Horas Extras: as rotas que horas-extras.html (vinda da Gestão) já chama, com
os mesmos parâmetros e respostas.

    /api/he-analise   totais e detalhe dia a dia (quem vê HE, no escopo)
    /api/he-dados     leituras do módulo (idem)
    /api/he-base      vínculo de cada pessoa, que vem do Gerenciador (só leitura)
    /api/he-carga     cargas de planilha em lotes (gerenciar)

Ler respeita o escopo da conta (jornada_escopo.py). Gravar é trabalho de quem
tem gerenciar_horas_extras, que vale para a base toda.
"""

import json
from datetime import date, timedelta

from flask import Blueprint, request

import auth
import he_regras as regras
import jornada_escopo as escopos
import jornada_he as nucleo
import sql_horas as SQL
import vinculo
from database.database import SessionLocal
from nucleo.gerentes import gerentes_por_chapa

bp = Blueprint("horas_extras", __name__)

erro = nucleo.erro
responder = nucleo.responder

MAX_LOTE_CARGA = 1500
PAGINA = 6000
LIMITE_CHAPAS = 5000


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
    import escala_prevista
    import ponto_diario  # tardio: ponto_diario importa este módulo

    faixa = consulta(session, "select min(data) as de, max(data) as ate from he_batidas")[0]
    inicio = max(date.fromisoformat(str(de)[:10]) if de else faixa["de"], escala_prevista.INICIO_PREVISTO_ESCALA)
    fim = date.fromisoformat(str(ate)[:10]) if ate else faixa["ate"]
    if not inicio or not fim or fim < inicio:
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
    if acao in ("impares", "quando", "resumo") and c.get("chapas") is not None:
        lista = c["chapas"]
        if not isinstance(lista, list) or len(lista) > LIMITE_CHAPAS:
            return erro("Lista de colaboradores inválida.", 400)
        pedidas = [x for x in (regras.texto(v, 20) for v in lista) if x]

    def executar(session):
        escopo = _escopo(session)
        fora = _inativos(session) if acao in ("banco", "impares", "quando", "resumo") else set()

        if acao == "dias":
            chapa = regras.texto(c.get("chapa"), 20)
            if not chapa:
                return erro("Informe a chapa.", 400)
            if not escopos.no_escopo(escopo, chapa):
                return erro(f"{nucleo.FORA_DO_ESCOPO}.", 403)
            return responder({"dias": consulta(session, SQL.SQL_DIAS, [de, ate, tol, [chapa], _previsto_da_jornada(session, de, ate, [chapa])])})

        if acao == "banco":
            ref = regras.data_real(c.get("ref"))
            if not ref:
                return erro("Informe a data de referência (AAAA-MM-DD).", 400)
            inicio = _inicio_do_periodo(ref)
            linhas = consulta(session, SQL.SQL_BANCO_DIN, [inicio, None, tol, None, ref, _previsto_da_jornada(session, inicio, None, None)])
            ultimo = consulta(session, "select max(data)::text as ate from he_batidas where data > $1::date", [ref])
            colunas = ("chapa", "nome", "funcao", "ea", "aa", "ee", "ae", "he_ate", "he_apos")
            return responder({
                "ref": ref, "de": inicio, "ate": ultimo[0]["ate"],
                "linhas": [[x[k] for k in colunas] for x in linhas
                           if x["chapa"] not in fora and escopos.no_escopo(escopo, x["chapa"])],
            })

        if acao not in ("impares", "quando", "resumo"):
            return erro("Ação inválida.", 400)
        chapas = _chapas_permitidas(session, escopo, pedidas)
        if fora:
            if chapas is None:
                chapas = [r["chapa"] for r in consulta(session, "select distinct chapa from he_batidas")]
            chapas = [x for x in chapas if x not in fora]

        if acao == "impares":
            return responder({"linhas": consulta(session, """
                select chapa, data::text as data, batidas from he_batidas
                 where jsonb_array_length(batidas) % 2 = 1
                   and ($1::date is null or data >= $1::date) and ($2::date is null or data <= $2::date)
                   and ($3::text[] is null or chapa = any($3::text[]))
                 order by data desc, chapa limit 3000""", [de, ate, chapas])})

        if acao == "quando":
            tipo = "semana" if c.get("tipo") == "semana" else "dow"
            valor = str(c.get("valor") if c.get("valor") is not None else "")
            valido = regras.data_real(valor) if tipo == "semana" else valor in "0123456" and len(valor) == 1
            if not valido:
                return erro("Valor inválido.", 400)
            return responder({"linhas": consulta(session, SQL.SQL_QUANDO, [de, ate, tol, chapas, valor, tipo, _previsto_da_jornada(session, de, ate, chapas)])})

        r = consulta(session, SQL.SQL_RESUMO, [de, ate, tol, chapas, _previsto_da_jornada(session, de, ate, chapas)])[0]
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
            cargas = consulta(session, """select id::text as id, tipo, arquivo, usuario_nome, iniciada_em, concluida_em, linhas, novas, alteradas, iguais,
                periodo_ini::text as periodo_ini, periodo_fim::text as periodo_fim from he_cargas order by id desc limit 15""")
            cadastro = consulta(session, "select count(*)::int as chapas from he_cadastro")[0]
            bancos = consulta(session, "select periodo::text as periodo, count(*)::int as linhas, count(distinct chapa)::int as colaboradores from he_banco group by periodo order by periodo desc")
            dins = consulta(session, "select referencia::text as periodo, count(*)::int as colaboradores from he_banco_din group by referencia order by referencia desc")
            meses = consulta(session, "select to_char(data, 'YYYY-MM') as mes, count(*)::int as linhas, count(distinct chapa)::int as colaboradores, count(distinct data)::int as dias, min(data)::text as de, max(data)::text as ate from he_batidas group by 1 order by 1")
            return responder({**r, "cadastro": cadastro["chapas"], "cargas": cargas, "bancos": bancos, "dins": dins, "meses": meses})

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


def _sem_motivo(linha):
    """Quem não vê o motivo de afastamento no Gerenciador também não vê aqui."""
    limpa = {k: (None if k in regras.SENSIVEIS else v) for k, v in linha.items()}
    if "bruto" in limpa:
        limpa["bruto"] = {}
    return limpa


@bp.route("/api/he-base", methods=["GET"])
@auth.exige_permissao(auth.VER_HORAS_EXTRAS)
def base_ler():
    usuario = auth.usuario_logado()
    chapa = request.args.get("chapa")
    mostrar = (lambda x: x) if auth.pode_ver_motivo_fora_de_operacao(usuario) else _sem_motivo

    def executar(session):
        escopo = _escopo(session)
        if chapa:
            if not escopos.no_escopo(escopo, chapa):
                return erro(f"{nucleo.FORA_DO_ESCOPO}.", 403)
            linhas = consulta(session, "select *, to_char(admissao, 'YYYY-MM-DD') as admissao from he_base where chapa = $1", [chapa])
            return responder({"linha": mostrar(linhas[0])}) if linhas else erro("Chapa não encontrada.", 404)
        linhas = consulta(session, """select chapa, grupo, nome, funcao, tipo_funcao, secao, situacao, to_char(admissao, 'YYYY-MM-DD') as admissao, rateio, grpccusto, tipo_ccusto,
            observacao, afastado, desligamento, base, equipe, tipo_equipe, funcao_vaga, vaga, setor, supervisor, coordenador, subsetor, funcao_setor,
            chapa_responsavel, responsavel, chapa_chefe, chefe_imediato, alocado_por, alocado_em, fora_operacao, justificativa, justificado_por, data_justificativa, manual
          from he_base order by nome""")
        ultima = consulta(session, "select arquivo, usuario_nome as usuario, concluida_em as quando, linhas from he_cargas where tipo = 'cadastro' and concluida_em is not null order by id desc limit 1")
        return responder({
            "linhas": [mostrar(x) for x in linhas if escopos.no_escopo(escopo, x["chapa"])],
            "ultima": ultima[0] if ultima else None,
        })

    return _lendo(executar)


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
        return consulta(session, """select chapa, data::text as data, batidas as p, previsto as s, htrab as ht, hbase as hb, x_ent as xe, x_alm as xa, x_sai as xs, x_ent2 as xe2, x_sai2 as xs2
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
        mudancas = regras.mudancas_da_carga(tipo, o, atual)
        if not mudancas:
            r["iguais"] += 1
            continue
        r["alteradas"] += 1
        if len(r["atualizados"]) < 300:
            r["atualizados"].append({**regras.MOSTRA[tipo](o), "mudancas": mudancas})
    return responder(r)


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
