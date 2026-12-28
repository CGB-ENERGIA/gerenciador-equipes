"""Ponto Diário: regras da CLT sobre as batidas e a montagem da resposta."""

from collections import Counter
from datetime import date, timedelta

import pytest

from ponto import ponto_diario
from ponto import ponto_regras as regras

H = lambda h, m=0: h * 60 + m  # noqa: E731
INICIO = date(2026, 12, 1)


def dia(n, p, s=(0, 0, 0, 0), hb=480, ht=None):
    return {"data": INICIO + timedelta(days=n), "p": list(p), "s": list(s), "hb": hb, "ht": ht}


def codigos(dias, quando=0):
    return [a["codigo"] for a in regras.analisar(dias)[INICIO + timedelta(days=quando)]]


def test_dia_normal_sem_alerta():
    assert codigos([dia(0, [H(7), H(11), H(12), H(16)], (H(7), H(11), H(12), H(16)))]) == []


def test_fora_do_horario_previsto_tolera_dez_minutos_para_mais_e_para_menos():
    previsto = (H(7), H(11), H(12), H(16))
    for entrada in (H(6, 50), H(7, 10), H(7)):  # 10 min cedo, 10 min tarde, no horário
        assert codigos([dia(0, [entrada, H(11), H(12), H(16)], previsto)]) == []
    for entrada in (H(6, 49), H(7, 11)):  # 11 min: já alerta
        assert codigos([dia(0, [entrada, H(11), H(12), H(16)], previsto)]) == ["desvio"]
    assert codigos([dia(0, [H(7), H(11), H(12), H(16, 10)], previsto)]) == []  # a saída também
    assert codigos([dia(0, [H(7), H(11), H(12), H(16, 11)], previsto)]) == ["desvio"]
    # cada batida tem os seus 10 minutos: 8 + 8 não somam um alerta
    assert codigos([dia(0, [H(7, 8), H(11), H(12), H(16, 8)], previsto)]) == []


def test_almoco_de_duas_horas_tolera_dez_minutos():
    previsto = (H(7), H(12), H(14), H(17))
    assert codigos([dia(0, [H(7), H(12), H(13, 50), H(17)], previsto)]) == []
    assert codigos([dia(0, [H(7), H(12), H(13, 49), H(17)], previsto)]) == ["almoco_curto"]
    # quem tem 1h de almoço previsto não entra nesta regra
    um = (H(7), H(11), H(12), H(16))
    assert codigos([dia(0, [H(7), H(11), H(12), H(16)], um)]) == []


def test_batida_impar_e_dia_previsto_sem_batida():
    assert "batida_impar" in codigos([dia(0, [H(7), H(11), H(12)])])
    assert codigos([dia(0, [], (H(7), 0, 0, H(16)))]) == ["sem_batida"]
    assert codigos([dia(0, [], hb=0)]) == []  # folga: sem batida é o esperado


def test_art_59_da_um_alerta_so_por_dia():
    def art59(d):
        return [a["detalhe"] for a in regras.analisar([d])[d["data"]] if a["codigo"] == "jornada_longa"]
    [os_dois] = art59(dia(0, [H(6), H(11), H(12), H(19)]))  # 12h trabalhadas, base 8h
    assert "12h00 trabalhadas" in os_dois and "4h00 além" in os_dois
    [so_extras] = art59(dia(0, [H(7), H(11), H(12), H(17)], hb=H(6)))  # 9h com base de 6h
    assert "3h00 além" in so_extras and "trabalhadas" not in so_extras
    [so_jornada] = art59(dia(0, [H(6), H(11), H(12), H(18)], hb=0))  # 11h numa folga
    assert "11h00 trabalhadas" in so_jornada and "além" not in so_jornada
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
    assert {"jornada_longa", "desvio"} <= set(resumo)
    assert len(ana["historico"]) == 2


def test_sugestao_usa_o_previsto_do_dia_seguinte():
    tarde = [dia(0, [H(15), H(19), H(20), H(23)], (H(15), 0, 0, H(23)), hb=420)]
    amanha_manha = {"s": [H(7), 0, 0, H(15)], "hb": 420}
    amanha_tarde = {"s": [H(15), 0, 0, H(23)], "hb": 420}
    folga = {"s": [0, 0, 0, 0], "hb": 0}
    assert [s["tipo"] for s in regras.sugestoes(tarde, proximo=amanha_manha)] == ["entrada"]
    assert "10:00" in regras.sugestoes(tarde, proximo=amanha_manha)[0]["texto"]  # 23:00 + 11h
    assert regras.sugestoes(tarde, proximo=amanha_tarde) == []  # 16h de descanso
    assert regras.sugestoes(tarde, proximo=folga) == []


