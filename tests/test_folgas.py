"""Folgas e Férias (e os cadastros): contas, acesso e gravações. As contas e
equipes são as de test_regras_acesso_jornada, num SQLite de verdade."""

from datetime import date, timedelta
from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

import app as modulo_app
import auth
from jornada import cadastros
from ferias import folgas
from jornada import jornada_he
from database.models import Colaborador, Usuario, VinculoUsuario
from tests.test_regras_acesso_jornada import (  # noqa: F401
    ADMIN,
    SEM_VINCULO,
    SUP_BACABAL,
    SUP_PEDREIRAS,
    pessoa,
    sessao,
    vaga,
)
from tests.test_rotas_jornada import cliente


@pytest.fixture
def base(sessao, monkeypatch):  # noqa: F811
    sessao.execute(text(
        "create table folgas_docs (col text, id text, data json, atualizado_por text,"
        " atualizado_em text default current_timestamp, primary key (col, id))"
    ))
    sessao.execute(text(
        "create table jornada_auditoria (id integer primary key, ator_id int, ator_nome text, ator_usuario text,"
        " acao text, alvo_tipo text, alvo_id text, alvo_nome text, antes json, depois json, ip text, agente text)"
    ))
    sessao.execute(text(
        "create table jornada_docs (col text, id text, data json, atualizado_por text,"
        " atualizado_em text default current_timestamp, primary key (col, id))"
    ))
    sessao.commit()
    fabrica = sessionmaker(bind=sessao.get_bind(), autoflush=False)
    for modulo in (auth, cadastros, folgas, jornada_he):
        monkeypatch.setattr(modulo, "SessionLocal", fabrica)
    monkeypatch.setitem(modulo_app.app.config, "SECRET_KEY", "teste")
    return sessao


HOJE = date(2027, 3, 1)


@pytest.fixture(autouse=True)
def hoje(monkeypatch):
    monkeypatch.setattr(folgas, "_hoje", lambda: HOJE)


def ler(usuario):
    return cliente(usuario).get("/api/folgas")


def pedir(usuario, acao, **dados):
    return cliente(usuario).post("/api/folgas", json={"acao": acao, **dados})


def cadastrar(usuario, acao, **dados):
    return cliente(usuario).post("/api/cadastros", json={"acao": acao, **dados})


def chapas(resposta):
    return {p["chapa"] for p in resposta.get_json()["pessoas"]}


def da(resposta, chapa):
    return next(p for p in resposta.get_json()["pessoas"] if p["chapa"] == chapa)


def dias(inicio, n):
    return (inicio + timedelta(days=n)).isoformat()


@pytest.mark.parametrize("passados, situacao, restam", [
    (0, "em_dia", 60),
    (15, "planejar", 45),
    (30, "atencao", 30),
    (45, "critico", 15),
    (60, "critico", 0),
    (61, "vencido", -1),   # não há ciclo automático: vence e fica vencido
])
def test_baixada_vence_60_dias_depois_do_retorno(passados, situacao, restam):
    r = folgas.situacao_da_baixada(HOJE, {"retorno": dias(HOJE, -passados), "trabalho": 60, "folga": 7})
    assert (r["situacao"], r["dias"], r["prog_sit"]) == (situacao, restam, "sem")


@pytest.mark.parametrize("programada, sit", [(-1, "vencida"), (10, "no_prazo"), (30, "apos")])
def test_situacao_da_programacao_da_baixada(programada, sit):
    r = folgas.situacao_da_baixada(
        HOJE, {"retorno": dias(HOJE, -40), "trabalho": 60, "folga": 7, "programada": dias(HOJE, programada)})
    assert r["prog_sit"] == sit


def test_em_folga_e_sem_dados():
    fora = folgas.situacao_da_baixada(HOJE, {"retorno": dias(HOJE, 3), "trabalho": 60, "folga": 7})
    assert (fora["situacao"], fora["saida"], fora["volta"]) == ("em_folga", dias(HOJE, -4), dias(HOJE, 3))
    assert folgas.situacao_da_baixada(HOJE, {"retorno": None, "trabalho": 60, "folga": 7})["situacao"] == "sem_dados"


