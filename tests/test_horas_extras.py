"""Horas Extras: regras de carga (contra valores gerados pelo código original da
Gestão, em he_referencia.json) e as rotas (permissão e escopo; o SQL do
Postgres é trocado por um falso)."""

import json
import re
from pathlib import Path

import pytest

import app as modulo_app

from he import he_regras as regras
from he import horas_extras
from jornada import jornada_he
from tests.test_regras_acesso_jornada import ADMIN, SUP_BACABAL, sessao  # noqa: F401
from tests.test_rotas_jornada import banco, cliente  # noqa: F401

REFERENCIA = json.loads((Path(__file__).parent / "he_referencia.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("tipo", sorted(REFERENCIA))
def test_normalizacao_igual_a_original(tipo):
    for caso in REFERENCIA[tipo]:
        # o abono é só daqui: sem ele, o hash continua o de lá
        esperado = {**caso["saida"], "ab": 0} if tipo == "batidas" and caso["saida"] else caso["saida"]
        assert regras.NORMALIZAR[tipo](caso["entrada"]) == esperado


def test_abono_muda_o_hash_e_aparece_na_previa():
    linha = {"chapa": "1", "data": "2026-11-16", "p": [], "s": [480, 720, 840, 1080], "ht": 0, "hb": 480}
    sem, com = regras.normalizar_batida(linha), regras.normalizar_batida({**linha, "ab": 480})
    assert (sem["ab"], com["ab"]) == (0, 480) and sem["hash"] != com["hash"]
    assert regras.normalizar_batida({**linha, "ab": 0})["hash"] == sem["hash"]
    assert regras.mudancas_da_carga("batidas", com, sem) == [{"campo": "ABONO", "de": "00:00", "para": "08:00"}]


@pytest.mark.parametrize("linha, motivo", [
    ({"chapa": ""}, "chapa em branco"),
    ({"chapa": "1", "data": "2026-02-31", "p": []}, "data da batida inválida"),
    ({"chapa": "1", "data": "2026-02-01", "p": [1500]}, "horário de batida fora de 00:00 a 23:59"),
])
def test_linha_de_batida_recusada(linha, motivo):
    assert regras.normalizar_batida(linha) is None
    assert regras.motivo_invalida("batidas", linha) == motivo


def test_periodo_comeca_no_dia_16():
    assert horas_extras._inicio_do_periodo("2026-11-20") == "2026-11-16"
    assert horas_extras._inicio_do_periodo("2026-01-05") == "2025-12-16"


def test_lote_com_repeticao_fica_com_a_ultima():
    base = {"tipo": "base", "chave": "a"}
    linhas, erros, duplicadas = horas_extras._separar(
        "premissas", [{**base, "valor": "1"}, {**base, "valor": "2"}, {**base, "valor": ""}]
    )
    assert [x["valor"] for x in linhas] == ["2"]
    assert (len(erros), duplicadas) == (1, 1)


@pytest.fixture
def consultas(banco, monkeypatch):  # noqa: F811
    """Anota o SQL das rotas de HE e devolve o que o teste preparar."""
    monkeypatch.setattr(horas_extras, "SessionLocal", jornada_he.SessionLocal)
    feitas, respostas = [], {}

    def falso(session, sql, parametros=()):
        texto = " ".join(sql.split())
        feitas.append((texto, list(parametros)))
        for trecho, linhas in respostas.items():
            if trecho in texto:
                return linhas
        return []

    monkeypatch.setattr(horas_extras, "consulta", falso)
    # o previsto da Escala tem teste próprio; aqui as rotas recebem "nenhum dia"
    monkeypatch.setattr(horas_extras, "_previsto_da_jornada", lambda *a, **k: "[]")
    return feitas, respostas


def test_sem_login_nao_le(consultas):
    anonimo = modulo_app.app.test_client()
    assert anonimo.get("/api/he-dados?tipo=colabs").status_code == 401


def test_supervisor_so_le_quem_esta_no_escopo(consultas, banco):  # noqa: F811
    _, respostas = consultas
    respostas["from he_cadastro"] = [{"chapa": "100"}, {"chapa": "999999"}]
    sup = cliente(SUP_BACABAL)
    corpo = sup.get("/api/he-dados?tipo=cadastro").get_json()
    assert "999999" not in [x["chapa"] for x in corpo["cadastro"]]
    assert sup.post("/api/he-analise", json={"acao": "dias", "chapa": "999999"}).status_code == 403


@pytest.mark.parametrize("rota", ["/api/he-carga", "/api/he-metas"])
def test_supervisor_nao_grava(consultas, rota):
    feitas, _ = consultas
    assert cliente(SUP_BACABAL).post(rota, json={"acao": "previa"}).status_code == 403
    assert feitas == []


def test_resumo_do_supervisor_vai_com_a_lista_dele(consultas):
    feitas, respostas = consultas
    respostas["he_prev as"] = [{"colabs": [], "sem": [], "dow": []}]
    resposta = cliente(SUP_BACABAL).post("/api/he-analise", json={"acao": "resumo", "chapas": ["999999"]})
    assert resposta.status_code == 200
    assert feitas[-1][1][3] == []  # nada de fora entra na conta


def test_admin_resume_a_base_toda(consultas):
    feitas, respostas = consultas
    respostas["he_prev as"] = [{"colabs": [], "sem": [], "dow": []}]
    assert cliente(ADMIN).post("/api/he-analise", json={"acao": "resumo"}).status_code == 200
    assert feitas[-1][1] == [None, None, 10, None, "[]", "[]"]


def test_sem_cadastro_ou_desligado_fica_fora_do_indicador(consultas):
    feitas, respostas = consultas
    respostas["not exists (select 1 from he_base a"] = [{"chapa": "200"}]
    respostas["select distinct chapa from he_batidas"] = [{"chapa": "100"}, {"chapa": "200"}]
    respostas["he_prev as"] = [{"colabs": [], "sem": [], "dow": []}]
    # a consulta dos inativos também casa com o segundo trecho: a ordem acima decide
    assert cliente(ADMIN).post("/api/he-analise", json={"acao": "resumo"}).status_code == 200
    assert feitas[-1][1][3] == ["100"]


def test_nao_existe_mais_cadastro_proprio(consultas):
    admin = cliente(ADMIN)
    for rota in ("/api/he-base", "/api/he-cadastro", "/api/he-sync"):
        assert admin.post(rota, json={"acao": "editar"}).status_code in (404, 405), rota


def test_meta_por_coordenador_grava_e_apaga(consultas):
    feitas, respostas = consultas
    respostas["select chave, valor from he_config where chave like"] = [{"chave": "meta|2026-12|ANA SOUZA", "valor": "120.0"}]
    r = cliente(ADMIN).post("/api/he-metas", json={"mes": "2026-12", "metas": [
        {"coord": "ANA SOUZA", "horas": "120,5"}, {"coord": "JOSE LIMA", "horas": ""}]})
    assert r.status_code == 200
    assert r.get_json()["metas"] == [["2026-12", "ANA SOUZA", 120.0]]
    sqls = [t for t, _ in feitas]
    assert any("insert into he_config" in t for t in sqls)
    assert any("delete from he_config" in t for t in sqls)
    assert ["meta|2026-12|ANA SOUZA", "120.5"] in [p for t, p in feitas if "insert into he_config" in t]


@pytest.mark.parametrize("corpo", [
    {"mes": "2026-13", "metas": []},
    {"mes": "2026-12", "metas": [{"coord": "A|B", "horas": 1}]},
    {"mes": "2026-12", "metas": [{"coord": "ANA", "horas": -3}]},
    {"mes": "2026-12", "metas": [{"coord": "ANA", "horas": "abc"}]},
])
def test_meta_invalida_e_recusada(consultas, corpo):
    feitas, _ = consultas
    assert cliente(ADMIN).post("/api/he-metas", json=corpo).status_code == 400
    assert feitas == []


def test_previsto_da_jornada_sem_nenhuma_batida_carregada(monkeypatch):
    monkeypatch.setattr(horas_extras, "consulta", lambda *a: [{"de": None, "ate": None}])
    assert horas_extras._previsto_da_jornada(None, None, None, None) == "[]"


def test_exportar_batidas_respeita_o_escopo(consultas):
    feitas, respostas = consultas
    linha = {k: None for k in horas_extras.COLUNAS_EXPORTAR} | {"chapa": "1", "data": "2026-12-01", "p": [480, 720]}
    respostas["as origem from dd"] = [linha]
    admin, corpo = cliente(ADMIN), {"acao": "exportar", "de": "2026-12-01", "ate": "2026-12-02"}
    assert admin.post("/api/he-analise", json=corpo).status_code == 400  # sem as chapas seria a base toda
    dados = admin.post("/api/he-analise", json={**corpo, "chapas": ["1"]}).get_json()
    assert dict(zip(dados["colunas"], dados["linhas"][0])) == linha
    assert cliente(SUP_BACABAL).post("/api/he-analise", json={**corpo, "chapas": ["999999"]}).status_code == 200
    assert feitas[-1][1][3] == []  # quem está fora do escopo não entra na consulta


def test_exportar_deixa_de_fora_os_desligados(consultas):
    feitas, respostas = consultas
    respostas["select distinct b.chapa from he_batidas b"] = [{"chapa": "2"}]
    cliente(ADMIN).post("/api/he-analise", json={"acao": "exportar", "chapas": ["1", "2"]})
    assert feitas[-1][1][3] == ["1"]


def test_almoco_extra_conta_contra_o_previsto_da_escala():
    # de 16/12/2026 em diante o almoço ficou zerado: nenhuma consulta pode voltar a fixá-lo em 0
    for nome in ("SQL_RESUMO", "SQL_DIAS", "SQL_EXPORTAR", "SQL_QUANDO", "SQL_BANCO_DIN"):
        sql = getattr(horas_extras.SQL, nome)
        assert horas_extras.SQL.XALM + " as x_alm" in sql, nome
        assert not any(x in sql for x in ("{xalm}", "{htrab}", "{sem_registro}", "{pontos}", "{contas}")), nome
        # o dia da Escala sem registro no ponto entra na conta, lido do mesmo parâmetro da Escala
        assert len(set(re.findall(r"jsonb_to_recordset\(coalesce\((\$\d)::jsonb, '\[\]'::jsonb\)\) as e\(", sql))) == 1 and "union all" in sql, nome


def test_gerada_e_compensada_seguem_o_banco_do_rm():
    sql = horas_extras.SQL.SQL_RESUMO
    rm = sql[sql.index("), rm as ("):sql.index("), wk as (")]
    # lê o dia gravado, e não o refeito: a madrugada fica no próprio dia
    assert "from he_batidas h" in rm and "rse" not in rm
    assert "as ger" not in sql[:sql.index("), rm as (")] and "rm.ger" in sql and "rm.comp" in sql


def test_planilha_com_zero_hora_e_batidas_completas_usa_as_batidas():
    for nome in ("SQL_RESUMO", "SQL_DIAS", "SQL_EXPORTAR", "SQL_QUANDO", "SQL_BANCO_DIN"):
        assert horas_extras.SQL.HTRAB in getattr(horas_extras.SQL, nome), nome
    assert "coalesce(h.htrab, 0) = 0 and jsonb_array_length(h.batidas) in (2, 4)" in horas_extras.SQL.HTRAB


def test_a_conta_do_dia_e_uma_so_e_le_o_abono():
    # o mesmo texto nas quatro consultas: o resumo, o detalhe, o "quando" e o banco não podem divergir
    for nome in ("SQL_RESUMO", "SQL_DIAS", "SQL_EXPORTAR", "SQL_QUANDO", "SQL_BANCO_DIN"):
        sql = getattr(horas_extras.SQL, nome)
        assert sql.count(horas_extras.SQL.CONTAS) == 1, nome
        assert "x.abono" in sql and "- c5.ab > $3::int" in sql, nome
    assert "abono = excluded.abono" in horas_extras.SQL.SQL_BATIDAS
    assert "ab" in horas_extras.COLUNAS_EXPORTAR
