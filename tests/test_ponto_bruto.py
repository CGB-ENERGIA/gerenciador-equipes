"""Ponto bruto (AFD): turnos que viram a noite, dias provisórios e as rotas.
A leitura do arquivo é no navegador (frontend/tests/afd.test.js)."""

import json
from datetime import datetime

import pytest

from he import he_bruto as bruto
from tests.test_regras_acesso_jornada import ADMIN, SUP_BACABAL, sessao  # noqa: F401
from tests.test_rotas_jornada import banco, cliente  # noqa: F401
from tests.test_horas_extras import consultas  # noqa: F401


def dt(texto):
    return datetime.fromisoformat(texto)


def test_dia_normal_tem_um_turno_de_quatro_marcacoes():
    marcas = [dt(f"2026-12-14T{h}") for h in ("07:00", "12:00", "13:00", "17:00")]
    assert len(bruto.agrupar_turnos(marcas)) == 1


def test_turno_da_noite_fica_no_dia_em_que_comecou():
    marcas = [dt("2026-12-14T19:00"), dt("2026-12-14T23:00"), dt("2026-12-15T00:00"), dt("2026-12-15T07:00")]
    turnos = bruto.agrupar_turnos(marcas)
    assert len(turnos) == 1
    linha = bruto.linha_do_turno("123", "ANA", "VIGIA", turnos[0])
    assert linha["data"] == "2026-12-14"
    assert linha["p"] == [1140, 1380, 0, 420]
    assert linha["ht"] == 4 * 60 + 7 * 60


def test_12x36_com_duas_marcacoes_e_dois_turnos_seguidos():
    marcas = [dt("2026-12-14T07:00"), dt("2026-12-14T19:00"), dt("2026-12-16T07:00"), dt("2026-12-16T19:00")]
    assert [t[0].date().isoformat() for t in bruto.agrupar_turnos(marcas)] == ["2026-12-14", "2026-12-16"]


def test_saida_esquecida_nao_gruda_no_dia_seguinte():
    marcas = [dt("2026-12-14T07:00"), dt("2026-12-15T07:00"), dt("2026-12-15T17:00")]
    turnos = bruto.agrupar_turnos(marcas)
    assert [len(t) for t in turnos] == [1, 2]
    assert bruto.linha_do_turno("123", "ANA", "", turnos[0])["ht"] is None  # ímpar: sem horas trabalhadas


def test_marcacao_depois_da_gravacao_nao_vale():
    assert bruto.marcacao_valida(dt("2026-12-14T07:00"), dt("2026-12-14T07:00"))
    assert bruto.marcacao_valida(dt("2026-12-14T07:00"), dt("2026-12-16T09:00"))  # lançada depois (retroativa)
    assert not bruto.marcacao_valida(dt("2026-12-21T07:00"), dt("2026-12-15T10:00"))
    assert bruto.marcacao_valida(dt("2026-12-14T09:00"), dt("2026-12-14T07:00"))  # poucas horas: tolerado


def test_toque_duplicado_vira_uma_marcacao():
    marcas = [dt("2026-12-14T07:00"), dt("2026-12-14T07:01"), dt("2026-12-14T17:00")]
    assert [len(t) for t in bruto.agrupar_turnos(marcas)] == [2]


def test_turno_longo_de_13_horas_com_duas_marcacoes_fica_inteiro():
    assert [len(t) for t in bruto.agrupar_turnos([dt("2026-12-14T06:55"), dt("2026-12-14T19:55")])] == [2]


def test_marcacao_que_faltava_nao_engole_a_entrada_do_dia_seguinte():
    # sobrou só a saída das 19:34; a entrada das 07:30 do dia seguinte tem par logo adiante
    marcas = [dt("2026-12-14T19:34"), dt("2026-12-15T07:30"), dt("2026-12-15T12:00"), dt("2026-12-15T13:00"), dt("2026-12-15T17:30")]
    turnos = bruto.agrupar_turnos(marcas)
    assert [len(t) for t in turnos] == [1, 4]