def test_cenarios_simulados_batem_com_o_esperado():
    from ponto import ponto_simulado as sim

    ate = sim.ultimo_dia_util(date(2026, 12, 15))
    for nome, (_, construir, esperado, sugerido, na_escala) in sim.CENARIOS.items():
        dias = construir(ate)
        ajustados = regras.ajustar_viradas(dias)
        obtido = {a["codigo"] for a in regras.analisar(dias)[ate]}
        proximo = next((d for d in ajustados if d["data"] == ate + timedelta(days=1)), None)
        sugestao = {s["tipo"] for s in regras.sugestoes([d for d in ajustados if d["data"] <= ate], proximo=proximo)}
        assert obtido == esperado, nome
        assert sugestao == sugerido, nome
        previstos = {d["data"]: sim._dia_da_escala(d) for d in dias}
        horizonte = ponto_diario._horizonte(previstos, ate, 14)
        assert {a["codigo"] for d in horizonte for a in d["alertas"]} == na_escala, nome


def test_simulacao_so_liga_no_servidor_de_teste(monkeypatch):
    from ponto import ponto_simulado as sim

    monkeypatch.delenv("PONTO_SIMULADO", raising=False)
    assert sim.ativo() is False


def test_previsto_e_turno_vem_da_escala_quando_ha_escala():
    DIA_ESCALA = date(2026, 12, 16)  # a Escala vale a partir deste dia; antes, o previsto é o da planilha
    pessoas = [{"chapa": "0010", "nome": "ANA", "funcao": "ELETRICISTA", "base": "BACABAL", "setor": "",
                "coordenador": "", "supervisor": "SUP", "equipe": "E1"}]
    # o arquivo de ponto diz 07:00-16:00, mas a Escala do mês põe a pessoa na tarde (15-23)
    linhas = [{"chapa": "10", "data": DIA_ESCALA, "batidas": [H(15), H(23)], "previsto": [H(7), 0, 0, H(16)], "hbase": 540, "htrab": None}]
    escala = {"10": {
        DIA_ESCALA: {"data": DIA_ESCALA, "cod": "T", "trabalha": True, "turno": "B", "s": [H(15), 0, 0, H(23)], "hb": 480},
        DIA_ESCALA + timedelta(days=1): {"data": DIA_ESCALA + timedelta(days=1), "cod": "F", "trabalha": False, "turno": None, "s": [0, 0, 0, 0], "hb": 0},
    }}
    saida, resumo = ponto_diario.montar(pessoas, linhas, DIA_ESCALA, previstos=escala)
    ana = saida[0]
    assert ana["previsto"] == [H(15), 0, 0, H(23)] and ana["turno"] == "B" and ana["origem_previsto"] == "escala"
    assert "desvio" not in resumo  # bateu 15:00-23:00, como a escala previa
    sem = ponto_diario.montar(pessoas, linhas, DIA_ESCALA)[0][0]
    assert sem["origem_previsto"] == "ponto" and sem["previsto"] == [H(7), 0, 0, H(16)]
    calendario = ponto_diario.montar_calendario(pessoas, escala, linhas, DIA_ESCALA, 3)
    dias = calendario[0]["dias"]
    assert [d["cod"] for d in dias] == ["T", "F", ""]
    futura = {"chapa": "10", "data": DIA_ESCALA + timedelta(days=2), "batidas": [], "previsto": [H(7), 0, 0, H(16)], "hbase": 540, "htrab": None}
    depois = ponto_diario.montar_calendario(pessoas, escala, linhas + [futura], DIA_ESCALA, 3)[0]["dias"]
    assert depois[2]["alertas"] == []  # linha sem batida depois do último ponto não é falta
    assert dias[0]["batidas"] == [H(15), H(23)] and dias[1]["batidas"] == []
    antes = [{"chapa": "10", "data": date(2026, 12, 15), "batidas": [H(7), H(16)], "previsto": [H(7), 0, 0, H(16)], "hbase": 540, "htrab": None}]
    previa = {"10": {date(2026, 12, 15): {"data": date(2026, 12, 15), "cod": "F", "trabalha": False, "turno": None, "s": [0, 0, 0, 0], "hb": 0}}}
    # enxuto: o que se repete vai uma vez e cada dia continua dizendo o mesmo
    curto = ponto_diario.enxugar(calendario)
    for inteiro, magro in zip(calendario[0]["dias"], curto["pessoas"][0]["dias"], strict=True):
        n, batidas, ht, quais = [*magro, []][:4] if isinstance(magro, list) else (magro, [], None, [])
        assert curto["planejados"][n] == (inteiro["cod"], inteiro["turno"], tuple(inteiro["s"]), inteiro["hb"], inteiro["sobreaviso"])
        assert (batidas, ht) == (inteiro["batidas"], inteiro["ht"])
        assert [curto["alertas"][a] for a in quais] == [(a["codigo"], a["nivel"], a["detalhe"]) for a in inteiro["alertas"]]
    anterior = ponto_diario.montar(pessoas, antes, date(2026, 12, 15), previstos=previa)[0][0]
    assert anterior["origem_previsto"] == "ponto" and anterior["previsto"] == [H(7), 0, 0, H(16)]
    assert ponto_diario.inicio_do_ciclo(date(2026, 12, 16)) == date(2026, 12, 16)
    assert ponto_diario.inicio_do_ciclo(date(2027, 1, 15)) == date(2026, 12, 16)


