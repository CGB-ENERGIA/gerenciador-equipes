"""Mudanças da Escala: o congelamento, o registro do que muda depois e o acesso.
As contas e equipes são as de test_regras_acesso_jornada, num SQLite de verdade."""

import json
from datetime import date, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook
from sqlalchemy import text

import app as modulo_app
from database.models import Usuario
from ferias import folgas
from jornada import jornada_he, mudancas_escala, registro_escala, troca_de_chapa
from ponto import marcacao_folga
from tests.test_folgas import base, cadastrar  # noqa: F401
from tests.test_marcacao_folga import marcar, tela  # noqa: F401
from tests.test_regras_acesso_jornada import ADMIN, SEM_VINCULO, SUP_BACABAL, SUP_PEDREIRAS, sessao  # noqa: F401
from tests.test_rotas_jornada import banco, cliente, postar  # noqa: F401

VISUALIZADOR = 50
EMP = {"nome": "X", "ciclo": "5x2-SD", "off": 0, "h1": "08:00", "h2": "12:00", "h3": "14:00", "h4": "18:00"}
DIA = "2027-01-08"  # sexta-feira: trabalho no 5x2
NORMAL = "T||480,720,840,1080"
QUEM = {"id": ADMIN, "nome": "ANA"}


@pytest.fixture
def escala(base, monkeypatch):  # noqa: F811
    for sql in (
        "create table escala_congelamentos (id integer primary key, mes text, versao int, em text default current_timestamp,"
        " por_id int, por_nome text, justificativa text, unique (mes, versao))",
        "create table escala_congelada (congelamento_id int, chapa text, pessoa json, previsto json, atual json, entrou_em text,"
        " primary key (congelamento_id, chapa))",
        "create table escala_mudancas (id integer primary key, congelamento_id int, chapa text, data text, de text, para text,"
        " origem text, em text default current_timestamp, ator_id int, ator_nome text, motivo text, motivo_por text, motivo_em text)",
    ):
        base.execute(text(sql))
    for chapa in ("0010", "20", "60"):
        gravar(base, "emps", chapa, {**EMP, "mat": chapa})
    base.commit()
    monkeypatch.setattr(mudancas_escala, "SessionLocal", jornada_he.SessionLocal)
    monkeypatch.setattr(registro_escala, "RECENTE", timedelta(days=36500))  # o teste vale em qualquer ano
    return base


def gravar(s, col, id, dados):
    s.execute(text("insert or replace into jornada_docs (col, id, data) values (:c, :i, :d)"), {"c": col, "i": id, "d": json.dumps(dados)})


def congelar(quem=ADMIN, versao=0, mes="2027-01", **mais):
    return cliente(quem).post("/api/mudancas-escala/congelar", json={"mes": mes, "versao": versao, **mais})


def mudar(s, chapa="0010", dia=DIA, ajuste=None, origem="grade", **mais):
    gravar(s, "aj", chapa, {"m": {dia: ajuste or {"c": "F"}}})
    n = registro_escala.registrar(s, QUEM, origem, [chapa], **mais)
    s.commit()
    return n


def ler(quem=ADMIN, de="2027-01-01", ate="2027-01-31", **mais):
    r = cliente(quem).get("/api/mudancas-escala", query_string={"de": de, "ate": ate, **mais})
    assert r.status_code == 200, r.get_json()
    j = r.get_json()
    t = j["textos"]
    for p in j["pessoas"]:
        p["previsto"] = [None if i is None else t[i] for i in p["previsto"]]
        p["atual"] = {int(k): t[i] for k, i in p["atual"].items()}
        for h in p["historico"]:
            h["de"], h["para"] = t[h["de"]], t[h["para"]]
    return {**j, "por": {p["chapa"].lstrip("0"): p for p in j["pessoas"]}}


def motivo(quem, texto, *itens):
    return cliente(quem).post("/api/mudancas-escala/motivo", json={"motivo": texto, "itens": [{"chapa": c, "data": d} for c, d in itens]})


def test_antes_do_congelamento_nada_e_mudanca(escala):
    assert mudar(escala) == 0
    j = ler()
    assert j["pessoas"] == [] and j["meses"] == [{"mes": "2027-01", "versao": None, "versoes": []}]


def test_congela_o_que_esta_na_escala_e_a_mudanca_seguinte_aparece(escala):
    r = congelar()
    assert r.status_code == 200 and (r.get_json()["versao"], r.get_json()["pessoas"]) == (1, 3)
    assert mudar(escala) == 1
    p = ler()["por"]["10"]
    assert p["previsto"][7] == NORMAL and p["atual"] == {7: "F"}
    [h] = p["historico"]
    assert (h["dia"], h["de"], h["para"], h["por"], h["onde"], h["motivo"]) == (DIA, NORMAL, "F", "ANA", "Escala (grade)", "")