def test_saida_de_madrugada_fica_na_vespera_como_no_ponto_diario():
    # 08:00 às 02:00 são 18h: antes a saída abria outro dia e grudava na batida das 14:01
    marcas = [dt("2026-12-21T08:00"), dt("2026-12-22T02:00"), dt("2026-12-22T14:01")]
    turnos = bruto.agrupar_turnos(marcas)
    assert turnos == [marcas[:2], marcas[2:]]
    linha = bruto.linha_do_turno("123", "ANA", "", turnos[0])
    assert (linha["data"], linha["p"], linha["ht"]) == ("2026-12-21", [480, 120], 1080)
    # mais de 20h é saída esquecida: cada batida fica no seu dia
    assert len(bruto.agrupar_turnos([dt("2026-12-21T07:06"), dt("2026-12-22T03:18")])) == 2
    # véspera completa: a batida da madrugada abre o dia dela
    completa = [dt("2026-12-21T08:00"), dt("2026-12-21T17:00"), dt("2026-12-22T04:00"), dt("2026-12-22T12:00")]
    assert [len(t) for t in bruto.agrupar_turnos(completa)] == [2, 2]


# ---- rotas

def test_supervisor_nao_importa_ponto_bruto(consultas):  # noqa: F811
    feitas, _ = consultas
    assert cliente(SUP_BACABAL).post("/api/he-bruto", json={"acao": "status"}).status_code == 403
    assert feitas == []


@pytest.mark.parametrize("corpo", [
    {"acao": "lote", "marcacoes": [{"cpf": "123", "m": "2026-12-14T07:00", "g": "2026-12-14T07:00"}]},
    {"acao": "derivar", "de": "2026-12-15", "ate": "2026-12-01"},
    {"acao": "derivar", "de": "2026-01-01", "ate": "2026-12-31"},
    {"acao": "ligar", "cpf": "1", "chapa": "x"},
    {"acao": "outra"},
])
def test_pedido_invalido_de_ponto_bruto(consultas, corpo):  # noqa: F811
    feitas, _ = consultas
    assert cliente(ADMIN).post("/api/he-bruto", json=corpo).status_code in (400,)
    assert not any("insert into" in t for t, _ in feitas)


def test_lote_grava_marcacoes_e_pessoas(consultas):  # noqa: F811
    feitas, respostas = consultas
    respostas["insert into he_marcacoes"] = [{"n": 2}]
    r = cliente(ADMIN).post("/api/he-bruto", json={
        "acao": "lote",
        "funcionarios": [{"cpf": "11122233344", "nome": "ANA SOUZA"}],
        "marcacoes": [{"cpf": "11122233344", "m": "2026-12-14T07:00", "g": "2026-12-14T07:00", "n": 3, "c": "01", "o": True}],
    })
    assert r.status_code == 200 and r.get_json() == {"recebidas": 1, "novas": 2}
    assert any("insert into he_cpf" in t for t, _ in feitas)


def test_derivar_cria_dia_provisorio_so_onde_nao_ha_tratado(consultas):  # noqa: F811
    feitas, respostas = consultas
    respostas["select cpf, nome from he_cpf where chapa is null"] = []
    respostas["from he_marcacoes m"] = [
        {"cpf": "1", "chapa": "123", "marcada_em": dt("2026-12-14T07:00"), "gravada_em": dt("2026-12-14T07:00")},
        {"cpf": "1", "chapa": "123", "marcada_em": dt("2026-12-14T17:00"), "gravada_em": dt("2026-12-14T17:00")},
        {"cpf": "1", "chapa": "123", "marcada_em": dt("2026-12-15T07:00"), "gravada_em": dt("2026-12-15T07:00")},
        {"cpf": "1", "chapa": "123", "marcada_em": dt("2026-12-15T17:00"), "gravada_em": dt("2026-12-15T17:00")},
        {"cpf": "1", "chapa": "123", "marcada_em": dt("2026-12-21T07:00"), "gravada_em": dt("2026-12-15T10:00")},
    ]
    respostas["where origem = 'tratado'"] = [{"chapa": "123", "data": "2026-12-15"}]
    respostas["distinct on (chapa) chapa, nome, funcao"] = [{"chapa": "123", "nome": "ANA SOUZA", "funcao": "ELETRICISTA"}]
    respostas["insert into he_batidas"] = [{"novas": 1, "alteradas": 0}]
    r = cliente(ADMIN).post("/api/he-bruto", json={"acao": "derivar", "de": "2026-12-01", "ate": "2026-12-20"})
    assert r.status_code == 200
    j = r.get_json()
    assert j["dias_novos"] == 1 and j["dias_tratados_mantidos"] == 1 and j["marcacoes_com_data_futura"] == 1
    enviado = [p for t, p in feitas if "insert into he_batidas" in t][0][0]
    assert '"data": "2026-12-14"' in enviado and "2026-12-15" not in enviado


