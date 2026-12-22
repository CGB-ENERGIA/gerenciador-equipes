"""O vínculo da Jornada e das Horas Extras vem sempre do Gerenciador.

As duas telas consultam a tabela he_base. Antes de ler, atualizar() confere se o
cadastro, as equipes ou as alocações mudaram (uma consulta só) e, se mudaram,
refaz a he_base a partir deles. Ninguém sincroniza nem edita vínculo à mão.

Quem foi excluído do cadastro sai também daqui. Quem foi desligado e saiu da
vaga continua na escala até a data do desligamento (tp/sai).
"""

import json

from sqlalchemy import text

from he import he_regras as regras
from he import sql_horas as SQL
from database.models import Colaborador
from integracoes.integracao import montar_linhas

TABELAS = (
    "colaboradores", "rateios", "equipes", "composicoes_equipes",
    "membros_equipes", "alocacoes_indiretos",
)
NA_ESCALA = ("Alocado", "Indireto")
AUTOR = "Gerenciador de Equipes"
_COLUNAS = tuple(k for k in regras.CAMPOS_COMPARA if k != "admissao")


def montar(session):
    """As linhas do Gerenciador no formato da he_base, inclusive o que a
    integração externa não entrega (observação e motivo de fora de operação):
    aqui é o mesmo banco, e a leitura esconde de quem não pode ver."""
    from nucleo.comum import data_br  # tardio: nucleo importa este módulo

    motivos = {
        c.CHAPA: {
            "observacao": c.OBSERVACAO,
            "afastado": "SIM" if c.AFASTADO and not c.DATA_DESLIGAMENTO else "",
            "desligamento": data_br(c.DATA_DESLIGAMENTO),
            "justificativa": c.JUSTIFICATIVA_AFASTAMENTO,
            "justificado_por": c.AFASTADO_POR,
            "data_justificativa": data_br(c.AFASTADO_EM),
        }
        for c in session.query(Colaborador).all()
    }
    linhas = (
        regras.normalizar_base_he({**x, **motivos.get(x["chapa"], {})})
        for x in montar_linhas(session)
    )
    return [x for x in linhas if x]


def planejar(feed, banco):
    """(a gravar, a excluir, desligados que saíram da escala). 'banco' é
    {chapa: linha da he_base}."""
    gravar, saidas, vistos = [], {}, set()
    for x in feed:
        vistos.add(x["chapa"])
        a = banco.get(x["chapa"])
        if a is not None and not a.get("manual") and regras.iguais(x, a):
            continue
        gravar.append(x)
        if a and a.get("grupo") in NA_ESCALA and x.get("desligamento") and x["grupo"] not in NA_ESCALA:
            saidas[x["chapa"]] = x["desligamento"]
    excluir = [chapa for chapa in banco if chapa not in vistos]
    # cadastro que chega pela metade é falha de leitura, não exclusão em massa
    if len(feed) < len(banco) * 0.5:
        excluir = []
    return gravar, excluir, saidas


def _assinatura(session):
    partes = ", ".join(
        f"(select md5(coalesce(string_agg(t::text, '|' order by t::text), '')) from {tabela} t)"
        for tabela in TABELAS
    )
    return session.execute(text(f"select md5(concat_ws('|', {partes}))")).scalar()


def _aplicar(session, consulta, primeira_vez):
    colunas = ", ".join(("chapa", "manual") + _COLUNAS)
    banco = {
        r["chapa"]: r
        for r in consulta(session, f"select {colunas}, to_char(admissao, 'YYYY-MM-DD') as admissao from he_base")
    }
    feed = montar(session)
    gravar, excluir, saidas = planejar(feed, banco)

    # a saída usa a filiação que a pessoa tinha: antes de gravar a nova
    if saidas:
        for chapa, dia in saidas.items():
            consulta(session, "update he_base set desligamento = $2 where chapa = $1", [chapa, dia])
        consulta(session, SQL.GUARDAR_SAIDAS, [list(saidas), AUTOR])

    tipos = ", ".join(f"{k} text" for k in _COLUNAS)
    selecao = ", ".join(f"r.{k}" for k in _COLUNAS)
    trocas = ", ".join(f"{k} = excluded.{k}" for k in _COLUNAS + ("admissao", "bruto"))
    for i in range(0, len(gravar), 300):
        consulta(session, f"""
            insert into he_base (chapa, {', '.join(_COLUNAS)}, admissao, bruto)
            select r.chapa, {selecao}, r.admissao::date, coalesce(r.bruto, '{{}}'::jsonb)
              from jsonb_to_recordset($1::jsonb) as r(chapa text, {tipos}, admissao text, bruto jsonb)
            on conflict (chapa) do update set {trocas}, manual = false, editado_por = null,
              editado_em = null, atualizado_em = now()""",
            [json.dumps(gravar[i:i + 300], ensure_ascii=False)])

    vinculos = [x["chapa"] for x in (feed if primeira_vez else gravar)]
    if vinculos:
        consulta(session, SQL.SINCRONIZAR_FORCADO, [vinculos])
    if excluir:
        consulta(session, "delete from he_base where chapa = any($1::text[])", [excluir])
        consulta(session, "delete from he_cadastro where chapa = any($1::text[])", [excluir])
    return len(gravar), len(excluir)


def atualizar(session):
    """Deixa a he_base igual ao Gerenciador. Barato quando nada mudou. Uma falha
    aqui não derruba a tela: ela abre com o que já havia."""
    if session.get_bind().dialect.name != "postgresql":
        return  # o SQL é do Postgres; os testes usam SQLite
    from jornada.jornada_he import consulta_posicional as consulta  # tardio: ciclo de import

    try:
        atual = _assinatura(session)
        guardada = session.execute(text("select assinatura from he_vinculo where id = 1")).scalar()
        if atual == guardada:
            return
        # duas telas abrindo juntas: a segunda espera e não refaz
        session.execute(text("select pg_advisory_xact_lock(hashtext('he_vinculo'))"))
        guardada = session.execute(text("select assinatura from he_vinculo where id = 1")).scalar()
        if atual != guardada:
            gravadas, excluidas = _aplicar(session, consulta, guardada is None)
            session.execute(text(
                "insert into he_vinculo (id, assinatura) values (1, :a) "
                "on conflict (id) do update set assinatura = excluded.assinatura, atualizado_em = now()"
            ), {"a": atual})
            print(f"[INFO] vinculo: {gravadas} gravadas, {excluidas} excluidas")
        session.commit()
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] vinculo.atualizar: {erro}")