def test_mudar_so_o_horario_ou_o_turno_tambem_conta(escala):
    congelar()
    assert mudar(escala, ajuste={"c": "T", "hq": "x", "h": ["07:00", "11:00", "13:00", "17:00"]}) == 1
    assert ler()["por"]["10"]["atual"][7].startswith("T|") and ler()["por"]["10"]["atual"][7] != NORMAL


def test_dia_que_volta_ao_previsto_deixa_de_ser_mudanca_mas_guarda_o_historico(escala):
    congelar()
    mudar(escala)
    gravar(escala, "aj", "0010", {"m": {}})
    registro_escala.registrar(escala, QUEM, "grade", ["0010"])
    escala.commit()
    p = ler()["por"]["10"]
    assert p["atual"] == {} and [(h["de"], h["para"]) for h in p["historico"]] == [(NORMAL, "F"), ("F", NORMAL)]


def test_dia_em_branco_preenchido_depois_e_mudanca(escala):
    gravar(escala, "aj", "0010", {"m": {DIA: {"c": "BR"}}})
    escala.commit()
    previa = cliente(ADMIN).get("/api/mudancas-escala/previa?mes=2027-01").get_json()
    assert previa["pessoas"] == 3 and [(x["pessoas"], x["dias"]) for x in previa["falta"] if x["dias"]] == [(1, 1)]
    assert sum(x["sem_escala"] for x in previa["falta"]) >= 3  # quem ainda não tem escala montada
    congelar()
    mudar(escala, ajuste={"c": "F"})
    p = ler()["por"]["10"]
    assert p["previsto"][7] == "BR" and p["atual"] == {7: "F"}


def test_o_que_mudou_por_fora_aparece_ao_abrir_a_tela_uma_vez_so(escala):
    congelar()
    gravar(escala, "aj", "0010", {"m": {DIA: {"c": "F"}}})  # gravado sem passar pelo registro
    escala.commit()
    for _ in range(2):
        [h] = ler()["por"]["10"]["historico"]
        assert (h["onde"], h["por"], h["motivo"]) == ("Origem não identificada", "", "")


def test_ferias_e_feriado_lancados_no_cadastro_entram_com_motivo(escala):
    congelar()
    r = cadastrar(ADMIN, "ausencia", chapa="10", tipo="FER", inicio="2027-01-11", fim="2027-01-12")
    assert r.status_code == 200, r.get_json()
    r = cadastrar(ADMIN, "feriado", data="2027-01-20", base="Todas", desc="TESTE")
    assert r.status_code == 200, r.get_json()
    j = ler()
    p = j["por"]["10"]
    assert p["atual"] == {10: "FER", 11: "FER", 19: "FE"}
    assert [h["motivo"] for h in p["historico"]] == ["Férias", "Férias", "Feriado incluído, alterado ou excluído"]
    assert {h["por"] for h in p["historico"]} != {""}
    assert j["por"]["20"]["atual"] == {19: "FE"} and "2027-01-20" in [f["data"] for f in j["feriados"]]


def test_quem_entra_depois_tem_a_primeira_escala_como_previsto(escala):
    congelar()
    gravar(escala, "emps", "30", {**EMP, "mat": "30"})
    assert registro_escala.registrar(escala, QUEM, "pessoa", ["30"]) == 0
    escala.commit()
    p = ler()["por"]["30"]
    assert p["entrou"] and p["previsto"][7] == NORMAL and p["historico"] == []
    assert mudar(escala, "30") == 1


def test_desligamento_nao_conta_como_mudanca():
    assert not registro_escala.conta_como_mudanca(NORMAL, "DES")
    assert registro_escala.conta_como_mudanca(NORMAL, "F") and not registro_escala.conta_como_mudanca("F", "F")
    assert registro_escala.motivo_automatico("grade", NORMAL, "DES") == "Desligamento"
    assert registro_escala.motivo_automatico("grade", NORMAL, "F") is None


def test_falha_no_registro_nao_derruba_a_gravacao(base):  # noqa: F811
    """Sem as tabelas (migration ainda não rodada) a escala continua gravando."""
    gravar(base, "aj", "0010", {"m": {DIA: {"c": "F"}}})
    assert registro_escala.registrar(base, QUEM, "grade", ["0010"]) == 0
    base.commit()
    assert base.execute(text("select count(*) from jornada_docs")).scalar() == 1


