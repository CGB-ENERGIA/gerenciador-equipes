"""Batidas SIMULADAS para validar o Ponto Diário sem banco de ponto.

Só entra quando o servidor roda com PONTO_SIMULADO=1 E o banco é SQLite
(servidor de teste). No banco de verdade isto nunca liga, mesmo com a variável.
Não grava nada: monta as linhas na memória, no mesmo formato de he_batidas.

Cada pessoa recebe um cenário (por ordem de chapa). O cenário diz o que
aconteceu nos últimos dias e quais alertas a CLT deve disparar no último dia
(o 'esperado'), para conferir se as regras e as sugestões respondem certo.
Depois dos DIAS com batida vêm os HORIZONTE dias seguintes só com o previsto:
é a escala planejada, que o Ponto Diário mostra para revisar e sobre a qual
aplica os alertas da CLT (ponto_regras.analisar_escala).
"""

import os
from datetime import timedelta

from jornada import jornada_escopo as escopos

H = lambda h, m=0: h * 60 + m  # noqa: E731
DIAS = 14  # dias com batida, terminando no último dia útil
HORIZONTE = 14  # dias de escala planejada depois deles
U = DIAS - 1  # índice do último dia com batida

PADRAO = (H(7), H(11), H(12), H(16))   # 07:00-11:00 / 12:00-16:00
PREV = (H(7), 0, 0, H(16))
MANHA = (H(7), H(11), H(12), H(15))    # plantão 16h: 07-15
PREV_MANHA = (H(7), 0, 0, H(15))
TARDE = (H(15), H(19), H(20), H(23))   # plantão 16h: 15-23
PREV_TARDE = (H(15), 0, 0, H(23))
SEM_PREVISTO = (0, 0, 0, 0)


def ativo():
    from database.database import engine
    return os.environ.get("PONTO_SIMULADO") == "1" and engine.dialect.name == "sqlite"


def ultimo_dia_util(hoje):
    d = hoje
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _dia(data, p=(), s=SEM_PREVISTO, hb=480, ht=0):
    return {"data": data, "p": list(p), "s": list(s), "hb": hb, "ht": ht, "folga": hb == 0 and not any(s)}


def _folga(data):
    return _dia(data, hb=0)


def _util(data):
    return data.weekday() < 5


def _datas(ate):
    """DIAS dias até 'ate' e mais HORIZONTE (o futuro, só com previsto)."""
    return [ate - timedelta(days=DIAS - 1 - n) for n in range(DIAS + HORIZONTE)]


def _semana(ate, ultimo=None, padrao=PADRAO, prev=PREV, hb=480):
    """Dias úteis normais; fim de semana é folga. O último com batida pode ser trocado;
    o dia seguinte vem só com o previsto."""
    dias = []
    for n, d in enumerate(_datas(ate)):
        futuro = n >= DIAS
        if not _util(d):
            dias.append(_folga(d))
        else:
            dias.append(_dia(d, () if futuro else padrao, prev, hb))
    if ultimo is not None:
        dias[U] = {**dias[U], **ultimo}
    return dias


def _normal(ate):
    return _semana(ate)


def _extra_ok(ate):
    return _semana(ate, {"p": [H(7), H(11), H(12), H(17)]})


def _atraso(ate):
    return _semana(ate, {"p": [H(7, 25), H(11), H(12), H(16)]})


def _saida_antecipada(ate):
    return _semana(ate, {"p": [H(7), H(11), H(12), H(15, 20)]})


def _batida_impar(ate):
    return _semana(ate, {"p": [H(7), H(11), H(12)]})


def _sem_batida(ate):
    return _semana(ate, {"p": []})


def _jornada_longa(ate):
    return _semana(ate, {"p": [H(6), H(11), H(12), H(19)]})


def _sem_intervalo(ate):
    return _semana(ate, {"p": [H(7), H(16, 30)]})


def _intervalo_curto(ate):
    return _semana(ate, {"p": [H(7), H(11), H(11, 30), H(16)]})


def _interjornada(ate):
    dias = _semana(ate)
    dias[U - 1] = _dia(dias[U - 1]["data"], [H(14), H(18), H(19), H(23, 30)], (H(14), 0, 0, H(23, 30)))
    return dias