def test_quem_nao_tem_ponto_no_dia_abre_a_caixa_com_o_historico_anterior():
    pessoa = {"chapa": "0010", "nome": "ANA", "funcao": "ELETRICISTA", "base": "BACABAL", "setor": "",
              "coordenador": "", "supervisor": "SUP", "equipe": "E1"}
    anterior = {"chapa": "10", "data": INICIO - timedelta(days=2), "batidas": [H(7), H(11), H(12), H(16)],
                "previsto": [H(7), 0, 0, H(16)], "hbase": 480, "htrab": 0}
    sem_linha = []
    saida, resumo = ponto_diario.montar([pessoa], [anterior], INICIO, sem_linha=sem_linha)
    assert saida == [] and not resumo  # não entra na tabela do dia nem nos alertas
    assert [h["data"] for h in sem_linha[0]["historico"]] == [(INICIO - timedelta(days=2)).isoformat()]
    assert sem_linha[0]["historico"][0]["batidas"] == [H(7), H(11), H(12), H(16)]
    assert ponto_diario.montar([pessoa], [anterior], INICIO)[0] == []  # sem a lista, como antes



@pytest.mark.parametrize("batidas, previsto, desconto", [
    ([H(7, 2), H(18, 24)], [H(7), H(12), H(14), H(17, 30)], 120),   # passou pelo almoço: sai inteiro
    ([H(7), H(12, 30)], [H(7), H(12), H(14), H(17, 30)], 0),         # saiu no meio do dia
    ([H(10), H(19, 30)], [H(15), H(19), H(20), H(23, 45)], 0),       # pega só parte do almoço
    ([H(6), H(14)], [H(15), H(19), H(20), H(23, 45)], 60),           # mais de 6h em outro horário
    ([H(19), H(7)], [H(19), H(23), 0, H(7)], 60),                    # turno da noite
    ([H(8), H(12)], [H(8), H(12), 0, 0], 0),                         # sábado: sem almoço previsto
    ([H(7), H(12), H(14), H(18)], [H(7), H(12), H(14), H(18)], 0),   # almoço batido
])
def test_almoco_nao_batido(batidas, previsto, desconto):
    assert regras.almoco_nao_batido(batidas, previsto) == desconto


def test_dia_do_relogio_desconta_o_almoco_e_o_tratado_fica_como_veio():
    dia, s = INICIO, [H(7), H(12), H(14), H(17, 30)]
    pessoa = {k: "" for k in ("nome", "funcao", "base", "setor", "coordenador", "supervisor", "equipe")} | {"chapa": "1"}
    linha = {"chapa": "1", "data": dia, "batidas": [H(7, 2), H(18, 24)], "previsto": s, "hbase": 510}
    for origem, htrab in (("bruto", 682), ("tratado", 562)):
        [x], _ = ponto_diario.montar([pessoa], [{**linha, "htrab": htrab, "origem": origem}], dia)
        assert (x["trabalhado"], x["saldo"]) == (562, 52)
        assert {a["codigo"] for a in x["alertas"]} == {"desvio"}  # nem art. 59 nem art. 71


