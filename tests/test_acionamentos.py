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


def test_saida_da_madrugada_repetida_no_tratado_conta_uma_vez():
    # o relógio fechou a véspera às 02:44; o tratado traz a mesma batida no dia seguinte
    vespera = {**linha(1, [H(7, 5), H(2, 44)], 1179), "origem": "bruto"}
    so_ela = refeitos(vespera, linha(2, [H(2, 44)], 0, s=[0, 0, 0, 0], hb=0))
    assert so_ela["02"]["p"] == [] and not so_ela["02"]["ht"] and "01" not in so_ela
    # com a jornada do dia seguinte: sobram só as batidas dela
    r = refeitos(vespera, linha(2, [H(2, 44), H(8), H(17)], 316))
    assert r["02"]["p"] == [H(8), H(17)] and r["02"]["ht"] == 420
    # hora diferente não é a mesma batida
    assert "02" not in refeitos(vespera, linha(2, [H(8), H(17)], 480))


def test_tratado_sem_horas_apuradas_desconta_o_almoco_previsto_nao_batido():
    r = refeitos(linha(1, [H(6, 54)], 0), linha(2, [H(2, 59)], 0))
    assert r["01"]["p"] == [H(6, 54), H(2, 59)] and r["01"]["ht"] == 1205 - 120
    # quem bateu o almoço fica com o intervalo que fez
    r = refeitos(linha(1, [H(7), H(12), H(13)], 0), linha(2, [H(2)], 0))
    assert r["01"]["ht"] == 300 + 780


def test_batida_da_manha_repetida_e_saida_da_noite_ou_entrada_do_dia():
    bruto = lambda dia, *p: linha(dia, list(p), None, "bruto")  # noqa: E731
    noite = refeitos(bruto(1, H(22, 52), H(6, 49)), linha(2, [H(6, 49)], 0))
    assert noite["02"]["p"] == [] and "01" not in noite
    # o tratado fechou o dia a partir dela: é entrada, e na véspera falta uma batida
    dia = refeitos(bruto(1, H(19, 24), H(6, 54)), linha(2, [H(6, 54), H(18, 38)], 584), linha(3, [H(6, 54), H(13, 31)], 397))
    assert dia["01"]["p"] == [H(19, 24)] and not dia["01"]["ht"] and "02" not in dia
    # turno da noite seguido de outro que também vira: 23:08-07:00 e 14:49-03:11
    r = refeitos(bruto(1, H(23, 8), H(7)), linha(2, [H(7), H(14, 49)], 469), linha(3, [H(3, 11)], 0))
    assert (r["02"]["p"], r["02"]["ht"], r["03"]["p"]) == ([H(14, 49), H(3, 11)], 742 - 120, [])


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


def test_noites_emendadas_valem_pela_prova_do_ultimo_dia():
    tarde, livre = [H(13), H(17), H(19), H(23)], [0, 0, 0, 0]
    # prova pelas horas: o tratado conta o dia 2 das 19:39 às 24:00, e o dia 3 desde as 00:00
    horas = [linha(1, [H(12, 46)], 0, s=tarde), linha(2, [H(9, 2), H(19, 39)], 261, s=tarde), linha(3, [H(7, 57)], 477, s=livre, hb=0)]
    r = refeitos(*horas)
    assert (r["01"]["p"], r["01"]["ht"]) == ([H(12, 46), H(9, 2)], H(18, 16))
    assert (r["02"]["p"], r["02"]["ht"]) == ([H(19, 39), H(7, 57)], H(10, 18))
    assert r["03"]["p"] == [] and not r["03"]["ht"]
    # prova pela batida: 01:47 é uma saída, e a entrada dela só pode ser a das 18:27
    batida = [linha(1, [H(12, 53)], 0, s=tarde), linha(2, [H(8, 59), H(19, 50)], 0, s=tarde),
              linha(3, [H(7, 50), H(18, 27)], 637, s=tarde), linha(4, [H(1, 47), H(12, 50), H(23)], 490, s=tarde)]
    r = refeitos(*batida)
    assert [r[f"0{n}"]["p"] for n in (1, 2, 3, 4)] == [
        [H(12, 53), H(8, 59)], [H(19, 50), H(7, 50)], [H(18, 27), H(1, 47)], [H(12, 50), H(23)]]
    assert [r[f"0{n}"]["ht"] for n in (2, 4)] == [H(10), 490]


