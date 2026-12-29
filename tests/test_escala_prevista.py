"""O previsto da Escala do mês em Python: os mesmos casos que a tela calcula."""

from datetime import date, timedelta

from jornada import escala_prevista as escala
from ponto import ponto_regras as regras

CICLOS = escala.ciclos_da_escala([])
SEG = date(2026, 12, 14)  # âncora dos ciclos: uma segunda-feira


def emp(**campos):
    return {"ciclo": "5x2-SD", "off": 0, "h1": "07:00", "h2": "11:00", "h3": "12:00", "h4": "16:00",
            "base": "Bacabal", **campos}


def prever(e, dia, **extra):
    return escala.dia_previsto(e, CICLOS.get(e["ciclo"]), dia, **extra)


def test_segunda_a_sexta_trabalha_e_fim_de_semana_repousa():
    semana = [prever(emp(), SEG + timedelta(days=n)) for n in range(7)]
    assert [d["cod"] for d in semana] == ["T"] * 5 + ["F", "F"]
    assert semana[0]["s"] == [420, 660, 720, 960] and semana[0]["hb"] == 480
    assert semana[5]["s"] == [0, 0, 0, 0] and semana[5]["hb"] == 0


def test_deslocamento_do_ciclo_e_sexta_mais_cedo():
    assert prever(emp(off=1), SEG)["cod"] == "T"  # off 1: o dia 0 cai na terça do ciclo
    assert prever(emp(off=5), SEG)["cod"] == "F"
    sexta = prever(emp(hsx="15:00"), SEG + timedelta(days=4))
    assert sexta["s"][3] == 900 and sexta["hb"] == 420


def test_plantao_16h_manha_tarde_e_folga():
    e = emp(ciclo="PL16-4x2")
    seis = [prever(e, SEG + timedelta(days=n)) for n in range(6)]
    assert [(d["cod"], d["turno"]) for d in seis] == [("T", "A"), ("T", "A"), ("T", "B"), ("T", "B"), ("F", None), ("F", None)]
    assert seis[0]["s"] == [420, 0, 0, 900] and seis[2]["s"] == [900, 0, 0, 1380]
    assert seis[0]["hb"] == 480


def test_folga_baixada_vale_como_folga():
    d = prever(emp(ciclo="PL16-4x2"), SEG, ajustes={SEG.isoformat(): {"c": "FB"}})
    assert d["cod"] == "FB" and d["trabalha"] is False and d["hb"] == 0 and d["s"] == [0, 0, 0, 0]


def test_ajuste_de_dia_troca_o_codigo_e_o_turno():
    e = emp(ciclo="PL16-4x2")
    folga = prever(e, SEG, ajustes={SEG.isoformat(): {"c": "F"}})
    assert folga["cod"] == "F" and not folga["trabalha"]
    tarde = prever(e, SEG, ajustes={SEG.isoformat(): {"c": "T", "tu": "B"}})
    assert tarde["turno"] == "B" and tarde["s"][0] == 900


def test_sobreaviso_trabalhado_so_sinaliza_o_dia():
    dia, e = date(2026, 12, 21), emp()
    normal = prever(e, dia)
    marcado = prever(e, dia, ajustes={"2026-12-21": {"st": True}})
    assert normal["trabalha"] and not normal["sobreaviso"] and marcado["sobreaviso"]
    assert {**marcado, "sobreaviso": False} == normal  # conta como um dia normal de trabalho
    assert not prever(e, dia, ajustes={"2026-12-21": {"c": "F", "st": True}})["sobreaviso"]


def test_ferias_feriado_e_desligamento():
    e = emp()
    assert prever(e, SEG, ausencias=[{"inicio": "2026-12-10", "fim": "2026-12-20", "tipo": "FER"}])["cod"] == "FER"
    assert prever(e, SEG, feriados={("2026-12-14", "Todas")})["cod"] == "FE"  # ciclo comum: feriado não trabalha
    assert prever(emp(ciclo="PL8-2x1"), SEG, feriados={("2026-12-14", "Todas")})["cod"] == "TF"  # ferT: trabalha
    assert prever(emp(saida="2026-12-13"), SEG)["cod"] == "DES"
    assert prever(emp(ciclo="inexistente"), SEG)["trabalha"] is False


def test_jornada_que_vira_a_noite():
    noite = emp(ciclo="12x36", h1="19:00", h2="07:00", h3="07:00", h4="07:00")
    d = prever(noite, SEG)
    assert d["s"][0] == 1140 and d["s"][1] > 1140 and d["trabalha"]