def test_turno_do_relogio_que_vira_a_noite_mantem_a_ordem():
    dia = INICIO
    pessoa = {k: "" for k in ("nome", "funcao", "base", "setor", "coordenador", "supervisor", "equipe")} | {"chapa": "1"}
    linha = {"chapa": "1", "data": dia, "batidas": [H(8), H(2)], "previsto": [H(7), H(12), H(14), H(17, 30)],
             "hbase": 510, "htrab": 1080, "origem": "bruto"}
    [x], _ = ponto_diario.montar([pessoa], [linha], dia)
    assert (x["batidas"], x["trabalhado"]) == ([H(8), H(26)], H(16))


def test_saida_esquecida_no_relogio_nao_vira_jornada_de_mais_de_20h():
    dias = [dia(0, [H(7, 6)]), dia(1, [H(3, 18)])]
    assert [len(d["p"]) for d in regras.ajustar_viradas(dias)] == [2, 0]  # tratado: como sempre foi
    assert [len(d["p"]) for d in regras.ajustar_viradas([{**d, "bruto": True} for d in dias])] == [1, 1]


def test_folga_prevista_e_trabalhada():
    trabalho = [H(7), H(11), H(12), H(16)]
    linha = lambda **k: {"chapa": "10", "data": INICIO, "batidas": trabalho, "previsto": [0, 0, 0, 0], "hbase": 0, "htrab": 480, **k}  # noqa: E731
    pessoa = {"chapa": "10", "nome": "ANA", "funcao": "", "base": "", "setor": "", "coordenador": "", "supervisor": "", "equipe": ""}

    def alertas(r, **k):
        [x] = ponto_diario.montar([pessoa], [r], r["data"], **k)[0]
        return {a["codigo"]: a["detalhe"] for a in x["alertas"]}

    assert alertas(linha())["folga_trabalhada"] == "O dia era de folga e trabalhou 8h00, das 07:00 às 16:00."
    assert "há batida às 07:00" in alertas(linha(batidas=[H(7)], htrab=None))["folga_trabalhada"]
    assert alertas(linha(batidas=[], htrab=None)) == {}  # folgou
    # sem horário, mas com jornada: turno sem horário preenchido; só do relógio: não se sabe o previsto
    assert "folga_trabalhada" not in alertas(linha(hbase=480))
    assert "folga_trabalhada" not in alertas(linha(hbase=None, origem="bruto"))
    assert "folga_trabalhada" not in alertas(linha(), ausentes={"10": "FER"})


@pytest.mark.parametrize("cod, alerta", [("F", True), ("FO", True), ("FC", True), ("FB", True), ("FE", False), ("FER", False), ("SA", True), ("T", False)])
def test_folga_trabalhada_pela_escala(cod, alerta):
    quando = date(2026, 12, 21)
    r = {"chapa": "10", "data": quando, "batidas": [H(7), H(16)], "previsto": None, "hbase": None, "htrab": H(9), "origem": "bruto"}
    escala = {"10": {quando: {"data": quando, "cod": cod, "trabalha": cod == "T", "turno": None, "s": [0, 0, 0, 0], "hb": 0}}}
    pessoa = {"chapa": "10", "nome": "ANA", "funcao": "", "base": "", "setor": "", "coordenador": "", "supervisor": "", "equipe": ""}
    _, resumo = ponto_diario.montar([pessoa], [r], quando, previstos=escala)
    assert ("folga_trabalhada" in resumo) is alerta
    [c] = ponto_diario.montar_calendario([pessoa], escala, [r], quando, 1)
    assert ("folga_trabalhada" in [a["codigo"] for a in c["dias"][0]["alertas"]]) is alerta


def test_saida_da_madrugada_no_dia_de_folga_nao_e_folga_trabalhada():
    noite = [{**dia(0, [H(22)]), "folga": False}, {**dia(1, [H(5, 30)], hb=0), "folga": True}]
    assert codigos(noite, 1) == []


def test_a_tela_abre_no_ultimo_dia_completo():
    c = lambda n, bateu, impares: {"data": INICIO + timedelta(days=n), "bateu": bateu, "impares": impares}  # noqa: E731
    dias = [c(0, 890, 60), c(1, 872, 71), c(2, 844, 781), c(3, 0, 0)]
    assert ponto_diario.dia_de_abertura(dias) == INICIO + timedelta(days=1)
    assert ponto_diario.dia_de_abertura(dias[:2] + [c(2, 179, 23)]) == INICIO + timedelta(days=2)  # domingo: pouca gente, mas completo
    assert ponto_diario.dia_de_abertura(dias[:2] + [c(2, 3, 0)]) == INICIO + timedelta(days=1)  # só começou
    assert ponto_diario.dia_de_abertura([c(0, 5, 5)]) == INICIO
    assert ponto_diario.dia_de_abertura([]) is None