def test_sugestao_de_chapa_por_nome_parecido_ou_chapa_mais_recente():
    ponto = [
        {"chapa": "10", "nome": "JOAO PEDRO LIMA", "data": "2026-12-15"},
        {"chapa": "20", "nome": "ANA MARIA COSTA", "data": "2026-11-15"},
        {"chapa": "21", "nome": "ANA MARIA COSTA", "data": "2026-12-15"},
        {"chapa": "30", "nome": "RITA ALVES SANTOS", "data": "2026-12-15"},
    ]
    pendentes = [
        {"cpf": "1", "nome": "João  Pedro Lima Rocha"},
        {"cpf": "2", "nome": "ANA MARIA COSTA"},
        {"cpf": "3", "nome": "RITA ALVES DOS SANTOS"},
        {"cpf": "4", "nome": "CARLOS TEIXEIRA"},
        {"cpf": "5", "nome": None},
    ]
    s = bruto.sugerir_chapas(pendentes, ponto, ligadas={"30"})
    assert s["1"] == {"chapa": "10", "nome": "JOAO PEDRO LIMA", "motivo": "nome parecido"}
    assert s["2"]["chapa"] == "21" and "mais recente" in s["2"]["motivo"]
    # chapa já ligada a outro CPF não é sugerida, e sem parecido não há palpite
    assert set(s) == {"1", "2"}


# ---- troca de chapa

PONTO_TROCA = [
    {"chapa": "10", "nome": "ANA SOUZA", "primeiro": "2026-10-16", "data": "2026-11-15"},
    {"chapa": "20", "nome": "ANA SOUZA", "primeiro": "2026-11-16", "data": "2026-12-15"},
    {"chapa": "30", "nome": "RUI LIMA", "primeiro": "2026-10-16", "data": "2026-12-15"},
]


def test_chapa_do_dia_segue_a_data_da_troca():
    ant = bruto.registrar_troca([], "10", "20", "2026-11-16")
    assert ant == [{"chapa": "10", "ate": "2026-11-15"}]
    ant = bruto.registrar_troca(ant, "20", "25", "2026-12-01")
    dias = ["2026-11-15", "2026-11-16", "2026-11-30", "2026-12-01"]
    assert [bruto.chapa_do_dia(d, "25", ant) for d in dias] == ["10", "20", "20", "25"]
    assert bruto.chapa_do_dia("2026-01-01", "7", None) == "7"


@pytest.mark.parametrize("ligada", ["10", "20"])
def test_aviso_de_troca_ligado_na_antiga_ou_na_nova(ligada):
    [a] = bruto.possiveis_trocas([{"cpf": "1", "chapa": ligada}], PONTO_TROCA)
    assert (a["antiga"], a["nova"], a["desde"], a["juntas"]) == ("10", "20", "2026-11-16", False)
    assert a["outra"] == ("20" if ligada == "10" else "10")


def test_sem_aviso_quando_ja_explicado_recusado_ou_de_outro_cpf():
    def avisos(*p):
        return bruto.possiveis_trocas(list(p), PONTO_TROCA)
    assert avisos({"cpf": "1", "chapa": "20", "anteriores": [{"chapa": "10", "ate": "2026-11-15"}]}) == []
    assert avisos({"cpf": "1", "chapa": "10", "recusadas": ["20"]}) == []
    assert avisos({"cpf": "1", "chapa": "10"}, {"cpf": "2", "chapa": "20"}) == []
    assert avisos({"cpf": "3", "chapa": "30"}) == []


