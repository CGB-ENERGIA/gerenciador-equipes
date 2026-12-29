"""O que a Escala do mês prevê para cada pessoa em cada dia.

É o motor da tela Controle de Jornada (frontend/src/utils/jornada/motor.js: slot, base, horDia, hor,
turnoH) escrito em Python, para o Ponto Diário ler o previsto da própria
Escala, e não do arquivo de ponto. Só funções puras: quem lê o banco é
ponto/ponto_diario.py. Se a regra mudar na Escala, muda aqui também; os testes
(tests/test_escala_prevista.py) trazem os mesmos casos da tela.

    emp   documento emps/<chapa>: ciclo, off, h1..h4, tA, tB, tu, hsx, saida, base, hist
    ciclos  {id: {"p": "TTTTTFF", "tA": [...], "tB": [...], "reg12": bool, "ferT": bool}}
    ajustes {"AAAA-MM-DD": {"c": código, "tu": "A"|"B", "hq": id, "h": [horas], "sx": sexta, "st": sobreaviso trabalhado}}   aj/<chapa>.m
    ausencias [{"inicio", "fim", "tipo"}]
    feriados  {(AAAA-MM-DD, base)}  com a base "Todas" valendo para todas

Cada dia sai assim: {"data", "cod", "trabalha", "turno", "s", "hb"}, com 's' no
formato do ponto (entrada, saída para o intervalo, volta, saída; a que passa
da meia-noite soma 1440) e 'hb' as horas da jornada do dia, em minutos. 'reg12' diz
que a pessoa trabalha 12x36; 'base', o código do dia antes do que foi marcado nele; e 'gira',
que a folga do ciclo não segue a semana (plantão).
"""

import unicodedata
from datetime import date, timedelta

# a partir deste dia o previsto é o da Escala do mês; antes, o da planilha de batidas
INICIO_PREVISTO_ESCALA = date(2026, 12, 16)

ANCORA = date(2026, 12, 14)  # ANC da Escala: o dia 0 de todos os ciclos
TRABALHO = {"T", "AR", "TF"}

CICLOS_PADRAO = [
    {"id": "12x36", "p": "TF", "reg12": True},
    {"id": "5x2-SD", "p": "TTTTTFF" * 4},
    {"id": "DS-SEG", "p": "FTTTTTF" * 4},
    {"id": "SS-ROD", "p": "TTTTFFT" * 3 + "TTTTTFF"},
    {"id": "SS-QZ", "p": "TTTTFFTTTTTTFF" * 2},
    {"id": "PL16-4x2", "p": "AABBFF", "tA": ["07:00", "15:00"], "tB": ["15:00", "23:00"], "ferT": True},
    {"id": "PL16-6S", "p": "BBBFAAFFFFBBBBBFAAAFFFBBBFAAAAAAFFAAAFFBBB",
     "tA": ["07:00", "15:00"], "tB": ["15:00", "23:00"], "ferT": True},
    {"id": "PL8-2x1", "p": "TTF", "ferT": True},
    {"id": "PL8-4x2", "p": "TTTTFF", "ferT": True},
]


def ciclos_da_escala(documentos):
    """Os ciclos padrão, menos os trocados ou excluídos, mais os da empresa
    (cic/*): mesma montagem do 'sub(cic)' da tela."""
    validos = [c for c in documentos if c and c.get("id") and c.get("p") and 1 <= len(c["p"]) <= 56]
    dos = {c["id"] for c in validos}
    excluidos = {c["id"] for c in documentos if c and c.get("excl")}
    todos = [c for c in CICLOS_PADRAO if c["id"] not in dos and c["id"] not in excluidos]
    todos += [c for c in validos if not c.get("excl")]
    return {c["id"]: c for c in todos}


def minutos(texto):
    if not texto:
        return None
    partes = str(texto).split(":")
    return int(partes[0]) * 60 + int(partes[1] if len(partes) > 1 and partes[1] else 0)


def _sem_acento(texto):
    return unicodedata.normalize("NFD", str(texto or "")).encode("ascii", "ignore").decode().upper().strip()


def _dn(dia):
    return (dia - ANCORA).days


def _desloc(emp):
    off = emp.get("off")
    if off is not None and off != "":
        return int(off)
    return 7 * int(emp.get("desloc") or 0)


CAMPOS_HIST = ("ciclo", "off", "h1", "h2", "h3", "h4", "hsx", "hq", "tA", "tB", "tu")


def emp_no_dia(emp, dia):
    """A pessoa com a escala que valia neste dia (noDia da tela).

    'hist' = [{"ate", "st", "exc"}], em ordem, guarda como a escala era até cada
    data; os campos da pessoa são os atuais. 'exc' são dias que estavam em
    branco e já seguem a escala seguinte.
    """
    marca = dia.isoformat()
    for versao in emp.get("hist") or ():
        if marca <= versao["ate"] and marca not in (versao.get("exc") or ()):
            st = versao.get("st") or {}
            return {**emp, **{k: st.get(k) for k in CAMPOS_HIST}, "hist": None}
    return emp


def posicao(emp, ciclo, dia):
    """A letra do ciclo neste dia (T, F, A, B...), ou None sem ciclo."""
    if not ciclo:
        return None
    p = ciclo["p"]
    return p[(_dn(dia) + _desloc(emp)) % len(p)]


def _feriado(dia, base, feriados):
    marca = dia.isoformat()
    return (marca, "Todas") in feriados or any(
        d == marca and _sem_acento(b) == _sem_acento(base) for d, b in feriados
    )