def test_ranking_soma_os_mesmos_alertas_de_cada_dia():
    pessoas = [{"chapa": c, "nome": c, "funcao": "", "base": "BACABAL", "setor": "", "coordenador": "", "supervisor": "", "equipe": "", "tipo_equipe": "PODA"} for c in ("10", "20")]
    linha = lambda c, n, p: {"chapa": c, "data": INICIO + timedelta(days=n), "batidas": p, "previsto": [H(7), H(11), H(12), H(16)], "hbase": 480, "htrab": None}  # noqa: E731
    linhas = [linha("10", n, p) for n, p in enumerate([[H(7), H(20)], [H(9), H(11), H(12), H(16)], [], [H(7)]])] + [linha("20", 0, [])]
    ate = INICIO + timedelta(days=3)
    ferias = {"20": [(INICIO, INICIO)]}
    dias = Counter()
    for n in range(4):
        d = INICIO + timedelta(days=n)
        dias += ponto_diario.montar(pessoas, linhas, d, ausentes={"20": "FER"} if n == 0 else {})[1]
    [x] = ponto_diario.contar_alertas(pessoas, linhas, INICIO, ate, ausencias=ferias)
    assert x["chapa"] == "10" and x["tipo_equipe"] == "PODA" and {c: len(d) for c, d in x["alertas"].items()} == dict(dias) and dias["sem_batida"] == 1
    # fora do período não entra
    [y] = ponto_diario.contar_alertas(pessoas, linhas, ate, ate)
    assert y["alertas"] and all(d == [0] for d in y["alertas"].values())
    assert x["alertas"]["sem_batida"] == [2]


def test_periodo_do_ranking():
    p = ponto_diario.periodo_do_ranking
    dia, primeiro = date(2026, 12, 21), date(2026, 9, 1)
    assert p(None, dia, primeiro) == date(2026, 12, 16)
    assert p(date(2026, 11, 16), dia, primeiro) == date(2026, 11, 16)
    assert p(date(2026, 12, 25), dia, primeiro) == date(2026, 12, 16)  # começa depois do dia: vale o período do dia
    assert p(date(2026, 1, 1), dia, primeiro) == dia - timedelta(days=ponto_diario.RANKING_MAX - 1)
    assert p(None, date(2026, 9, 5), primeiro) == primeiro


def test_dia_da_escala_sem_registro_no_ponto_aparece_e_conta_como_falta():
    d = lambda n: date(2026, 12, n)  # noqa: E731
    pessoa = {"chapa": "0010", "nome": "ANA", "funcao": "", "base": "", "setor": "", "coordenador": "", "supervisor": "", "equipe": ""}
    prevista = lambda n, cod, hb: {"data": d(n), "cod": cod, "trabalha": bool(hb), "turno": None, "s": [H(8), H(12), H(14), H(18)] if hb else [0, 0, 0, 0], "hb": hb}  # noqa: E731
    escala = {"10": {d(n): prevista(n, "F" if n == 20 else "T", 0 if n == 20 else 480) for n in range(18, 25)}}
    batida = lambda n: {"chapa": "0010", "data": d(n), "batidas": [H(8), H(18)], "previsto": [0] * 4, "hbase": None, "htrab": 600, "origem": "bruto"}  # noqa: E731
    linhas = [batida(19), batida(22)]
    faixas = {"10": (d(19), d(22))}
    novas = ponto_diario.sem_registro(linhas, escala, faixas, d(23), d(16), d(24))
    # 18: antes do primeiro registro; 23 e 24: dia ainda não encerrado
    assert [x["data"] for x in novas] == [d(20), d(21)]
    todas = sorted(linhas + novas, key=lambda r: r["data"])
    [ana], resumo = ponto_diario.montar([pessoa], todas, d(21), previstos=escala)
    assert resumo == {"sem_batida": 1} and [h["data"] for h in ana["historico"]] == ["2026-12-19", "2026-12-20", "2026-12-21"]
    # a folga sem registro fica no histórico, fora da tabela do dia
    sem_linha = []
    assert ponto_diario.montar([pessoa], todas, d(20), previstos=escala, sem_linha=sem_linha)[0] == [] and len(sem_linha) == 1
    # quem não aparece no ponto há mais de 15 dias não acumula falta
    assert ponto_diario.sem_registro([], escala, {"10": (d(1), d(4))}, d(23), d(20), d(22)) == []