def test_programar_e_lancar_a_saida_reinicia_o_ciclo(base):
    assert pedir(ADMIN, "programar", chapas=["0010"], saida=dias(HOJE, 5)).status_code == 400  # não marcado
    assert pedir(ADMIN, "baixada", chapas=["0010"], retorno=dias(HOJE, -50)).status_code == 200
    assert pedir(ADMIN, "programar", chapas=["0010"], saida=dias(HOJE, 5)).status_code == 200
    assert da(ler(ADMIN), "0010")["baixada"]["prog_sit"] == "no_prazo"
    assert pedir(ADMIN, "saiu", chapas=["0010"], saida=dias(HOJE, 5)).status_code == 400  # futura
    assert pedir(ADMIN, "saiu", chapas=["0010"], saida=dias(HOJE, -1)).status_code == 200
    depois = da(ler(ADMIN), "0010")["baixada"]
    assert (depois["situacao"], depois["volta"], depois["saida"]) == ("em_folga", dias(HOJE, 6), dias(HOJE, -1))


@pytest.mark.parametrize("funcao, setor, equipe, grupo", [
    ("MOTORISTA OP DE GUINCHO", "GOMAN", "CONSTRUÇÃO", "Motoristas"),
    ("ENCARREGADO DE PODA", "GOMAN", "PODA", "Encarregado de poda"),
    ("ENCARREGADO OPERACIONAL", "GOMAN", "PODA", "Encarregado de poda"),
    ("ENCARREGADO OPERACIONAL", "GOMAN", "CONSTRUÇÃO", "Encarregado de construção"),
    ("AUXILIAR DE ELETRICISTA", "GOMAN", "CONSTRUÇÃO", "Eletricista GOMAN"),
    ("ELETRICISTA", "GSTC", "EMERG 16H", "Eletricista GSTC"),
    ("ELETRICISTA", "GERE", "PERDAS", "Eletricista GERE"),
    ("ELETRICISTA LINHA VIVA DE DISTRIBUIÇÃO", "GOMAN", "LINHA VIVA", "Eletricista linha viva"),
    ("ENCARREGADO LINHA VIVA DE DISTRIBUIÇÃO", "GOMAN", "LINHA VIVA", "Encarregado linha viva"),
    ("PODADOR", "GOMAN", "PODA", "Podador"),
    ("AUXILIAR ADMINISTRATIVO", "GERE", None, "Administrativo"),
    ("SUPERVISOR DE FROTA II", "FROTA", None, "Liderança"),
    ("ENCARREGADO DE ALMOXARIFADO I", "ALMOXARIFADO", None, "Liderança"),
    ("ALMOXARIFE", "ALMOXARIFADO", None, "Apoio técnico"),
    ("ELETRICISTA", None, None, "Sem vínculo"),
])
def test_grupo_de_funcao(funcao, setor, equipe, grupo):
    assert folgas.grupo_de_funcao(funcao, setor, equipe) == grupo
    assert grupo in folgas.GRUPOS_DE_FUNCAO


@pytest.mark.parametrize("fim, situacao", [
    (date(2025, 12, 31), "vencida"),
    (date(2026, 4, 1), "critico"),
    (date(2026, 7, 1), "proximo"),
    (date(2027, 1, 1), "em_dia"),
])
def test_prazo_das_ferias_e_de_um_ano(fim, situacao):
    r = folgas.situacao_das_ferias(HOJE, date(2020, 1, 1), fim, [])
    assert r["situacao"] == situacao and r["limite"] == folgas.mais_anos(fim, 1).isoformat()


def test_ferias_gozadas_programadas_e_em_curso():
    antiga = date(2025, 12, 31)
    contar = lambda lancamentos: folgas.situacao_das_ferias(HOJE, date(2020, 1, 1), antiga, lancamentos)
    # 30 dias já gozados quitam o período e o prazo anda um ano
    r = contar([(date(2026, 2, 1), date(2026, 3, 2))])
    assert (r["aquisitivo"], r["situacao"]) == ("2026-12-31", "em_dia")
    # 20 dias ainda não quitam
    assert contar([(date(2026, 2, 1), date(2026, 2, 20))])["situacao"] == "vencida"
    atual = contar([(date(2027, 2, 20), date(2027, 3, 10))])
    assert (atual["situacao"], atual["volta"]) == ("em_ferias", "2027-03-11")
    marcada = folgas.situacao_das_ferias(HOJE, None, date(2026, 5, 1), [(date(2027, 4, 1), date(2027, 4, 30))])
    assert (marcada["situacao"], marcada["inicio"]) == ("programada", "2027-04-01")