def test_batida_esquecida_nao_vira_noite_emendada():
    # sem saída no dia 1 e com uma batida só no dia 3, mas nada prova que virou a noite
    dias = [linha(1, [H(12, 46)], 0), linha(2, [H(9, 2), H(19, 39)], 517), linha(3, [H(7, 57)], 0)]
    assert refeitos(*dias) == {}
    # dias normais, com a saída esquecida em um deles
    assert refeitos(linha(1, [H(8)], 0), linha(2, [H(8), H(18)], 480), linha(3, [H(8), H(18)], 480)) == {}


VIGIA = [H(19), H(22), H(23), 0]  # a planilha reparte 19h às 7h: 4h até a meia-noite e 7h no dia seguinte
RESTO = [0, H(7), 0, 0]


@pytest.mark.parametrize("s1, s2", [(VIGIA, RESTO), ([0, 0, 0, 0], [0, 0, 0, 0])])
def test_noite_do_vigia_e_comparada_com_a_jornada_dos_dois_dias(s1, s2):
    r = refeitos(linha(1, [H(18, 49)], 251, hb=240, s=s1), linha(2, [H(7, 10)], 430, hb=420, s=s2))
    assert (r["01"]["ht"], r["01"]["hb"]) == (681, 660)
    assert r["01"]["e"] + r["01"]["a"] + r["01"]["z"] == 21
    assert (r["02"]["p"], r["02"]["hb"]) == ([], 0)  # a jornada saiu daqui: não é falta


def test_noite_do_vigia_lida_do_relogio_tambem_junta_a_jornada():
    r = refeitos(linha(1, [H(19), H(7)], 720, "bruto", hb=240, s=VIGIA), linha(2, [], 0, hb=420, s=RESTO))
    assert (r["01"]["hb"], r["02"]["hb"]) == (660, 0)


def test_noite_de_domingo_junta_a_jornada_da_segunda():
    # a segunda traz o horário da semana (19h), mas as 7h dela são as da madrugada
    r = refeitos(linha(6, [H(18, 55)], 245, hb=240, s=[0, 0, 0, 0]), linha(7, [H(7, 5)], 425, hb=420, s=VIGIA))
    assert (r["06"]["ht"], r["06"]["hb"], r["07"]["hb"]) == (670, 660, 0)


def test_jornada_de_outro_dia_nao_e_somada():
    vazio = [0, 0, 0, 0]
    # dois dias de trabalho sem horário preenchido (7h45 cada): faltou no segundo
    r = refeitos(linha(1, [H(15)], 540, hb=465, s=vazio), linha(2, [H(1)], 60, hb=465, s=vazio))
    assert "hb" not in r["01"] and "hb" not in r["02"]
    # o dia seguinte tem horário próprio
    r = refeitos(linha(1, [H(19)], 300, hb=240, s=VIGIA), linha(2, [H(7)], 420, hb=420, s=[H(8), H(12), H(13), H(16)]))
    assert "hb" not in r["01"] and "hb" not in r["02"]
    # com a Escala, a noite inteira já está no primeiro dia
    noite = {"s0": H(19), "s1": 0, "s2": 0, "s3": H(31), "hb": 720}
    linhas = [linha(17, [H(19)], 300, hb=240, s=VIGIA), linha(18, [H(7)], 420, hb=420, s=RESTO)]
    folga = {"s0": 0, "s1": 0, "s2": 0, "s3": 0, "hb": 0}
    r = acionamentos.refazer(linhas, {("10", "2026-12-17"): noite, ("10", "2026-12-18"): folga})
    assert all("hb" not in x for x in r)


def test_ponto_diario_nao_acusa_a_noite_do_vigia():
    from ponto import ponto_diario
    dias = [ponto_diario._dia_do_ponto(x, None) for x in (
        linha(1, [H(19)], 300, hb=240, s=VIGIA), linha(2, [H(7)], 420, hb=420, s=RESTO))]
    achados = regras.analisar(dias)
    assert "sem_batida" not in {a["codigo"] for a in achados[date(2026, 12, 2)]}
    assert [d["hb"] for d in regras.ajustar_viradas(dias)] == [660, 0]
    assert [d["hb"] for d in dias] == [240, 420]  # os dias recebidos não mudam