def _sete_dias(ate):
    dias = []
    for n, d in enumerate(_datas(ate)):
        if n == DIAS:
            dias.append(_folga(d))   # a sugestão de folga vale para este dia
        elif n > DIAS:
            dias.append(_dia(d, (), PREV) if _util(d) else _folga(d))
        else:
            dias.append(_dia(d, PADRAO, PREV) if n >= DIAS - 7 else _folga(d))
    return dias


def _virada_noite(ate):
    """Noite 22:00-05:30, 5 noites e 2 de folga: a saída da madrugada vem como
    primeira batida do dia seguinte e o motor a devolve para a véspera."""
    dias, noite_anterior = [], False
    for n, d in enumerate(_datas(ate)):
        trabalha = _util(d)
        futuro = n >= DIAS
        p = ([H(5, 30)] if noite_anterior and n <= DIAS else []) + ([H(22)] if trabalha and not futuro else [])
        previsto = (H(22), 0, 0, H(5, 30) + 1440) if trabalha else SEM_PREVISTO
        dias.append(_dia(d, p, previsto, 390 if trabalha else 0, 390 if p and trabalha else 0))
        noite_anterior = trabalha
    return dias


def _plantao16_alternado(ate):
    """Plantão de 16h em dois turnos de 8h, trocando a cada semana: manhã 07-15,
    tarde 15-23. Troca de manhã para tarde dá mais de 11h de descanso: sem alerta."""
    dias = []
    for n, d in enumerate(_datas(ate)):
        manha = d.isocalendar()[1] % 2 == ate.isocalendar()[1] % 2
        padrao, prev = (MANHA, PREV_MANHA) if manha else (TARDE, PREV_TARDE)
        dias.append(_dia(d, () if n >= DIAS else padrao, prev, 420) if _util(d) else _folga(d))
    return dias


def _plantao16_troca_ruim(ate):
    """Saiu da tarde (23:00) e voltou na manhã seguinte (07:00): só 8h de descanso."""
    dias = _semana(ate, padrao=TARDE, prev=PREV_TARDE, hb=420)
    dias[U] = _dia(dias[U]["data"], MANHA, PREV_MANHA, 420)
    return dias


def _plantao16_vai_estourar(ate):
    """Fechou a tarde (15-23) e a escala de amanhã é a manhã (07-15): a sugestão
    precisa pedir a entrada a partir de 10:00."""
    dias = _semana(ate, padrao=TARDE, prev=PREV_TARDE, hb=420)
    dias[DIAS] = _dia(dias[DIAS]["data"], (), PREV_MANHA, 420)  # amanhã é manhã, mesmo que caia no fim de semana
    return dias


def _horizonte_interjornada(ate):
    """Sem problema até hoje; a escala dos próximos dias põe a tarde (15-23) e, no
    dia seguinte, a manhã (07-15): só 8h de descanso, para o supervisor revisar."""
    dias = _semana(ate)
    dias[DIAS + 1] = _dia(dias[DIAS + 1]["data"], (), PREV_TARDE, 420)
    dias[DIAS + 2] = _dia(dias[DIAS + 2]["data"], (), PREV_MANHA, 420)
    return dias


def _horizonte_sete_dias(ate):
    """A escala dos próximos dias não dá folga: passa de 6 dias seguidos."""
    dias = _semana(ate)
    for n in range(DIAS, DIAS + 7):
        dias[n] = _dia(dias[n]["data"], (), PREV, 480)
    return dias


def _folga_dia(ate):
    dias = _semana(ate)
    dias[U] = _folga(ate)
    return dias


def _folga_trabalhada(ate):
    return [{**d, "p": list(PADRAO)} if d["data"] == ate else d for d in _folga_dia(ate)]