def test_sem_informar_so_quem_esta_no_primeiro_ano_tem_prazo():
    novo = folgas.situacao_das_ferias(HOJE, date(2026, 9, 1), None, [])
    assert (novo["situacao"], novo["limite"]) == ("em_dia", "2028-08-31")
    assert folgas.situacao_das_ferias(HOJE, date(2020, 1, 1), None, [])["situacao"] == "sem_informacao"


def test_cada_um_ve_e_marca_so_as_suas_equipes(base):
    assert modulo_app.app.test_client().get("/api/folgas").status_code == 401
    assert ler(SEM_VINCULO).status_code == 403
    bacabal, pedreiras = chapas(ler(SUP_BACABAL)), chapas(ler(SUP_PEDREIRAS))
    assert "0010" in bacabal and "20" not in bacabal
    assert "20" in pedreiras and "0010" not in pedreiras
    assert {"0010", "20", "30", "70"} <= chapas(ler(ADMIN))

    retorno = dias(HOJE, -10)
    assert pedir(SUP_BACABAL, "baixada", chapas=["0010", "20"], retorno=retorno).status_code == 403
    assert pedir(SUP_BACABAL, "limite", chapa="20", limite="2027-05-01").status_code == 403
    assert pedir(SUP_BACABAL, "baixada", chapas=["0010"], retorno=retorno).status_code == 200
    marcada = da(ler(SUP_BACABAL), "0010")["baixada"]
    assert (marcada["trabalho"], marcada["folga"], marcada["vencimento"]) == (60, 7, dias(HOJE, 50))
    assert base.execute(text("select acao from jornada_auditoria")).scalar() == "folgas.baixada"
    assert pedir(SUP_BACABAL, "sem_baixada", chapas=["0010"]).status_code == 200
    assert da(ler(SUP_BACABAL), "0010")["baixada"] is None


@pytest.mark.parametrize("dados", [
    {"chapas": [], "retorno": "2027-02-01"},
    {"chapas": ["0010"], "retorno": "2027-02-30"},
    {"chapas": ["0010"], "retorno": "2027-02-01", "trabalho": 0},
    {"chapas": ["0010"], "retorno": "2027-06-01"},
])
def test_recusa_marcacao_invalida(base, dados):
    assert pedir(ADMIN, "baixada", **dados).status_code == 400


def test_ferias_marcadas_ja_aparecem_na_jornada(base):
    assert cadastrar(SUP_BACABAL, "ausencia", chapa="0010", tipo="FER",
                     inicio="2027-04-05", fim="2027-04-24").status_code == 200
    ferias = da(ler(SUP_BACABAL), "0010")["ferias"]
    assert (ferias["situacao"], ferias["inicio"], ferias["volta"]) == ("programada", "2027-04-05", "2027-04-25")
    da_jornada = cliente(SUP_BACABAL).get("/api/jornada?col=aus").get_json()
    assert [d["data"]["chapa"] for d in da_jornada["docs"]] == ["0010"]
    assert cliente(SUP_PEDREIRAS).get("/api/jornada?col=aus").get_json()["docs"] == []


def test_data_limite_do_cadastro_manda_no_prazo(base):
    assert pedir(SUP_BACABAL, "limite", chapa="0010", limite="2027-04-15").status_code == 200
    ferias = da(ler(SUP_BACABAL), "0010")["ferias"]
    assert (ferias["limite"], ferias["situacao"]) == ("2027-04-15", "critico")
    assert base.query(Colaborador).filter_by(CHAPA="0010").one().DATA_LIMITE_FERIAS == date(2027, 4, 15)
    pedir(SUP_BACABAL, "limite", chapa="0010", limite="")
    assert da(ler(SUP_BACABAL), "0010")["ferias"]["limite"] != "2027-04-15"


def planilha(*linhas):
    livro = Workbook()
    livro.active.append(list(folgas.COLUNAS_DA_PLANILHA))
    for linha in linhas:
        livro.active.append(linha)
    saida = BytesIO()
    livro.save(saida)
    saida.seek(0)
    return saida


