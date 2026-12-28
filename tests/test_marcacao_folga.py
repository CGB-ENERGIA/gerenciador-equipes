"""Marcação de folga: a troca do dia trabalhado na folga por outro dia, na Escala."""

import json
from datetime import date, timedelta

import pytest

from jornada import escala_prevista
from ponto import marcacao_folga as mf
from ponto import ponto_diario
from tests.test_regras_acesso_jornada import ADMIN, SUP_BACABAL, sessao  # noqa: F401
from tests.test_rotas_jornada import banco, cliente  # noqa: F401

NATAL, SEGUNDA = date(2026, 12, 25), date(2026, 12, 28)


def previsto(cod, trabalha=False):
    return {"cod": cod, "trabalha": trabalha, "s": [420, 0, 0, 960] if trabalha else [0, 0, 0, 0], "hb": 480 if trabalha else 0, "turno": None}


T, F = previsto("T", True), previsto("F")


@pytest.mark.parametrize("prevista, batidas, data, trecho", [
    (F, [420, 960], NATAL, ""),
    (previsto("FE"), [420], NATAL, ""),
    (T, [420, 960], NATAL, "Não havia folga prevista"),
    (F, [], NATAL, "Não há batida"),
    (None, [420], NATAL, "Sem escala"),
    (F, [420], date(2026, 12, 15), "a partir de 16/12/2026"),
])
def test_o_dia_trabalhado_precisa_ser_folga_com_batida(prevista, batidas, data, trecho):
    motivo = mf.motivo_da_origem(prevista, batidas, data)
    assert trecho in motivo and bool(motivo) == bool(trecho)


def test_dia_ja_trocado_diz_para_quando_a_folga_foi():
    troca = {"c": "T", "t": 9, "tf": 9, "par": "2026-12-28"}
    assert mf.motivo_da_origem(T, [420], NATAL, troca) == "A folga deste dia já foi marcada para 28/12/2026."
    assert "Não havia" in mf.motivo_da_origem(T, [420], NATAL, {**troca, "t": 10})  # mexeram no dia depois


@pytest.mark.parametrize("prevista, batidas, trecho", [
    (T, [], ""),
    (F, [], "Folga já prevista para esta data."),
    (previsto("FO"), [], "Folga já prevista para esta data."),
    (previsto("FE"), [], "Feriado já previsto"),
    (previsto("FER"), [], "Sem trabalho previsto"),
    (None, [], "Sem trabalho previsto"),
    (T, [420], "trabalhou nesta data"),
])
def test_a_nova_folga_so_cabe_em_dia_previsto_de_trabalho(prevista, batidas, trecho):
    motivo = mf.motivo_do_destino(prevista, batidas, SEGUNDA, NATAL)
    assert trecho in motivo and bool(motivo) == bool(trecho)


def test_a_nova_folga_fica_no_mesmo_mes_calendario():
    assert mf.motivo_do_destino(T, [], date(2026, 12, 31), NATAL) == ""
    assert "mesmo mês do dia trabalhado (12/2026)" in mf.motivo_do_destino(T, [], date(2027, 1, 1), NATAL)
    assert "mesmo mês" in mf.motivo_do_destino(T, [], date(2027, 12, 25), NATAL)
    assert mf.mes_de(date(2028, 2, 10)) == (date(2028, 2, 1), date(2028, 2, 29))


def test_a_troca_inverte_os_dois_dias_e_guarda_o_que_havia_antes():
    ajustes = {"2026-12-28": {"c": "T", "hq": "adm", "h": ["08:00"], "t": 1}}
    novos = mf.ajustes_da_troca({}, {"p": "TTTTTFF"}, ajustes, NATAL, SEGUNDA, "F", 420, 99)
    assert novos["2026-12-25"] == {"c": "T", "t": 99, "tf": 99, "par": "2026-12-28", "hq": "adm", "h": ["08:00"]}
    assert novos["2026-12-28"] == {"c": "F", "t": 99, "tf": 99, "par": "2026-12-25", "ant": {"c": "T", "hq": "adm"},
                                   "antes": ajustes["2026-12-28"]}
    # trocar de novo o mesmo dia: 'ant' continua sendo o de antes da primeira troca
    de_novo = mf.ajustes_da_troca({}, None, novos, SEGUNDA, date(2026, 12, 29), "F", 420, 100)
    assert de_novo["2026-12-28"]["c"] == "T" and de_novo["2026-12-28"]["ant"] == {"c": "T", "hq": "adm"}
    assert "ant" not in de_novo["2026-12-29"]