def test_sem_as_tabelas_a_tela_diz_o_que_falta(base, monkeypatch):  # noqa: F811
    monkeypatch.setattr(mudancas_escala, "SessionLocal", jornada_he.SessionLocal)
    r = cliente(ADMIN).get("/api/mudancas-escala?de=2027-01-01&ate=2027-01-31")
    assert r.status_code == 503 and "migration 038" in r.get_json()["erro"]


def test_congelar_de_novo_pede_justificativa_e_guarda_a_versao_anterior(escala):
    primeiro = congelar().get_json()["id"]
    mudar(escala)
    assert congelar(versao=0, justificativa="x").status_code == 409  # a tela não viu a versão 1
    assert congelar(versao=1).status_code == 422
    assert congelar(versao=1, justificativa="   ").status_code == 422
    assert congelar(versao=1, justificativa="x").get_json()["versao"] == 2  # sem mínimo de caracteres
    j = ler()
    assert j["por"]["10"]["previsto"][7] == "F" and j["por"]["10"]["atual"] == {}
    assert [(v["versao"], v["justificativa"]) for v in j["meses"][0]["versoes"]] == [(2, "x"), (1, "")]
    antiga = ler(versao=primeiro)["por"]["10"]
    assert antiga["previsto"][7] == NORMAL and antiga["atual"] == {7: "F"}


def test_congela_o_mes_escolhido_sem_mexer_nos_outros(escala):
    """No dia 25 congela-se o mês seguinte; o mês corrente, já congelado, continua como estava."""
    assert congelar(mes="2027-01").status_code == 200
    mudar(escala)
    assert congelar(mes="2027-02").status_code == 200
    assert set(cliente(SUP_BACABAL).get("/api/mudancas-escala/meses").get_json()["congelados"]) == {"2027-01", "2027-02"}
    assert ler()["por"]["10"]["atual"] == {7: "F"}
    assert mudar(escala, dia="2027-02-05") == 2  # o dia de fevereiro mudou e o de janeiro voltou ao previsto
    assert ler(de="2027-02-01", ate="2027-02-28")["por"]["10"]["atual"] == {4: "F"}


@pytest.mark.parametrize("mes", ["2026-11", "2028-02", "2027-13", "", None])
def test_so_congela_os_meses_da_escala(escala, mes):
    assert congelar(mes=mes).status_code == 400


def test_periodo_que_cruza_dois_meses(escala):
    congelar()
    j = ler(de="2027-01-16", ate="2027-02-15")
    p = j["por"]["10"]
    assert [m["versao"] is None for m in j["meses"]] == [False, True]
    assert len(p["previsto"]) == 31 and p["previsto"][15] and p["previsto"][16] is None
    assert cliente(ADMIN).get("/api/mudancas-escala?de=2027-01-01&ate=2027-12-31").status_code == 400


def test_cada_um_ve_e_justifica_so_o_seu_escopo(escala):
    congelar()
    mudar(escala)
    mudar(escala, "20")
    assert set(ler(SUP_BACABAL)["por"]) == {"10", "60"} and set(ler(SUP_PEDREIRAS)["por"]) == {"20"}
    assert cliente(SEM_VINCULO).get("/api/mudancas-escala?de=2027-01-01&ate=2027-01-31").status_code == 403
    assert ler(SUP_BACABAL)["pode"] == {"congelar": False, "motivo": True}
    assert congelar(SUP_BACABAL, versao=1, justificativa="x").status_code == 403
    assert cliente(SUP_BACABAL).get("/api/mudancas-escala/previa?mes=2027-01").status_code == 403
    assert motivo(SUP_BACABAL, "pedido", ("20", DIA)).status_code == 403
    assert motivo(SUP_BACABAL, "pedido", ("10", DIA)).status_code == 200
    [h] = ler()["por"]["10"]["historico"]
    assert h["motivo"] == "pedido" and h["motivo_por"]
    assert ler()["por"]["20"]["historico"][0]["motivo"] == ""


def test_visualizador_so_consulta(escala):
    escala.add(Usuario(id=VISUALIZADOR, NOME="V", USUARIO="v", SENHA_HASH="x", NIVEL="VISUALIZADOR", ATIVO=True))
    escala.commit()
    congelar()
    mudar(escala)
    assert ler(VISUALIZADOR)["pode"] == {"congelar": False, "motivo": False}
    assert motivo(VISUALIZADOR, "x", ("10", DIA)).status_code == 403
    assert congelar(VISUALIZADOR, versao=1, justificativa="x").status_code == 403
    assert cliente(VISUALIZADOR).post("/api/mudancas-escala/excel", json={"linhas": [["1"]]}).status_code == 200