def importar(usuario, arquivo):
    return cliente(usuario).post("/api/folgas/importar", data={"arquivo": (arquivo, "f.xlsx")},
                                 content_type="multipart/form-data")


def test_importa_a_planilha_do_dp(base):
    arquivo = planilha(
        [10, "com zero à esquerda", "01/05/2026", None, None],
        ["20", "", date(2026, 7, 1), "05/04/2027", "25/04/2027"],
        ["999", "", "01/05/2026", None, None],
        ["30", "", "31/02/2026", None, None],
        ["70", "", None, "05/04/2027", None],
    )
    r = importar(ADMIN, arquivo).get_json()
    assert (r["limites"], r["ferias"], r["total_recusadas"]) == (2, 1, 3)
    assert da(ler(ADMIN), "0010")["ferias"]["limite"] == "2026-05-01"
    assert da(ler(ADMIN), "20")["ferias"]["volta"] == "2027-04-25"
    assert importar(SUP_BACABAL, planilha()).status_code == 403
    assert importar(ADMIN, BytesIO(b"nada")).status_code == 400


def test_modelo_e_excel_sem_virar_formula(base):
    r = cliente(SUP_BACABAL).get("/api/folgas/modelo")
    aba = load_workbook(BytesIO(r.data)).active
    assert [c.value for c in aba[1]] == list(folgas.COLUNAS_DA_PLANILHA)
    assert "20" not in {linha[0].value for linha in aba.iter_rows(min_row=2)}

    r = cliente(SUP_BACABAL).post("/api/folgas/excel", json={
        "painel": "ferias", "colunas": ["Chapa", "Nome"], "linhas": [["0010", "=1+1"]]})
    assert load_workbook(BytesIO(r.data)).active["B2"].value == "'=1+1"


def test_modelo_traz_a_data_limite_ja_cadastrada(base):
    base.query(Colaborador).filter_by(CHAPA="0010").one().DATA_LIMITE_FERIAS = date(2027, 8, 20)
    base.commit()
    aba = load_workbook(BytesIO(cliente(ADMIN).get("/api/folgas/modelo").data)).active
    limites = {str(l[0].value): l[2].value for l in aba.iter_rows(min_row=2)}
    assert limites["0010"].date() == date(2027, 8, 20)
    assert all(v is None for k, v in limites.items() if k != "0010")
    assert aba["C1"].value == folgas.COLUNAS_DA_PLANILHA[2]


def test_modelo_traz_as_ferias_ja_informadas_e_volta_a_importar_igual(base):
    arquivo = planilha(
        ["10", "", "01/05/2026", "05/04/2027", "25/04/2027"],
        ["10", "", None, "10/09/2027", "30/09/2027"],
    )
    assert importar(ADMIN, arquivo).get_json()["ferias"] == 2
    aba = load_workbook(BytesIO(cliente(ADMIN).get("/api/folgas/modelo").data)).active
    linhas = [[c.value for c in l] for l in aba.iter_rows(min_row=2) if str(l[0].value) == "0010"]
    assert [(l[3].date(), l[4].date()) for l in linhas] == [
        (date(2027, 4, 5), date(2027, 4, 25)), (date(2027, 9, 10), date(2027, 9, 30))]
    # o modelo baixado e reenviado não muda nada
    saida = BytesIO()
    aba.parent.save(saida)
    saida.seek(0)
    r = importar(ADMIN, saida).get_json()
    assert (r["ferias"], r["total_recusadas"]) == (2, 0)
    assert len(ler(ADMIN).get_json()["pessoas"]) > 0


def test_visualizador_ve_e_exporta_sem_gravar(base):
    base.add_all([
        Usuario(id=90, USUARIO="vis", NOME="VIS", SENHA_HASH="x", NIVEL="VISUALIZADOR", ATIVO=True),
        VinculoUsuario(usuario_id=90, TIPO="BASE", VALOR="TODOS"),
    ])
    base.query(Colaborador).filter_by(CHAPA="0010").one().DATA_DESLIGAMENTO = date(2027, 6, 10)
    base.commit()
    r = ler(90).get_json()
    assert "0010" in chapas(ler(90)) and r["pode"] == {"editar": False, "importar": False, "automatica": False}
    assert all("saida" not in p for p in r["pessoas"])
    assert pedir(90, "baixada", chapas=["0010"], retorno="2027-02-01").status_code == 403
    assert importar(90, planilha()).status_code == 403
    assert cliente(90).post("/api/folgas/excel", json={}).status_code != 403