def test_tres_chapas_viram_dois_avisos_seguidos():
    ponto = [*PONTO_TROCA[:2], {"chapa": "25", "nome": "ANA SOUZA", "primeiro": "2026-12-16", "data": "2026-12-20"}]
    [a] = bruto.possiveis_trocas([{"cpf": "1", "chapa": "25"}], ponto)
    assert (a["antiga"], a["nova"]) == ("20", "25")
    [b] = bruto.possiveis_trocas([{"cpf": "1", "chapa": "25", "anteriores": [{"chapa": "20", "ate": "2026-12-15"}]}], ponto)
    assert (b["antiga"], b["nova"], b["desde"]) == ("10", "20", "2026-11-16")


def test_confirmar_troca_grava_e_apaga_so_o_provisorio_fora_de_lugar(consultas):  # noqa: F811
    feitas, respostas = consultas
    respostas["from he_cpf where"] = [{"cpf": "1", "chapa": "10", "anteriores": [], "recusadas": []}]
    respostas["group by chapa"] = PONTO_TROCA
    respostas["where origem = 'bruto' and chapa = any"] = [
        {"chapa": "10", "data": "2026-11-15"}, {"chapa": "10", "data": "2026-12-16"}]
    corpo = {"acao": "trocar", "cpf": "1", "antiga": "10", "nova": "20", "desde": "2026-12-01"}  # a data enviada não conta: vale a do ponto
    adm = cliente(ADMIN)
    assert adm.post("/api/he-bruto", json={**corpo, "nova": "30"}).status_code == 409
    assert not any("update he_cpf" in t or "delete" in t for t, _ in feitas)
    r = adm.post("/api/he-bruto", json=corpo)
    assert r.status_code == 200 and r.get_json()["provisorios_apagados"] == 1
    [gravado] = [p for t, p in feitas if "update he_cpf" in t]
    assert gravado[1] == "20" and '"ate": "2026-11-15"' in gravado[2]
    [apagado] = [(t, p[0]) for t, p in feitas if "delete from he_batidas" in t]
    assert "b.origem = 'bruto'" in apagado[0] and "2026-12-16" in apagado[1] and "2026-11-15" not in apagado[1]


def test_derivar_separa_os_dias_pela_troca(consultas):  # noqa: F811
    feitas, respostas = consultas
    respostas["from he_marcacoes m"] = [
        {"cpf": "1", "chapa": "20", "anteriores": [{"chapa": "10", "ate": "2026-12-14"}], "marcada_em": dt(m), "gravada_em": dt(m)}
        for m in ("2026-12-14T20:00", "2026-12-15T05:00", "2026-12-15T20:00", "2026-12-16T05:00")]
    respostas["insert into he_batidas"] = [{"novas": 2, "alteradas": 0}]
    assert cliente(ADMIN).post("/api/he-bruto", json={"acao": "derivar", "de": "2026-12-01", "ate": "2026-12-20"}).status_code == 200
    linhas = json.loads([p for t, p in feitas if "insert into he_batidas" in t][0][0])
    # o turno da noite que cruza a troca fica na chapa do dia em que começou
    assert {(x["chapa"], x["data"]) for x in linhas} == {("10", "2026-12-14"), ("20", "2026-12-15")}


# ---- pessoa nova (só no cadastro) e ligar várias

def test_liga_pelo_cadastro_quem_ainda_nao_tem_ponto():
    fontes = [{"chapa": "1", "nome": "ANA SOUZA"}, {"chapa": "1", "nome": "Ana  Souza"}, {"chapa": "2", "nome": "RUI LIMA"},
              {"chapa": "3", "nome": "RUI LIMA"}, {"chapa": "4", "nome": "EVA REIS"}, {"chapa": "5", "nome": "LIA DIAS"}]
    pendentes = [{"cpf": "a", "nome": "ANA SOUZA"}, {"cpf": "b", "nome": "RUI LIMA"}, {"cpf": "c", "nome": "EVA REIS"},
                 {"cpf": "d", "nome": "LIA DIAS"}, {"cpf": "e", "nome": "LIA DIAS"}, {"cpf": "f", "nome": None}]
    # duas chapas, chapa de outro CPF e dois CPFs com o mesmo nome ficam para a pessoa resolver
    assert bruto.ligar_por_nome(pendentes, fontes, {"4"}) == [{"cpf": "a", "chapa": "1"}]