def test_12x36_tem_doze_horas_de_jornada_normal_e_intervalo_indenizado():
    previsto = (H(19), 0, 0, H(31))
    vigia = lambda sai, **k: {**dia(0, [H(19), sai], previsto, hb=720, **k), "reg12": True}  # noqa: E731
    assert codigos([vigia(H(31))]) == [] and codigos([vigia(H(31, 10))]) == []
    assert codigos([vigia(H(31, 11))]) == ["jornada_longa", "desvio"]
    assert codigos([{**dia(0, [H(7), H(12), H(12, 20), H(19)], hb=720), "reg12": True}]) == []
    assert {"jornada_longa", "sem_intervalo"} <= set(codigos([dia(0, [H(19), H(31)], previsto)]))  # os demais: como sempre
    planejado = {"data": INICIO, "s": list(previsto), "hb": 720}
    assert regras.analisar_escala([{**planejado, "reg12": True}])[INICIO] == []
    assert [a["codigo"] for a in regras.analisar_escala([planejado])[INICIO]] == ["jornada_longa"]


@pytest.mark.parametrize("volta, da_vespera", [(H(0, 40), True), (H(1, 9), True), (H(1, 10), False), (H(3), False)])
def test_turno_que_segue_na_madrugada_da_folga_e_da_vespera_com_pausa_menor_que_duas_horas(volta, da_vespera):
    dias = [dia(0, [H(14), H(23, 10)], hb=480), {**dia(1, [volta, H(4)], hb=0), "folga": True}]
    antes, folga = regras.ajustar_viradas(dias)
    assert ("folga_trabalhada" in codigos(dias, 1)) is not da_vespera
    assert (folga["p"] == []) is da_vespera
    assert regras.horas(antes) + regras.horas(folga) == H(9, 10) + H(4) - volta  # nenhuma hora se perde
    # em dia de trabalho a madrugada continua no próprio dia
    assert regras.ajustar_viradas([dias[0], {**dias[1], "folga": False}])[1]["p"] == [volta, H(4)]


def test_madrugada_da_vespera_nao_esconde_quem_voltou_a_trabalhar_na_folga():
    for bruto in (False, True):
        dias = [{**dia(0, [H(14), H(22), H(22, 30), H(23, 50)], ht=H(9, 20)), "bruto": bruto},
                {**dia(1, [H(0, 30), H(2), H(8), H(12)], hb=0, ht=H(5, 30)), "folga": True, "bruto": bruto}]
        antes, folga = regras.ajustar_viradas(dias)
        assert antes["p"][-2:] == [H(24, 30), H(26)] and folga["p"] == [H(8), H(12)]
        assert (regras.horas(antes), regras.horas(folga)) == (H(10, 50), H(4))
        assert "folga_trabalhada" in codigos(dias, 1)


def test_primeiro_dia_do_historico_nao_perde_a_jornada_que_comecou_na_vespera():
    # entra às 13:00 e sai às 02:00, todo dia: a janela começa no meio da sequência
    pessoa = {"chapa": "0010", "nome": "ANA", "funcao": "ELETRICISTA", "base": "BACABAL", "setor": "",
              "coordenador": "", "supervisor": "SUP", "equipe": "E1"}
    linhas = [{"chapa": "10", "data": INICIO + timedelta(days=n), "batidas": [H(13)] if n == 0 else [H(2), H(13)],
               "previsto": [H(13), H(17), H(19), H(23)], "hbase": 480, "htrab": 0} for n in range(13)]
    linhas.append({**linhas[0], "data": INICIO + timedelta(days=13), "batidas": [H(2)]})
    dia_aberto = INICIO + timedelta(days=12)
    ana = ponto_diario.montar([pessoa], linhas, dia_aberto)[0][0]
    assert ana["historico"][0]["data"] == (dia_aberto - timedelta(days=ponto_diario.JANELA)).isoformat()
    assert all(h["batidas"] == [H(13), H(26)] for h in ana["historico"]) and len(ana["historico"]) == 9
