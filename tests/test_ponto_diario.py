"""Ponto Diário: regras da CLT sobre as batidas e a montagem da resposta."""

from datetime import date, timedelta

import ponto_diario
import ponto_regras as regras

H = lambda h, m=0: h * 60 + m  # noqa: E731
INICIO = date(2026, 12, 1)


def dia(n, p, s=(0, 0, 0, 0), hb=480, ht=None):
    return {"data": INICIO + timedelta(days=n), "p": list(p), "s": list(s), "hb": hb, "ht": ht}


def codigos(dias, quando=0):
    return [a["codigo"] for a in regras.analisar(dias)[INICIO + timedelta(days=quando)]]


def test_dia_normal_sem_alerta():
    assert codigos([dia(0, [H(7), H(11), H(12), H(16)], (H(7), H(11), H(12), H(16)))]) == []


def test_tolerancia_de_cinco_minutos_nao_alerta_mas_dez_alerta():
    previsto = (H(7), H(11), H(12), H(16))
    assert codigos([dia(0, [H(7, 5), H(11), H(12), H(16)], previsto)]) == []
    assert codigos([dia(0, [H(7, 12), H(11), H(12), H(16)], previsto)]) == ["desvio"]


def test_batida_impar_e_dia_previsto_sem_batida():
    assert "batida_impar" in codigos([dia(0, [H(7), H(11), H(12)])])
    assert codigos([dia(0, [], (H(7), 0, 0, H(16)))]) == ["sem_batida"]
    assert codigos([dia(0, [], hb=0)]) == []  # folga: sem batida é o esperado


def test_jornada_acima_de_dez_horas_e_extras_acima_de_duas():
    alertas = codigos([dia(0, [H(6), H(11), H(12), H(19)])])  # 12h trabalhadas
    assert "jornada_longa" in alertas and "extra_acima" in alertas
    assert "jornada_longa" not in codigos([dia(0, [H(7), H(11), H(12), H(17)])])  # 9h


def test_intervalo_minimo_de_uma_hora_acima_de_seis_horas():
    assert "intervalo_curto" in codigos([dia(0, [H(7), H(11), H(11, 30), H(16)])])
    assert "sem_intervalo" in codigos([dia(0, [H(7), H(16)])])
    # duas batidas com a hora de almoço já descontada pelo relógio: não é falta de intervalo
    assert "sem_intervalo" not in codigos([dia(0, [H(7), H(17)], ht=H(9))])
    assert "jornada_longa" not in codigos([dia(0, [H(7), H(17)], ht=H(9))])
    # entre 4h e 6h o mínimo é de 15 minutos
    assert codigos([dia(0, [H(7), H(10), H(10, 20), H(12)], hb=300)]) == []
    assert "intervalo_curto" in codigos([dia(0, [H(7), H(10), H(10, 5), H(12)], hb=300)])


def test_interjornada_de_onze_horas():
    seguidos = [dia(0, [H(14), H(18), H(19), H(23, 30)]), dia(1, [H(7), H(11), H(12), H(16)])]
    assert "interjornada" in codigos(seguidos, 1)  # 7h30 entre as jornadas
    folga = [dia(0, [H(7), H(11), H(12), H(16)]), dia(1, [H(7), H(11), H(12), H(16)])]
    assert "interjornada" not in codigos(folga, 1)  # 15h


def test_madrugada_pertence_a_jornada_da_vespera():
    noite = [dia(0, [H(22)]), dia(1, [H(5, 30), H(22)], hb=480)]
    ajustados = regras.ajustar_viradas(noite)
    assert ajustados[0]["p"] == [H(22), H(5, 30) + 1440]
    assert ajustados[1]["p"] == [H(22)]
    assert regras.trabalhado(ajustados[0]["p"]) == H(7, 30)


def test_mais_de_seis_dias_seguidos():
    semana = [dia(n, [H(7), H(11), H(12), H(16)]) for n in range(7)]
    assert "dias_seguidos" not in codigos(semana, 5)
    assert "dias_seguidos" in codigos(semana, 6)
    # uma folga no meio zera a conta
    com_folga = [dia(n, [] if n == 3 else [H(7), H(11), H(12), H(16)], hb=0 if n == 3 else 480) for n in range(7)]
    assert all("dias_seguidos" not in codigos(com_folga, n) for n in range(7))


def test_sugere_folga_depois_de_seis_dias_e_entrada_depois_de_noite_longa():
    semana = [dia(n, [H(7), H(11), H(12), H(16)], (H(7), 0, 0, H(16))) for n in range(6)]
    folga = [s for s in regras.sugestoes(semana) if s["tipo"] == "folga"]
    assert folga and folga[0]["data"] == (INICIO + timedelta(days=6)).isoformat()
    assert "Art. 67" in folga[0]["motivo"]

    tarde = [dia(0, [H(14), H(18), H(19), H(23, 30)], (H(7), 0, 0, H(16)))]
    entrada = [s for s in regras.sugestoes(tarde) if s["tipo"] == "entrada"]
    assert entrada and "10:30" in entrada[0]["texto"]  # 23:30 + 11h
    assert regras.sugestoes([dia(0, [H(7), H(11), H(12), H(16)], (H(7), 0, 0, H(16)))]) == []


def test_montar_devolve_so_quem_tem_batida_no_dia():
    pessoas = [
        {"chapa": "0010", "nome": "ANA", "funcao": "ELETRICISTA", "base": "BACABAL", "setor": "",
         "coordenador": "", "supervisor": "SUP", "equipe": "E1"},
        {"chapa": "0020", "nome": "BIA", "funcao": "ELETRICISTA", "base": "BACABAL", "setor": "",
         "coordenador": "", "supervisor": "SUP", "equipe": "E1"},
    ]
    linhas = [
        {"chapa": "10", "data": INICIO, "batidas": [H(6), H(11), H(12), H(19)], "previsto": [H(7), 0, 0, H(16)], "hbase": 480, "htrab": 0},
        {"chapa": "10", "data": INICIO - timedelta(days=1), "batidas": [H(7), H(11), H(12), H(16)], "previsto": [H(7), 0, 0, H(16)], "hbase": 480, "htrab": 0},
    ]
    saida, resumo = ponto_diario.montar(pessoas, linhas, INICIO)
    # quem está de férias não tem falta por não bater o ponto
    vazio = [{"chapa": "10", "data": INICIO, "batidas": [], "previsto": [H(7), 0, 0, H(16)], "hbase": 480, "htrab": None}]
    assert "sem_batida" in ponto_diario.montar(pessoas[:1], vazio, INICIO)[1]
    ferias, resumo_ferias = ponto_diario.montar(pessoas[:1], vazio, INICIO, ausentes={"10": "FER"})
    assert "sem_batida" not in resumo_ferias and ferias[0]["ausencia"] == "FER"
    assert [x["chapa"] for x in saida] == ["0010"]  # chapa sem zeros no ponto, com zeros no cadastro
    ana = saida[0]
    assert ana["trabalhado"] == H(12) and ana["saldo"] == H(4)
    assert {"jornada_longa", "extra_acima", "desvio"} <= set(resumo)
    assert len(ana["historico"]) == 2