def test_sugestao_diz_quando_veio_do_cadastro():
    s = bruto.sugerir_chapas([{"cpf": "1", "nome": "ANA MARIA SOUZA LIMA"}],
                             [{"chapa": "7", "nome": "ANA MARIA SOUZA", "data": "2026-12-21", "cadastro": True}], set())
    assert s["1"]["chapa"] == "7" and "cadastro" in s["1"]["motivo"]


def test_ligar_varios_liga_as_boas_e_explica_as_outras(consultas):  # noqa: F811
    feitas, respostas = consultas
    respostas["select cpf, chapa, anteriores, recusadas"] = [{"cpf": "9" * 11, "chapa": "50", "anteriores": []}]
    respostas["select 1 from he_cadastro"] = [{"x": 1}]
    par = [("1", "10"), ("2", "20"), ("3", "20"), ("4", "50"), ("5", "")]
    r = cliente(ADMIN).post("/api/he-bruto", json={
        "acao": "ligar_varios", "pares": [{"cpf": n * 11, "chapa": c} for n, c in par]})
    assert r.status_code == 200 and r.get_json()["ligadas"] == 1
    assert set(r.get_json()["erros"]) == {n * 11 for n in "2345"}
    assert [p for t, p in feitas if "insert into he_cpf" in t] == [["1" * 11, "10"]]
    assert cliente(ADMIN).post("/api/he-bruto", json={"acao": "ligar_varios", "pares": []}).status_code == 400


def test_batida_solta_some_quando_vira_saida_da_vespera(consultas):  # noqa: F811
    feitas, respostas = consultas
    respostas["from he_marcacoes m"] = [
        {"cpf": "1", "chapa": "10", "marcada_em": dt(m), "gravada_em": dt(m)} for m in ("2026-12-15T19:00", "2026-12-16T05:00")]
    respostas["origem = 'bruto' and chapa = any"] = [{"chapa": "10", "data": "2026-12-15"}, {"chapa": "10", "data": "2026-12-16"}]
    respostas["insert into he_batidas"] = [{"novas": 0, "alteradas": 1}]
    assert cliente(ADMIN).post("/api/he-bruto", json={"acao": "derivar", "de": "2026-12-14", "ate": "2026-12-17"}).status_code == 200
    [(sql, [apagados])] = [(t, p) for t, p in feitas if "delete from he_batidas" in t]
    assert json.loads(apagados) == [{"chapa": "10", "data": "2026-12-16"}] and "b.origem = 'bruto'" in sql


def test_previa_nao_acusa_mudanca_em_dia_que_fica_com_o_relogio(consultas):  # noqa: F811
    _, respostas = consultas
    existente = {"chapa": "10", "data": "2026-12-17", "p": [420, 1020], "s": [0, 0, 0, 0], "ht": 600, "hb": None,
                 "xe": 0, "xa": 0, "xs": 0, "xe2": 0, "xs2": 0, "ab": 0, "origem": "bruto"}
    respostas["abono as ab, origem"] = [existente]

    def previa(p, ht=0):
        linha = {"chapa": "10", "data": "2026-12-17", "p": p, "s": [0, 0, 0, 0], "ht": ht, "hb": 480}
        j = cliente(ADMIN).post("/api/he-carga", json={"acao": "previa", "tipo": "batidas", "linhas": [linha]}).get_json()
        return j["iguais"], j["alteradas"]
    assert previa([]) == (1, 0)
    assert previa([420]) == (1, 0)  # só a entrada, sem horas: dia ainda aberto
    assert previa([1140], 600) == (0, 1)  # turno da noite fechado: a saída está no dia seguinte
    assert previa([425, 1015], 590) == (0, 1)
