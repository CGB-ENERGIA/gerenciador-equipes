"""Saída depois da meia-noite e acionamentos: de que dia são e como entram na HE."""

from datetime import date

import pytest

from he import acionamentos
from ponto import ponto_regras as regras

PREVISTO = [480, 720, 840, 1080]  # 08:00 12:00 14:00 18:00


def H(h, m=0):
    return h * 60 + m


def linha(dia, batidas, ht, origem="tratado", hb=480, s=PREVISTO):
    return {"chapa": "10", "data": date(2026, 12, dia), "batidas": batidas, "previsto": s, "htrab": ht, "hbase": hb, "origem": origem}


def refeitos(*linhas):
    return {x["d"][-2:]: x for x in acionamentos.refazer(linhas, {})}


@pytest.mark.parametrize("origem", ["tratado", "bruto"])
def test_saida_depois_da_meia_noite_e_da_vespera(origem):
    # o tratado corta em meia-noite: 07:45-24:00 menos 2h de almoço, e 1h12 no dia seguinte
    r = refeitos(linha(1, [H(7, 45)], 855 if origem == "tratado" else None, origem),
                 linha(2, [H(1, 12)], 72 if origem == "tratado" else None, origem))
    assert r["01"]["p"] == [H(7, 45), H(1, 12)] and r["01"]["ht"] == 927
    assert (r["01"]["e"], r["01"]["a"], r["01"]["z"]) == (15, 0, 432)  # saída 7h12 depois das 18:00
    assert r["02"]["p"] == [] and not r["02"]["ht"] and "e" not in r["02"]


def test_acionamento_depois_da_jornada_conta_na_vespera():
    r = refeitos(linha(1, [H(7, 45), H(18), H(23, 33)], 615 - 120 + 27), linha(2, [H(1, 12), H(8), H(12), H(14), H(18)], 480 + 72))
    assert r["01"]["ht"] == 615 - 120 + 99
    assert (r["01"]["e"], r["01"]["a"], r["01"]["z"], r["01"]["l"]) == (15, 0, 99, None)
    # o dia seguinte volta a ser uma jornada normal
    assert (r["02"]["p"], r["02"]["ht"]) == ([H(8), H(12), H(14), H(18)], 480)
    assert (r["02"]["e"], r["02"]["a"], r["02"]["z"]) == (0, 0, 0)


def test_acionamento_antes_da_jornada_conta_no_proprio_dia():
    r = refeitos(linha(1, [H(7, 45), H(18)], 495), linha(2, [H(1, 12), H(3, 13), H(8), H(12), H(13), H(18)], 121 + 540))
    assert "01" not in r  # a véspera estava em par: não muda
    assert r["02"]["ht"] == 661 and (r["02"]["e"], r["02"]["a"], r["02"]["z"], r["02"]["l"]) == (121, 60, 0, 60)


def test_relogio_desconta_o_almoco_nao_batido_no_dia_de_acionamento():
    r = refeitos(linha(1, [H(8), H(18), H(20), H(21)], 660, "bruto"))
    assert r["01"]["ht"] == 540 and (r["01"]["e"], r["01"]["a"], r["01"]["z"]) == (0, 0, 60)


def test_almoco_em_outro_horario_nao_e_descontado_de_novo():
    assert regras.almoco_nao_batido([H(7, 30), H(13, 30), H(14, 30), H(18)], PREVISTO) == 0
    assert regras.almoco_nao_batido([H(8), H(19), H(19, 27), H(21)], PREVISTO) == 120


def test_turno_da_noite_sai_de_manha():
    noite = [0, 0, 0, 0]
    r = refeitos(linha(1, [H(19)], 300, s=noite, hb=0), linha(2, [H(7)], 420, s=noite, hb=0))
    assert r["01"]["p"] == [H(19), H(7)] and r["01"]["ht"] == 720 and r["02"]["p"] == []
    # faltou uma batida na véspera e o dia seguinte é normal: nada muda de dia
    assert refeitos(linha(1, [H(7), H(12), H(18)], 300), linha(2, [H(7), H(12), H(14), H(18)], 540)) == {}
    assert refeitos(linha(1, [H(18)], 300), linha(2, [H(7), H(12), H(14), H(18)], 540)) == {}


def test_dia_comum_nao_e_refeito():
    assert refeitos(linha(1, [H(8), H(12), H(13), H(18)], 540), linha(2, [H(8), H(18)], 480)) == {}


def test_ponto_diario_soma_o_pedaco_depois_da_meia_noite():
    dia = lambda n, p, ht: {"data": date(2026, 12, n), "p": p, "s": PREVISTO, "hb": 480, "ht": ht}  # noqa: E731
    a, b = regras.ajustar_viradas([dia(1, [H(7, 45)], 855), dia(2, [H(1, 12), H(8), H(18)], 552)])
    assert (a["ht"], b["ht"]) == (927, 480)
    # horas que não cabem nas batidas: vale a conta delas
    _, b = regras.ajustar_viradas([dia(1, [H(14)], 600), dia(2, [H(3), H(13, 41), H(20, 10)], 389)])
    assert b["ht"] == 389
    # quando o tratado já contou a saída, não soma de novo
    a, _ = regras.ajustar_viradas([dia(1, [H(7, 16), H(12, 32), H(13, 4)], 1212), dia(2, [H(4)], 240)])
    assert a["ht"] == 1212