def test_feriado_padrao_pode_ser_excluido_e_voltar(base):
    def datas():
        return {f["data"] for f in cliente(ADMIN).get("/api/cadastros").get_json()["feriados"]}

    assert "2027-04-21" in datas()
    assert cadastrar(ADMIN, "excluir_feriado", data="2027-04-21", base="Todas").status_code == 200
    assert "2027-04-21" not in datas()
    assert cadastrar(ADMIN, "excluir_feriado", data="2027-04-21", base="Todas").status_code == 404
    assert cadastrar(ADMIN, "feriado", data="2027-04-21", desc="Tiradentes").status_code == 200
    assert "2027-04-21" in datas()


def test_programacao_vence_30_dias_antes_da_data_limite():
    ficha = folgas.situacao_das_ferias(date(2026, 12, 14), None, date(2026, 3, 1), [])
    assert ficha["limite"] == "2027-03-01" and ficha["programar"] == "2027-01-30"
    assert folgas.situacao_das_ferias(date(2026, 12, 14), None, None, [])["programar"] is None



def test_inicio_da_equipe_grava_e_apaga(base):
    def inicio(grupo):
        equipes = cliente(ADMIN).get("/api/cadastros").get_json()["equipes"]
        return next(e["inicio"] for e in equipes if e["grupo"] == grupo)

    grupo = cliente(ADMIN).get("/api/cadastros").get_json()["equipes"][0]["grupo"]
    assert cadastrar(ADMIN, "inicio", grupo=grupo, inicio="2027-01-01").status_code == 200
    assert inicio(grupo) == "2027-01-01"
    assert cadastrar(ADMIN, "inicio", grupo=grupo, inicio="").status_code == 200
    assert not inicio(grupo)
    assert cadastrar(ADMIN, "inicio", grupo=grupo, inicio="31/13").status_code == 400


def test_programar_ferias_automatico_mostra_e_grava_sem_passar_da_cota(base):
    base.query(Colaborador).filter_by(CHAPA="0010").one().DATA_LIMITE_FERIAS = date(2027, 12, 20)
    base.commit()
    antes = cliente(ADMIN).post("/api/folgas/programar-ferias", json={}).get_json()
    assert antes["aplicado"] is False and antes["resumo"]["total"] >= 1
    assert all(date.fromisoformat(p["inicio"]).weekday() == 0 for p in antes["propostas"])
    assert da(ler(ADMIN), "0010")["lancamentos"] == []  # só mostrou

    depois = cliente(ADMIN).post("/api/folgas/programar-ferias", json={"aplicar": True}).get_json()
    assert depois["aplicado"] is True
    assert len(da(ler(ADMIN), "0010")["lancamentos"]) == 1
    # rodar de novo não programa quem já está programado
    de_novo = cliente(ADMIN).post("/api/folgas/programar-ferias", json={}).get_json()
    assert "0010" not in {p["chapa"] for p in de_novo["propostas"]}
    # só o Administrador programa automaticamente; o supervisor nem vê o botão
    assert cliente(SUP_BACABAL).post("/api/folgas/programar-ferias", json={}).status_code == 403
    assert ler(ADMIN).get_json()["pode"]["automatica"] is True and ler(SUP_BACABAL).get_json()["pode"]["automatica"] is False


def test_reprogramar_ferias_troca_a_marcacao_em_vez_de_somar(base):
    assert cadastrar(SUP_BACABAL, "ausencia", chapa="0010", tipo="FER", inicio="2027-09-06", fim="2027-10-05").status_code == 200
    r = cadastrar(SUP_BACABAL, "ausencia", chapa="0010", tipo="FER", inicio="2027-09-23", fim="2027-10-22",
                  substitui="0010|2027-09-06|FER")
    assert r.status_code == 200
    ferias = [a for a in cliente(SUP_BACABAL).get("/api/cadastros").get_json()["ausencias"] if a["chapa"] == "0010"]
    assert [a["inicio"] for a in ferias] == ["2027-09-23"]  # a antiga saiu
    # sem 'substitui' continua somando (outro período)
    assert cadastrar(SUP_BACABAL, "ausencia", chapa="0010", tipo="FER", inicio="2028-09-04", fim="2028-10-03").status_code == 200
    assert len([a for a in cliente(SUP_BACABAL).get("/api/cadastros").get_json()["ausencias"] if a["chapa"] == "0010"]) == 2