def test_alertas_da_escala_planejada():
    # tarde (15-23) e, no dia seguinte, manhã (07-15): 8h de descanso
    e = emp(ciclo="PL16-6S")
    ciclo = CICLOS["PL16-6S"]
    dias = escala.periodo(e, CICLOS, SEG, SEG + timedelta(days=40))
    achados = regras.analisar_escala(dias)
    codigos = {c for lista in achados.values() for c in (a["codigo"] for a in lista)}
    assert "interjornada" not in codigos  # o ciclo de 6 semanas evita tarde -> manhã
    assert ciclo["p"].count("A") and ciclo["p"].count("B")

    ruim = [
        {"data": SEG, "s": [900, 0, 0, 1380], "hb": 480},
        {"data": SEG + timedelta(days=1), "s": [420, 0, 0, 900], "hb": 480},
    ]
    assert [a["codigo"] for a in regras.analisar_escala(ruim)[SEG + timedelta(days=1)]] == ["interjornada"]

    sete = [{"data": SEG + timedelta(days=n), "s": [420, 660, 720, 960], "hb": 480} for n in range(7)]
    assert [a["codigo"] for a in regras.analisar_escala(sete)[SEG + timedelta(days=6)]] == ["dias_seguidos"]


def test_folguista_com_horario_do_quadro_escolhido_no_dia():
    e = emp(ciclo="PL16-4x2")
    seg = {SEG.isoformat(): {"c": "T", "hq": "gstc_8h", "h": ["08:00", "12:00", "14:00", "18:00"]}}
    d = prever(e, SEG, ajustes=seg)
    assert d["s"] == [480, 720, 840, 1080] and d["hb"] == 480
    tarde = {SEG.isoformat(): {"c": "T", "hq": "gstc_16h", "tu": "B", "h": ["15:00", "23:00"]}}
    d = prever(e, SEG, ajustes=tarde)
    assert d["s"] == [900, 0, 0, 1380] and d["turno"] == "B"


def test_turno_fixo_do_12x36():
    vigia = emp(ciclo="12x36", h1="07:00", h2="19:00", h3="19:00", h4="19:00", tA=["07:00", "19:00"], tB=["19:00", "07:00"])
    sem_turno = prever(vigia, SEG)
    assert sem_turno["s"][0] == 420 and sem_turno["s"][3] == 1140 and sem_turno["hb"] == 720
    dia, noite = prever({**vigia, "tu": "A"}, SEG), prever({**vigia, "tu": "B"}, SEG)
    assert dia["s"] == [420, 0, 0, 1140] and dia["hb"] == 720 and dia["turno"] == "A"
    assert noite["s"] == [1140, 0, 0, 1860] and noite["hb"] == 720 and noite["turno"] == "B"
    assert prever({**vigia, "tu": "B"}, SEG + timedelta(days=1))["cod"] == "F"
    # o turno marcado no dia vence; T sem turno segue o da pessoa; fora do 12x36 não vale
    assert prever({**vigia, "tu": "A"}, SEG, ajustes={SEG.isoformat(): {"c": "T", "tu": "B"}})["s"][0] == 1140
    assert prever({**vigia, "tu": "B"}, SEG + timedelta(days=1), ajustes={"2026-12-15": {"c": "T"}})["s"][0] == 1140
    assert prever({**vigia, "tu": "B", "ciclo": "5x2-SD"}, SEG)["s"][0] == 420


def test_escala_que_muda_a_partir_de_uma_data():
    """'hist' guarda como era; 'exc' são os dias que estavam em branco e já seguem a nova (noDia da tela)."""
    velha = {k: emp().get(k) for k in escala.CAMPOS_HIST}
    e = emp(ciclo="PL16-4x2", h1="09:00", hist=[{"ate": "2027-01-31", "st": velha, "exc": ["2027-01-20"]}])
    dias = {d["data"]: d for d in escala.periodo(e, CICLOS, date(2026, 12, 14), date(2027, 2, 28))}
    antes = {d["data"]: d for d in escala.periodo(emp(), CICLOS, date(2026, 12, 14), date(2027, 2, 28))}
    depois = {d["data"]: d for d in escala.periodo(emp(ciclo="PL16-4x2", h1="09:00"), CICLOS, date(2026, 12, 14), date(2027, 2, 28))}
    for dia, d in dias.items():
        esperado = depois if dia >= date(2027, 2, 1) or dia == date(2027, 1, 20) else antes
        assert d == esperado[dia], dia