def _ausencia(dia, ausencias):
    marca = dia.isoformat()
    for a in ausencias or ():
        if str(a["inicio"])[:10] <= marca <= str(a["fim"])[:10]:
            return a["tipo"]
    return None


def codigo_base(emp, ciclo, dia, ausencias=(), feriados=frozenset()):
    saida = emp.get("saida")
    if saida and dia.isoformat() > str(saida)[:10]:
        return "DES"
    if (aus := _ausencia(dia, ausencias)):
        return aus
    k = posicao(emp, ciclo, dia)
    if k is None:
        return "?"
    if k == "F":
        return "F"
    if ciclo.get("reg12"):
        return "T"  # 12x36: o feriado já está compensado (Cl. 9ª §3)
    if _feriado(dia, emp.get("base"), feriados):
        return "TF" if ciclo.get("ferT") else "FE"
    return "T"


def folga_gira(emp, ciclo):
    """Plantão: a folga anda pela semana (o 'rot' do evalEmp0 da tela)."""
    if not ciclo:
        return False
    turnos = any(letra in ciclo["p"] for letra in "AB") and (emp.get("tA") or ciclo.get("tA"))
    return bool(turnos) or str(emp.get("ciclo") or "").startswith("PL")


def _horas_quatro(emp, h4=None):
    h = [minutos(emp.get("h1") or "07:00"), minutos(emp.get("h2") or "12:00"),
         minutos(emp.get("h3") or "14:00"), minutos(h4 or emp.get("h4") or "17:24")]
    return h[0], h[1], h[2], h[3]


def _turno_h(lista):
    """Turno de duas horas (entrada, saída) ou de quatro (com intervalo)."""
    h = [minutos(x) for x in lista]
    if len(h) >= 4:
        return h[0], h[1], h[2], h[3]
    entrada, saida = h[0], h[1]
    return entrada, None, None, saida


def turno_fixo(emp, ciclo):
    """Turno de quem trabalha 12x36: A (dia) ou B (noite), escolhido na pessoa (turFixo da tela)."""
    tu = emp.get("tu")
    return tu if tu in ("A", "B") and ciclo and ciclo.get("reg12") and emp.get("t" + tu) else None


def horas_do_dia(emp, ciclo, dia, ajuste=None):
    """(entrada, saída p/ intervalo, volta, saída, turno A/B/None) do dia de trabalho."""
    if ajuste and ajuste.get("c") and ajuste.get("hq") and len(ajuste.get("h") or []) >= 2:
        # horário do quadro escolhido no dia (folguista que atende várias equipes)
        h = list(ajuste["h"])
        if len(h) >= 4 and dia.weekday() == 4 and ajuste.get("sx"):
            h[3] = ajuste["sx"]
        e, si, vo, sa = _turno_h(h)
        return e, si, vo, sa, ajuste.get("tu")
    k = (ajuste or {}).get("tu") if (ajuste or {}).get("c") else None
    k = k or turno_fixo(emp, ciclo) or posicao(emp, ciclo, dia)
    if ciclo and k in ("A", "B") and (emp.get("t" + k) or ciclo.get("t" + k)):
        e, si, vo, sa = _turno_h(emp.get("t" + k) or ciclo["t" + k])
        return e, si, vo, sa, k
    h4 = emp.get("hsx") if dia.weekday() == 4 and emp.get("hsx") else None
    e, si, vo, sa = _horas_quatro(emp, h4)
    return e, si, vo, sa, None


def _no_formato_do_ponto(e, si, vo, sa):
    """O dia no formato do ponto, somando 1440 a quem passa da meia-noite, e as
    horas da jornada (as mesmas contas do hor/turnoH da tela)."""
    if si is None:
        sa_ponto = sa + 1440 if sa <= e else sa
        return [e, 0, 0, sa_ponto], sa_ponto - e
    hb = (si - e) + (sa - vo)
    if si < e:
        si += 1440
    if vo < si:
        vo += 1440
    if sa < vo:
        sa += 1440
    return [e, si, vo, sa], hb


def dia_previsto(emp, ciclo, dia, ajustes=None, ausencias=(), feriados=frozenset()):
    ajuste = (ajustes or {}).get(dia.isoformat())
    base = codigo_base(emp, ciclo, dia, ausencias, feriados)
    cod = ajuste["c"] if ajuste and ajuste.get("c") else base
    trabalha = cod in TRABALHO and ciclo is not None
    saida = {"data": dia, "cod": cod, "trabalha": trabalha, "sobreaviso": bool(trabalha and ajuste and ajuste.get("st")), "turno": None, "s": [0, 0, 0, 0], "hb": 0,
             "reg12": bool(ciclo and ciclo.get("reg12")), "base": base, "gira": folga_gira(emp, ciclo)}
    if trabalha:
        e, si, vo, sa, turno = horas_do_dia(emp, ciclo, dia, ajuste)
        s, hb = _no_formato_do_ponto(e, si, vo, sa)
        saida.update(s=s, hb=hb, turno=turno)
    return saida


def periodo(emp, ciclos, de, ate, ajustes=None, ausencias=(), feriados=frozenset()):
    """Os dias previstos de 'de' a 'ate', já com ajustes de dia, ausências e feriados."""
    dias, d = [], de
    while d <= ate:
        e = emp_no_dia(emp, d)
        dias.append(dia_previsto(e, ciclos.get(e.get("ciclo")), d, ajustes, ausencias, feriados))
        d += timedelta(days=1)
    return dias