def test_feriado_trabalhado_vira_trabalho_em_feriado_e_o_plantao_recebe_o_turno_da_batida():
    assert mf.ajustes_da_troca({}, None, {}, NATAL, SEGUNDA, "FE", 420, 1)["2026-12-25"]["c"] == "TF"
    ciclo = {"p": "AABBFF", "tA": ["07:00", "15:00"], "tB": ["15:00", "23:00"]}
    assert mf.ajustes_da_troca({}, ciclo, {}, NATAL, SEGUNDA, "F", 14 * 60 + 50, 1)["2026-12-25"]["tu"] == "B"
    assert mf.ajustes_da_troca({}, ciclo, {}, NATAL, SEGUNDA, "F", 7 * 60, 1)["2026-12-25"]["tu"] == "A"


def test_a_escala_le_a_troca_como_trabalho_e_folga():
    emp = {"mat": "10", "ciclo": "5x2", "off": 0, "h1": "07:00", "h2": "11:00", "h3": "12:00", "h4": "16:00"}
    ciclos = {"5x2": {"id": "5x2", "p": "TTTTTFF"}}
    ler = lambda aj: {d["data"]: d["cod"] for d in escala_prevista.periodo(emp, ciclos, NATAL, SEGUNDA, aj)}  # noqa: E731
    antes = ler({})
    folga = next(d for d, c in antes.items() if c == "F")
    trabalho = next(d for d, c in antes.items() if c == "T")
    depois = ler(mf.ajustes_da_troca(emp, ciclos["5x2"], {}, folga, trabalho, "F", 420, 1))
    assert depois[folga] == "T" and depois[trabalho] == "F"


@pytest.fixture
def tela(banco, monkeypatch):  # noqa: F811
    """A rota inteira, com a escala e as batidas de duas pessoas; só o banco é falso."""
    from jornada import jornada_he
    monkeypatch.setattr(mf, "SessionLocal", jornada_he.SessionLocal)
    pessoas = [{"chapa": c, "nome": c, "funcao": "", "base": "BACABAL", "equipe": "E", "supervisor": ""} for c in ("10", "20")]
    monkeypatch.setattr(mf.folgas, "_hoje", lambda: NATAL)
    monkeypatch.setattr(mf, "_apurado_ate", lambda _s: NATAL)
    monkeypatch.setattr(mf, "roster", lambda _s, com_livres=False: pessoas)
    dias = {NATAL: F, SEGUNDA: T, NATAL + timedelta(days=1): F}
    monkeypatch.setattr(ponto_diario, "ler_escala", lambda *_a: {
        "previstos": {"10": dias, "20": dias}, "emps": {"10": {"_id": "10"}, "20": {"_id": "0020"}}, "ciclos": {}, "ajustes": {}})
    monkeypatch.setattr(mf, "_batidas", lambda *_a: {"10": {NATAL: [420, 960]}, "20": {NATAL: [420, 960]}})
    gravados = []
    monkeypatch.setattr(jornada_he, "consulta", lambda _s, sql, **p: gravados.append(p) or [])
    monkeypatch.setattr(jornada_he, "auditar", lambda *_a, **_k: None)
    monkeypatch.setattr(jornada_he, "_escopo", lambda *_a, **_k: tela_escopo[0])
    tela_escopo = [None]
    return gravados, tela_escopo


def marcar(usuario, *marcacoes, dia="2026-12-25"):
    corpo = {"dia": dia, "marcacoes": [{"chapa": c, "para": p} for c, p in marcacoes]}
    return cliente(usuario).post("/api/marcacao-folga", json=corpo)


def test_marcar_grava_os_dois_dias_de_cada_pessoa_no_documento_dela(tela):
    gravados, _ = tela
    r = marcar(ADMIN, ("10", "2026-12-28"), ("20", "2026-12-28"))
    assert r.status_code == 200 and r.get_json()["n"] == 2
    docs = {d["id"]: d["m"] for d in json.loads(gravados[-1]["docs"])}
    assert set(docs) == {"10", "0020"}
    assert {d: a["c"] for d, a in docs["10"].items()} == {"2026-12-25": "T", "2026-12-28": "F"}


