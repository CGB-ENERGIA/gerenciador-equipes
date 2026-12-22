"""Ponto bruto (AFD): leitura do arquivo, turnos que viram a noite, dias provisórios e as rotas.
O arquivo de exemplo é inventado; o AFD real nunca entra no repositório."""

from datetime import datetime

import pytest

import he_bruto as bruto
import horas_extras
from tests.test_regras_acesso_jornada import ADMIN, SUP_BACABAL, sessao  # noqa: F401
from tests.test_rotas_jornada import banco, cliente  # noqa: F401
from tests.test_horas_extras import consultas  # noqa: F401


def _quando(texto):
    return texto + ":00-0300"


def marcacao(nsr, cpf, marcada, gravada=None, coletor="01", online="1"):
    return f"{nsr:09d}7{_quando(gravada or marcada)}0{cpf}{_quando(marcada)}{coletor}{online}{'a' * 64}"


def empregado(nsr, cpf, nome, op="I"):
    return f"{nsr:09d}5{_quando('2026-01-01T08:00')}{op}0{cpf}{nome:<52}{'0' * 4}{'b' * 64}"


CABECALHO = "000000000" + "1" + " " * 240 + "2026-11-16" + "2026-12-15" + "2026-12-21T17:10:00-0300"


def arquivo(*linhas):
    return "\r\n".join([CABECALHO, *linhas, "999999999"]) + "\r\n"


def dt(texto):
    return datetime.fromisoformat(texto)


def test_le_marcacoes_e_funcionarios_e_tira_o_zero_do_cpf():
    r = bruto.ler_afd(arquivo(
        empregado(2, "11122233344", "ANA SOUZA"),
        marcacao(3, "11122233344", "2026-12-14T07:00"),
        marcacao(4, "11122233344", "2026-12-14T17:00", "2026-12-14T17:01", coletor="02", online="0"),
    ))
    assert r["periodo"] == ("2026-11-16", "2026-12-15")
    assert r["funcionarios"] == {"11122233344": "ANA SOUZA"}
    assert [m["m"] for m in r["marcacoes"]] == ["2026-12-14T07:00", "2026-12-14T17:00"]
    assert r["marcacoes"][1]["c"] == "02" and r["marcacoes"][1]["o"] is False
    assert r["invalidas"] == 0


def test_linha_com_data_ruim_e_contada_e_ignorada():
    r = bruto.ler_afd(arquivo(marcacao(3, "11122233344", "2026-13-14T07:00")))
    assert r["marcacoes"] == [] and r["invalidas"] == 1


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