def test_motivo_sem_limite_de_tamanho_so_nao_pode_ser_vazio(escala):
    congelar()
    mudar(escala)
    assert motivo(ADMIN, "  ", ("10", DIA)).status_code == 422
    assert motivo(ADMIN, "x", ("10", "2027-01-09")).status_code == 404  # dia sem mudança
    for t in ("x", "y" * 20000):
        assert motivo(ADMIN, t, ("10", DIA)).status_code == 200
        assert ler()["por"]["10"]["historico"][0]["motivo"] == t


def test_excel_leva_o_motivo_inteiro_e_nao_executa_formula(escala):
    r = cliente(ADMIN).post("/api/mudancas-escala/excel", json={"linhas": [["10", "=1+1"] + [""] * 12 + ["m" * 5000, "ANA"]]})
    folha = load_workbook(BytesIO(r.data)).active
    valores = [c.value for linha in folha.iter_rows() for c in linha if c.value is not None]
    assert "m" * 5000 in valores and "=1+1" not in valores and "MOTIVO" in valores


def test_troca_de_chapa_leva_o_previsto_e_as_mudancas(escala):
    congelar()
    mudar(escala)
    gravar(escala, "emps", "900", {**EMP, "mat": "900"})
    registro_escala.trocar_chapa(escala, "0010", "0900")
    escala.commit()
    linhas = escala.execute(text("select chapa, pessoa from escala_congelada order by chapa")).all()
    assert [x.chapa for x in linhas] == ["20", "60", "900"] and json.loads(linhas[2].pessoa)["chapa"] == "0900"
    assert escala.execute(text("select chapa from escala_mudancas")).scalar() == "900"


# ---- os caminhos que gravam a escala avisam o registro ----

@pytest.fixture
def avisos(monkeypatch):
    feitos = []

    def registrar(_s, usuario, origem, chapas=None, motivos=None, meses=None):
        feitos.append((origem, None if chapas is None else sorted(chapas), motivos))
        return 0
    monkeypatch.setattr(registro_escala, "registrar", registrar)
    return feitos


@pytest.mark.parametrize("col, id, dados, op, espera", [
    ("aj", "10", {"m": {DIA: {"c": "F"}}}, "update", ("grade", ["10"], None)),
    ("aj", "10", None, "delete", ("grade", ["10"], None)),
    ("emps", "10", {"mat": "10"}, "set", ("pessoa", ["10"], None)),
    ("cic", "c1", {"id": "c1"}, "set", ("ciclo", None, None)),
])
def test_gravacao_da_escala_avisa_o_registro(banco, avisos, col, id, dados, op, espera):  # noqa: F811
    assert postar(ADMIN, col, id, dados, op=op).status_code == 200
    assert avisos == [espera]


@pytest.mark.parametrize("auto, origem", [(False, "pessoa"), (True, "cadastro")])
def test_gravacao_em_lote_avisa_o_registro(banco, avisos, auto, origem):  # noqa: F811
    r = cliente(ADMIN).post("/api/jornada", json={"op": "setmany", "col": "emps", "auto": auto, "docs": [
        {"id": "10", "data": {"mat": "10"}}, {"id": "20", "data": {"mat": "20"}}]})
    assert r.status_code == 200, r.get_json()
    assert avisos == [(origem, ["10", "20"], None)]


def test_marcacao_de_folga_avisa_com_o_motivo_da_troca(tela, avisos):  # noqa: F811
    assert marcar(ADMIN, ("10", "2026-12-28")).status_code == 200
    assert avisos == [("folga", ["10"], {"10": "Troca de folga: trabalhou em 25/12, folga em 28/12"})]


def test_todo_modulo_que_grava_a_escala_passa_pelo_registro():
    """Um caminho novo que grave em jornada_docs precisa chamar registro_escala. A carga das Horas Extras
    (he/sql_horas.py) e a configuração das equipes (catalogo.py) ficam de fora: só gravam tp, que não muda
    o dia de ninguém; a cópia que a Escala regrava depois passa por jornada_he."""
    from pathlib import Path
    raiz = Path(modulo_app.__file__).parent
    for modulo in raiz.glob("*/*.py"):
        if modulo.parts[-2] in ("tests", "scripts", "database", "he") or modulo.name == "catalogo.py":
            continue
        fonte = modulo.read_text(encoding="utf-8")
        if any(x in fonte for x in ("insert into jornada_docs", "update jornada_docs", "delete from jornada_docs")):
            assert "registro_escala" in fonte, modulo.name
    assert all(m.registro_escala for m in (folgas, jornada_he, marcacao_folga, troca_de_chapa))
    assert registro_escala.motivos_da_troca([("0010", date(2027, 1, 9), date(2027, 1, 12))]) == {
        "10": "Troca de folga: trabalhou em 09/01, folga em 12/01"}