def test_quem_e_recusado_nao_impede_os_outros(tela):
    gravados, _ = tela
    r = marcar(ADMIN, ("10", "2026-12-28"), ("20", "2026-12-26"))
    corpo = r.get_json()
    assert r.status_code == 200 and corpo["n"] == 1 and corpo["marcadas"] == ["10"]
    assert corpo["erros"] == {"20": "Folga já prevista para esta data."}
    assert [d["id"] for d in json.loads(gravados[-1]["docs"])] == ["10"]


def test_com_todos_recusados_nada_e_gravado(tela):
    gravados, _ = tela
    r = marcar(ADMIN, ("10", "2026-12-26"), ("20", "2026-12-26"))
    assert r.status_code == 422 and set(r.get_json()["erros"]) == {"10", "20"} and gravados == []


def test_menos_folga_do_dia_conta_do_inicio_ate_o_dia():
    dias = {NATAL + timedelta(days=n): {**p, "data": NATAL + timedelta(days=n)} for n, p in enumerate([F, F, T, F])}
    pontos = [{"chapa": "0010", "data": NATAL + timedelta(days=n), "batidas": b, "previsto": [0, 0, 0, 0], "hbase": 0, "htrab": None}
              for n, b in [(0, [420, 960]), (2, [420, 960]), (3, [420, 960])]]
    conta = lambda ate: ponto_diario.menos_folga(pontos, {"10": dias}, NATAL, ate)["10"]["detalhe"]  # noqa: E731
    assert "folgou 0 de 1" in conta(NATAL)
    assert "folgou 1 de 2" in conta(NATAL + timedelta(days=2)) and conta(NATAL + timedelta(days=2)).endswith("folga de 25/12.")
    assert "folgou 1 de 3" in conta(SEGUNDA) and conta(SEGUNDA).endswith("folga de 25/12, 28/12.")
    assert ponto_diario.menos_folga(pontos[1:2], {"10": dias}, NATAL, NATAL + timedelta(days=2)) == {}


def test_fora_do_escopo_e_pedido_torto_sao_recusados(tela):
    gravados, escopo = tela
    escopo[0] = {"10"}
    r = marcar(SUP_BACABAL, ("20", "2026-12-28"))
    assert r.status_code == 422 and set(r.get_json()["erros"]) == {"20"}
    fora_do_mes = marcar(ADMIN, ("10", "2027-01-04"))
    assert fora_do_mes.status_code == 422 and "mesmo mês" in fora_do_mes.get_json()["erros"]["10"]
    assert marcar(ADMIN, ("10", "ontem")).status_code == 400
    assert marcar(ADMIN, ("10", "2026-12-28"), ("10", "2026-12-28")).status_code == 400
    assert marcar(ADMIN).status_code == 400
    assert gravados == []


def test_so_se_exclui_a_troca_que_os_dois_dias_ainda_tem():
    primeira = mf.ajustes_da_troca({}, None, {}, NATAL, SEGUNDA, "F", 420, 1)
    assert mf.trocas_do_mes(primeira, *mf.mes_de(NATAL)) == [(NATAL, SEGUNDA)]
    assert mf.motivo_da_exclusao(primeira, NATAL, SEGUNDA) == ""
    # trabalhou também na nova folga e ela foi para o dia 29: desfaz-se de trás para a frente
    terca = date(2026, 12, 29)
    duas = {**primeira, **mf.ajustes_da_troca({}, None, primeira, SEGUNDA, terca, "F", 420, 2)}
    assert mf.trocas_do_mes(duas, *mf.mes_de(NATAL)) == [(NATAL, SEGUNDA), (SEGUNDA, terca)]
    assert "Exclua primeiro" in mf.motivo_da_exclusao(duas, NATAL, SEGUNDA)
    assert mf.motivo_da_exclusao(duas, SEGUNDA, terca) == ""
    assert duas["2026-12-28"]["antes"] == primeira["2026-12-28"]
    mexido = {**primeira, "2026-12-28": {**primeira["2026-12-28"], "c": "FER", "t": 5}}
    assert "alterado na Escala" in mf.motivo_da_exclusao(mexido, NATAL, SEGUNDA)


