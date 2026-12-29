"""As folgas do mês no Ponto Diário (ponto/folgas_do_mes.py): mínimo, a mais e folga trabalhada."""

from datetime import date, timedelta

import pytest

from ponto import folgas_do_mes as fm
from ponto import ponto_diario

DEZ16 = date(2026, 12, 16)
FERIADOS = {date(2026, 12, 25), date(2027, 1, 1)}


def escala(de, ate, folgas=(), **codigos):
    """Segunda a sexta, folga sábado e domingo, feriado de dia de semana FE; 'folgas' são dias a mais
    e 'codigos', outros códigos por dia (d2026_12_19='T')."""
    fora = {date(*map(int, k[1:].split("_"))): c for k, c in codigos.items()}
    dias = {}
    for n in range((ate - de).days + 1):
        d = de + timedelta(days=n)
        cod = "F" if d.weekday() > 4 or d in folgas else "FE" if d in FERIADOS else "T"
        dias[d] = {"cod": fora.get(d, cod)}
    return dias


def do_mes(dias, dia, bateu=(), ate=None):
    [(de, fim)] = fm.meses(dia, dia)
    return fm.conta(dias, set(bateu), de, fim, ate)


def codigos(c):
    return [a["codigo"] for a in fm.alertas(c)]


def test_os_meses_vao_do_primeiro_ao_ultimo_dia_e_dezembro_comeca_no_dia_16():
    assert fm.meses(date(2026, 12, 20), date(2027, 1, 6)) == [(DEZ16, date(2026, 12, 31)), (date(2027, 1, 1), date(2027, 1, 31))]
    assert fm.meses(date(2026, 11, 1), date(2026, 12, 10)) == []


@pytest.mark.parametrize("dia, minimo", [(DEZ16, 5), (date(2027, 1, 5), 9), (date(2027, 2, 5), 8), (date(2027, 4, 5), 9)])
def test_minimo_do_mes(dia, minimo):
    assert do_mes(escala(DEZ16, date(2027, 4, 30)), dia)["minimo"] == minimo


def test_programadas_abaixo_no_minimo_e_acima():
    ano = escala(DEZ16, date(2027, 4, 30))
    marco = do_mes(ano, date(2027, 3, 1))  # 8 sábados e domingos
    assert (marco["programadas"], codigos(marco)) == (8, ["folga_abaixo"])
    assert fm.alertas(marco)[0]["detalhe"] == "Março: 8 folgas na escala; o mínimo é 9. Falta programar 1."
    assert codigos(do_mes(ano, date(2027, 2, 1))) == []
    [acima] = fm.alertas(do_mes(ano, date(2027, 1, 1)))
    assert (acima["codigo"], acima["nivel"]) == ("folga_acima", "info")
    assert acima["detalhe"] == "Janeiro: 10 folgas na escala; o mínimo é 9. É 1 a mais."


def test_vale_o_que_a_escala_programa_seja_feriado_ou_nao():
    natal = date(2026, 12, 25)
    assert do_mes(escala(DEZ16, date(2026, 12, 31)), DEZ16)["programadas"] == 4  # feriado não é folga por si só
    assert do_mes(escala(DEZ16, date(2026, 12, 31), folgas=[natal]), DEZ16)["programadas"] == 5  # programada no feriado, conta


def test_folga_trabalhada_so_alerta_sem_reposicao_no_mes():
    natal, hoje, fim = date(2026, 12, 25), date(2026, 12, 28), date(2026, 12, 31)
    sem = do_mes(escala(DEZ16, fim, folgas=[natal]), DEZ16, bateu=[natal], ate=hoje)
    assert (sem["tiradas"], sem["ate_a_data"], sem["trabalhadas"]) == (4, 5, ["2026-12-25"])
    [a] = fm.alertas(sem)
    assert a["codigo"] == "menos_folga" and "folga de 25/12" in a["detalhe"] and "fica com 4 folgas; o mínimo é 5" in a["detalhe"]
    # a reposição já está programada para um dia que ainda não chegou
    com = do_mes(escala(DEZ16, fim, folgas=[natal, date(2026, 12, 30)]), DEZ16, bateu=[natal], ate=hoje)
    assert (com["tiradas"], com["ate_a_data"], com["programadas"]) == (4, 5, 6)
    assert codigos(com) == ["folga_acima"]