def test_reimportar_ferias_com_a_data_trocada_nao_deixa_duas(base):
    gravadas = {
        "1001|2027-04-05|FER": {"chapa": "1001", "tipo": "FER", "inicio": "2027-04-05", "fim": "2027-05-04"},
        "1001|2027-09-06|FER": {"chapa": "1001", "tipo": "FER", "inicio": "2027-09-06", "fim": "2027-09-20"},
        "1002|2027-04-05|FER": {"chapa": "1002", "tipo": "FER", "inicio": "2027-04-05", "fim": "2027-05-04"},
    }
    assert folgas.ferias_trocadas(gravadas, [("1001", "2027-04-12", "2027-05-11")]) == ["1001|2027-04-05|FER"]
    assert folgas.ferias_trocadas(gravadas, [("1001", "2027-04-05", "2027-05-04")]) == []


@pytest.mark.parametrize("corpo", [{"colunas": 1, "linhas": 2}, {"colunas": ["A"], "linhas": "x"}])
def test_excel_com_corpo_malformado_e_recusado(base, corpo):
    assert cliente(ADMIN).post("/api/folgas/excel", json=corpo).status_code == 400


def test_excel_mantem_numero_negativo_como_numero(base):
    r = cliente(ADMIN).post("/api/folgas/excel", json={"colunas": ["DIAS"], "linhas": [[-5]]})
    assert load_workbook(BytesIO(r.data)).active["A2"].value == -5


def test_abono_conta_os_dez_dias_vendidos_no_periodo():
    antiga, ferias = date(2025, 5, 1), (date(2025, 9, 1), date(2025, 9, 20))
    sem = folgas.situacao_das_ferias(HOJE, date(2020, 1, 1), antiga, [ferias])
    com = folgas.situacao_das_ferias(HOJE, date(2020, 1, 1), antiga, [(*ferias, True)])
    assert (sem["aquisitivo"], sem["gozados"]) == ("2025-05-01", 20)
    assert (com["aquisitivo"], com["gozados"]) == ("2026-05-01", 0)


def test_ferias_com_abono_sao_gravadas_e_limitadas_a_20_dias(base):
    marcar = lambda fim, **extra: cadastrar(SUP_BACABAL, "ausencia", chapa="0010", tipo="FER", inicio="2027-09-06", fim=fim, **extra)
    ficha = lambda: next(p for p in ler(SUP_BACABAL).get_json()["pessoas"] if p["chapa"] == "0010")["ferias"]
    assert marcar("2027-10-05", abono=True).status_code == 400
    assert marcar("2027-09-25", abono=True).status_code == 200
    assert ficha()["abono"] is True and ficha()["volta"] == "2027-09-26"
    assert marcar("2027-09-25").status_code == 200 and ficha()["abono"] is True
    assert marcar("2027-10-05", abono=False).status_code == 200 and ficha()["abono"] is False


def test_planilha_de_ferias_mantem_o_abono_ja_marcado():
    gravadas = {"1001|2027-04-05|FER": {"chapa": "1001", "tipo": "FER", "inicio": "2027-04-05", "fim": "2027-04-24", "abono": True}}
    def docs(inicio, fim):
        novas = [("1001", inicio, fim)]
        return list(folgas.ferias_da_planilha(gravadas, novas, folgas.ferias_trocadas(gravadas, novas)).values())[0]
    assert docs("2027-04-05", "2027-04-24")["abono"] is True
    assert docs("2027-04-12", "2027-05-01")["abono"] is True
    assert "abono" not in docs("2027-04-12", "2027-05-11")  # 30 dias: não há mais o que vender
    assert "abono" not in docs("2027-09-06", "2027-09-25")