def test_excluir_devolve_o_ajuste_que_havia(tela, monkeypatch):
    gravados, escopo = tela
    havia = {"2026-12-28": {"c": "T", "hq": "adm", "h": ["08:00"], "t": 1}}
    ajustes = {**havia, **mf.ajustes_da_troca({}, None, havia, NATAL, SEGUNDA, "F", 420, 7)}
    monkeypatch.setattr(ponto_diario, "ler_escala", lambda *_a: {
        "previstos": {"10": {}}, "emps": {"10": {"_id": "0010"}, "20": {"_id": "20"}}, "ajustes": {"10": ajustes}})
    monkeypatch.setattr(mf.nucleo, "consulta", lambda _s, _sql, **p: gravados.append(p) or [{"id": "0010"}])
    [m] = cliente(ADMIN).get("/api/marcacao-folga?dia=2026-12-25").get_json()["marcadas"]
    assert (m["chapa"], m["de"], m["para"], m["motivo"], m["avisos"], m["feriado"]) == ("10", "2026-12-25", "2026-12-28", "", [], False)
    excluir = lambda quem, **c: cliente(quem).post("/api/marcacao-folga/excluir", json=c)  # noqa: E731
    assert excluir(ADMIN, dia="2026-12-26", chapa="10").status_code == 404
    escopo[0] = {"20"}
    assert excluir(SUP_BACABAL, dia="2026-12-25", chapa="10").status_code == 404
    assert gravados == []
    escopo[0] = None
    assert excluir(ADMIN, dia="2026-12-25", chapa="10").status_code == 200
    g = gravados[-1]
    assert (g["id"], g["de"], g["para"], g["tf"]) == ("0010", "2026-12-25", "2026-12-28", "7")
    assert json.loads(g["antes"]) == havia


def test_consultar_devolve_o_motivo_de_cada_dia(tela):
    r = cliente(ADMIN).post("/api/marcacao-folga/consultar", json={"dia": "2026-12-25", "chapas": ["10"]})
    assert (r.get_json()["de"], r.get_json()["ate"]) == ("2026-12-16", "2026-12-31")  # desde o início da Escala, antes de hoje também
    [p] = r.get_json()["pessoas"]
    assert p["chapa"] == "10" and p["motivo"] == "" and p["batidas"] == [420, 960]
    assert p["dias"]["2026-12-28"] == ["T", "", []]
    assert p["dias"]["2026-12-26"] == ["F", "Folga já prevista para esta data.", []]


def calendario(previstos, linhas, quantos=4):
    pessoa = {"chapa": "10", "nome": "ANA"}
    escala = {"10": {NATAL + timedelta(days=n): {**p, "data": NATAL + timedelta(days=n)} for n, p in enumerate(previstos)}}
    pontos = [{"chapa": "10", "data": NATAL + timedelta(days=n), "batidas": b, "previsto": [0, 0, 0, 0], "hbase": 0, "htrab": None}
              for n, b in linhas]
    return ponto_diario.montar_calendario([pessoa], escala, pontos, NATAL, quantos)[0]


def test_folgas_previstas_vao_ate_o_ultimo_ponto_e_ferias_nao_e_folga():
    c = calendario([F, F, T, F], [(0, [420, 960]), (2, [420, 960])])
    assert c["folgas_previstas"] == [0, 1]  # a folga do dia 28 ainda não chegou
    assert calendario([T, F, T], [(0, [420, 960]), (2, [420])], 3)["folgas_previstas"] == [1]
    assert calendario([previsto("FER"), T], [(1, [420, 960])], 2)["folgas_previstas"] == []