# nome: (descrição, construtor, alertas esperados no último dia, sugestões esperadas,
#        alertas esperados na escala planejada dos próximos dias)
CENARIOS = {
    "normal": ("Jornada completa, sem desvio", _normal, set(), set(), set()),
    "extra_ok": ("1h extra, dentro do limite", _extra_ok, {"desvio"}, set(), set()),
    "atraso": ("Entrou 25 min depois", _atraso, {"desvio"}, set(), set()),
    "saida_antecipada": ("Saiu 40 min antes", _saida_antecipada, {"desvio"}, set(), set()),
    "batida_impar": ("Falta a batida de saída", _batida_impar, {"batida_impar"}, set(), set()),
    "sem_batida": ("Dia previsto sem nenhuma batida", _sem_batida, {"sem_batida"}, set(), set()),
    "jornada_longa": ("12h trabalhadas (art. 59)", _jornada_longa, {"jornada_longa", "desvio"}, set(), set()),
    "sem_intervalo": ("9h30 seguidas, sem intervalo (art. 71)", _sem_intervalo, {"sem_intervalo", "desvio"}, set(), set()),
    "intervalo_curto": ("Intervalo de 30 min (art. 71)", _intervalo_curto, {"intervalo_curto"}, set(), set()),
    "interjornada": ("23:30 na véspera, 07:00 hoje (art. 66)", _interjornada, {"interjornada"}, set(), set()),
    "sete_dias": ("7º dia seguido de trabalho (art. 67)", _sete_dias, {"dias_seguidos"}, {"folga"}, set()),
    "virada_noite": ("Noite 22h-05h30: a saída conta na véspera", _virada_noite, set(), set(), set()),
    "plantao16_alternado": ("Plantão 16h: manhã 07-15 e tarde 15-23 por semana", _plantao16_alternado, set(), set(), set()),
    "plantao16_troca_ruim": ("Plantão 16h: saiu 23:00, voltou 07:00 (art. 66)", _plantao16_troca_ruim, {"interjornada"}, set(), set()),
    "plantao16_vai_estourar": ("Plantão 16h: fechou a tarde e amanhã é manhã", _plantao16_vai_estourar, set(), {"entrada"}, {"interjornada"}),
    "horizonte_interjornada": ("Escala futura: tarde e, no dia seguinte, manhã (art. 66)", _horizonte_interjornada, set(), set(), {"interjornada"}),
    "horizonte_sete_dias": ("Escala futura sem folga: passa de 6 dias (art. 67)", _horizonte_sete_dias, set(), set(), {"dias_seguidos"}),
    "folga": ("Folga no dia: sem batida é o esperado", _folga_dia, set(), set(), set()),
    "folga_trabalhada": ("Era folga e trabalhou 8h", _folga_trabalhada, {"folga_trabalhada"}, set(), set()),
}
ORDEM = list(CENARIOS)


def _dia_da_escala(d):
    """O dia simulado como a Escala do mês o entregaria (escala_prevista.dia_previsto)."""
    s = d["s"]
    trabalha = bool(d["hb"] and s[0])
    turno = None
    if trabalha and tuple(s) == PREV_MANHA:
        turno = "A"
    elif trabalha and tuple(s) == PREV_TARDE:
        turno = "B"
    return {"data": d["data"], "cod": "T" if trabalha else "F", "trabalha": trabalha, "turno": turno,
            "s": list(s) if trabalha else [0, 0, 0, 0], "hb": d["hb"] if trabalha else 0}


def gerar(pessoas, hoje):
    """(linhas no formato de he_batidas, ausentes, cenário por chapa, último dia com batida,
    escala planejada por chapa no formato de escala_prevista.dia_previsto).

    Tudo fictício: chapa e nome vêm do cadastro de teste, os horários, daqui.
    Uma pessoa a cada 11 vai de férias, para testar 'ausente não é falta'."""
    ate = ultimo_dia_util(hoje)
    linhas, cenarios, ausentes, previstos = [], {}, {}, {}
    for i, pessoa in enumerate(sorted(pessoas, key=lambda p: p["chapa"])):
        nome = ORDEM[i % len(ORDEM)]
        chave = escopos.chp(pessoa["chapa"])
        descricao, construtor, esperado, sugestao, na_escala = CENARIOS[nome]
        dias = construtor(ate)
        cenarios[chave] = {"nome": nome, "descricao": descricao, "esperado": sorted(esperado), "sugestao": sorted(sugestao),
                           "na_escala": sorted(na_escala)}
        if i % 11 == 10:
            ausentes[chave] = "FER"
            dias[U] = {**dias[U], "p": []}
            cenarios[chave] = {"nome": "ferias", "descricao": "De férias: não bater o ponto não é falta", "esperado": [], "sugestao": [], "na_escala": []}
        previstos[chave] = {d["data"]: _dia_da_escala(d) for d in dias}
        for d in dias:
            linhas.append({"chapa": pessoa["chapa"], "data": d["data"], "batidas": d["p"], "previsto": list(d["s"]),
                           "hbase": d["hb"], "htrab": d["ht"] or None})
    return linhas, ausentes, cenarios, ate, previstos