def test_ferias_diminuem_o_minimo_e_dia_em_branco_nao_acusa_falta():
    jan = date(2027, 1, 1)
    ferias = {f"d2027_1_{n}": "FER" for n in range(1, 18)}  # sobram 14 dias
    c = do_mes(escala(jan, date(2027, 1, 31), **ferias), jan)
    assert (c["minimo"], c["programadas"], codigos(c)) == (4, 4, [])
    branco = {f"d2027_1_{n}": "BR" for n in range(10, 32)}
    c = do_mes(escala(jan, date(2027, 1, 31), **branco), jan)
    assert c["incompleta"] and codigos(c) == []


def _ponto(chapa, dia, batidas):
    return {"chapa": chapa, "data": dia, "batidas": batidas, "previsto": [0, 0, 0, 0], "hbase": 0, "htrab": None}


def test_calendario_conta_o_mes_inteiro_mesmo_num_periodo_curto():
    natal, dia30 = date(2026, 12, 25), date(2026, 12, 30)
    dias = {d: {**x, "data": d, "trabalha": x["cod"] == "T", "turno": None, "s": [0, 0, 0, 0], "hb": 0, "reg12": False}
            for d, x in escala(date(2026, 12, 8), date(2026, 12, 31), folgas=[natal]).items()}
    linhas = [_ponto("10", natal, [420, 960]), _ponto("10", date(2026, 12, 28), [420, 960])]
    [p] = ponto_diario.montar_calendario([{"chapa": "10", "nome": "ANA"}], {"10": dias}, linhas, dia30, 2)
    assert len(p["dias"]) == 2
    assert [(c["mes"], c["programadas"], c["trabalhadas"]) for c in p["folgas"]] == [("2026-12", 5, ["2026-12-25"])]
    assert [a["codigo"] for a in p["alertas_folga"]] == ["menos_folga"]
    do_dia = ponto_diario.alertas_de_folga(linhas, {"10": dias}, date(2026, 12, 28))
    assert [a["codigo"] for a in do_dia["10"]] == ["menos_folga"]
    assert ponto_diario.alertas_de_folga(linhas, {"10": dias}, date(2026, 12, 24))["10"] == []  # antes do dia trabalhado


def test_reposicao_marcada_no_mes_seguinte_tira_o_alerta_mas_folga_trocada_nao():
    natal, hoje = date(2026, 12, 25), date(2026, 12, 28)
    dias = escala(DEZ16, date(2027, 1, 31), folgas=[natal])
    for d, x in dias.items():
        x.update(base="F" if d.weekday() > 4 else "T", trabalha=x["cod"] == "T")
    assert do_mes(dias, DEZ16, [natal], hoje)["deve"] == 1  # as folgas que o ciclo já dava não são reposição
    dias[date(2027, 1, 5)]["cod"] = "FC"
    c = do_mes(dias, DEZ16, [natal], hoje)
    assert (c["deve"], c["repostas"], codigos(c)) == (0, 1, [])
    dias[date(2027, 1, 9)].update(cod="T", trabalha=True)  # a do sábado só mudou de dia
    assert codigos(do_mes(dias, DEZ16, [natal], hoje)) == ["menos_folga"]


def test_plantao_arredonda_para_baixo_so_no_mes_incompleto():
    dias = escala(DEZ16, date(2027, 1, 31))
    for x in dias.values():
        x["gira"] = True
    assert [do_mes(dias, d)["minimo"] for d in (DEZ16, date(2027, 1, 1))] == [4, 9]


def test_escala_diz_a_base_do_dia_e_quem_tem_folga_que_gira():
    from jornada import escala_prevista as ep
    ciclos = ep.ciclos_da_escala([])
    gira = {c: ep.dia_previsto({"ciclo": c}, ciclos[c], DEZ16)["gira"] for c in ("5x2-SD", "12x36", "PL8-2x1", "PL16-4x2")}
    assert gira == {"5x2-SD": False, "12x36": False, "PL8-2x1": True, "PL16-4x2": True}
    marcado = ep.dia_previsto({"ciclo": "5x2-SD"}, ciclos["5x2-SD"], DEZ16, {"2026-12-16": {"c": "FC"}})
    assert (marcado["cod"], marcado["base"]) == ("FC", "T")