def test_a_nova_folga_pode_ser_em_dia_que_ja_passou_se_ele_nao_bateu_ponto(tela, monkeypatch):
    gravados, _ = tela
    ontem = NATAL - timedelta(days=1)
    dias = {ontem - timedelta(days=1): T, ontem: T, NATAL: F}
    monkeypatch.setattr(ponto_diario, "ler_escala", lambda *_a: {
        "previstos": {"10": dias, "20": dias}, "emps": {"10": {"_id": "10"}, "20": {"_id": "20"}}, "ciclos": {}, "ajustes": {}})
    monkeypatch.setattr(mf, "_batidas", lambda *_a: {"10": {NATAL: [420, 960]}, "20": {NATAL: [420, 960], ontem: [420, 960]}})
    monkeypatch.setattr(mf.folgas, "_hoje", lambda: date(2027, 1, 2))  # nem o mês encerrado impede
    r = cliente(ADMIN).post("/api/marcacao-folga/consultar", json={"dia": "2026-12-25", "chapas": ["10"]}).get_json()
    assert r["de"] == "2026-12-16" and r["pessoas"][0]["motivo"] == "" and r["pessoas"][0]["dias"]["2026-12-24"][1] == ""
    r = marcar(ADMIN, ("10", "2026-12-24"), ("20", "2026-12-24")).get_json()
    assert r["marcadas"] == ["10"] and r["erros"] == {"20": "O colaborador trabalhou nesta data."}
    [doc] = json.loads(gravados[-1]["docs"])
    assert {d: a["c"] for d, a in doc["m"].items()} == {"2026-12-25": "T", "2026-12-24": "F"}


def test_sobreaviso_vale_como_folga_igual_na_escala():
    sa = previsto("SA")
    assert mf.motivo_da_origem(sa, [420, 960], NATAL) == ""  # acionado: pode ganhar outro dia
    assert "Não há batida" in mf.motivo_da_origem(sa, [], NATAL)
    assert mf.motivo_do_destino(sa, [], SEGUNDA, NATAL) == "Folga já prevista para esta data."
    ajustes = {"2026-12-25": {"c": "SA", "t": 1}}
    novo = mf.ajustes_da_troca({}, None, ajustes, NATAL, SEGUNDA, "SA", 420, 9)["2026-12-25"]
    assert novo["c"] == "T" and novo["antes"] == {"c": "SA", "t": 1}  # excluir devolve o sobreaviso


def test_avisa_semana_sem_folga_e_mais_de_seis_dias_seguidos_sem_impedir(tela):
    # segunda 21/12 a domingo 27/12; a única folga da semana, no domingo, foi trabalhada
    d = lambda n: date(2026, 12, n)  # noqa: E731
    previstos = {d(n): F if n in (20, 27) else T for n in range(16, 32)}
    batidas = {d(27): [420, 960]}
    fora = mf.avisos_da_troca(previstos, batidas, d(27), d(30))
    assert fora == ["A semana de 21/12 a 27/12 fica sem folga.", "9 dias seguidos de trabalho, de 21/12 a 29/12."]
    assert mf.avisos_da_troca(previstos, batidas, d(27), d(23)) == ["8 dias seguidos de trabalho, de 24/12 a 31/12."]
    assert mf.avisos_da_troca({**previstos, d(30): F}, batidas, d(27), d(24)) == []
    # dia já apurado e sem batida interrompe a sequência, mas a falta não é repouso da semana
    foi = {**{d(n): [420, 960] for n in range(16, 28)}, d(23): []}
    assert mf.avisos_da_troca(previstos, foi, d(27), d(30), d(27)) == ["A semana de 21/12 a 27/12 fica sem folga."]
    assert mf.avisos_da_troca(previstos, {**foi, d(23): [420]}, d(27), d(30), d(27)) == [
        "A semana de 21/12 a 27/12 fica sem folga.", "14 dias seguidos de trabalho, de 16/12 a 29/12."]
    # feriado não é repouso, sobreaviso sem acionamento é
    assert len(mf.avisos_da_troca({**previstos, d(25): previsto("FE")}, batidas, d(27), d(28))) == 1
    assert mf.avisos_da_troca({**previstos, d(25): previsto("SA")}, batidas, d(27), d(28)) == []
    # o aviso vem na consulta e na lista, e a marcação grava
    gravados, _ = tela
    assert marcar(ADMIN, ("10", "2026-12-28")).status_code == 200 and gravados


def test_o_sinal_de_sobreaviso_trabalhado_nao_conta_na_confirmacao_e_volta_na_exclusao():
    novos = mf.ajustes_da_troca({"ciclo": "5x2-SD"}, None, {SEGUNDA.isoformat(): {"st": True}}, NATAL, SEGUNDA, "F", 420, 1)
    nova_folga = novos[SEGUNDA.isoformat()]
    assert "ant" not in nova_folga and nova_folga["antes"] == {"st": True} and nova_folga["c"] == "F"
