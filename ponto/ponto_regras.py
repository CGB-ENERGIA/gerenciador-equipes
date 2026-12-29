"""Ponto Diário: regras da CLT aplicadas às batidas de cada pessoa.

Só funções puras (sem banco), para testar uma a uma. Os limites ficam em
LIMITES: o acordo ou convenção da CGB troca os valores aqui, sem mexer nas
regras. Tempos em minutos desde 00:00; a saída que passa da meia-noite vale
mais de 1440.

    dia = {"data": date, "p": [batidas], "s": [previsto 4 valores], "hb": base do dia,
           "ht": horas trabalhadas que o relógio apurou (ou None),
           "folga": True quando a folga estava prevista (folga_prevista),
           "reg12": True para quem trabalha 12x36}

O relógio desconta o intervalo pré-assinalado: num dia de duas batidas, o
trabalhado (ht) vem menor que a saída menos a entrada, e a diferença é o
intervalo. Por isso o ht, quando existe, vale mais que a conta das batidas.
O arquivo bruto do relógio (AFD) não traz esse desconto: ele é feito aqui, em
almoco_nao_batido, com o almoço previsto do dia.
"""

from datetime import timedelta

LIMITES = {
    "jornada_max": 600,        # art. 59: 8h + até 2h extras
    "extra_max_dia": 120,      # art. 59
    "intervalo_min": 60,       # art. 71: acima de 6h de trabalho
    "intervalo_curto": 15,     # art. 71 §1: entre 4h e 6h
    "interjornada_min": 660,   # art. 66: 11h entre uma jornada e a outra
    "dias_seguidos_max": 6,    # art. 67: descanso semanal
    "tolerancia_marcacao": 10,  # "Fora do horário previsto": minutos de folga na entrada e na saída, para mais e para menos
    "almoco_previsto": 120,    # quem tem 2h de almoço previstas na Escala
    "tolerancia_almoco": 10,   # 1h50 não alerta, 1h49 alerta
    "madrugada": 360,          # batida antes das 06:00 sem par vem da jornada da véspera
    "jornada_12x36": 720,      # Termo Aditivo, cl. 9ª: 12h são a jornada normal, com a tolerância de marcação
    "pausa_na_virada": 120,    # na folga: volta de madrugada com pausa de 2h ou mais já é trabalho na folga
}

# batidas do relógio: jornada maior que isto é saída esquecida, não turno que virou a noite
TURNO_MAXIMO = 1200
# turno da noite que sai de manhã: entrada a partir das 17:00 e até 16h de duração
ENTRADA_DA_NOITE = 1020
TURNO_DA_NOITE = 960
NOITES_EMENDADAS = 4  # dias seguidos de _noites_emendadas; o SQL de he/horas_extras.py busca os mesmos
ALMOCO_MAXIMO = 120
NOITE_MAXIMA = 720  # a jornada de uma noite só, somando os dois dias em que a planilha a reparte

ARTIGOS = {
    "batida_impar": "Batida sem par",
    "sem_batida": "Dia previsto sem batida",
    "folga_trabalhada": "Folga prevista, mas trabalhou",
    # os três das folgas são do mês, não de um dia (ponto/folgas_do_mes.py)
    "folga_abaixo": "Folgas programadas abaixo do mínimo",
    "folga_acima": "Folgas programadas acima do mínimo",
    "menos_folga": "Folga trabalhada sem reposição programada",
    "jornada_longa": "Art. 59: mais de 2h extras ou mais de 10h no dia",
    "sem_intervalo": "Art. 71: sem intervalo acima de 6h",
    "intervalo_curto": "Art. 71: intervalo menor que o mínimo",
    "interjornada": "Art. 66: menos de 11h entre jornadas",
    "dias_seguidos": "Art. 67: mais de 6 dias seguidos",
    "desvio": "Fora do horário previsto",
    "almoco_curto": "Almoço menor que o previsto de 2h",
}
GRAVES = {"jornada_longa", "sem_intervalo", "interjornada", "dias_seguidos"}
INFORMATIVOS = {"folga_acima"}  # aparece para quem procura, mas não conta como problema


# os códigos que a Escala conta como repouso (REST em frontend/src/utils/jornada/motor.js); feriado e férias não
# entram. O sobreaviso (SA) é folga enquanto ninguém é acionado: com batida, foi folga trabalhada
FOLGAS = {"F", "FO", "FC", "FB", "SA"}


def folga_prevista(da_escala, previsto, base):
    """O dia era de folga? Quem diz é a Escala; sem ela, a planilha de batidas, onde a folga vem
    sem horário e com a jornada do dia zerada. Sem horário mas com jornada é turno sem horário
    preenchido, e o dia só do relógio (base None) não traz o previsto: nenhum dos dois é folga."""
    if da_escala:
        return da_escala["cod"] in FOLGAS
    return base == 0 and not any(previsto)


def hora(minutos):
    minutos = int(minutos) % 1440
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def duracao(minutos):
    sinal = "-" if minutos < 0 else ""
    minutos = abs(int(minutos))
    return f"{sinal}{minutos // 60}h{minutos % 60:02d}"


def trabalhado(batidas):
    """Soma dos pares entrada/saída; o último sem par não conta."""
    total = 0
    for i in range(0, len(batidas) - 1, 2):
        total += batidas[i + 1] - batidas[i]
    return total


def almoco_nao_batido(batidas, previsto):
    """Almoço previsto a descontar de um dia em que ele não foi batido. Mesma regra do ponto
    tratado (confere em 97% dos dias de 16/10 a 12/12/2026): sai inteiro quando a jornada
    passa por ele, ou quando a pessoa fez mais de 6h em outro horário; quem saiu ou entrou
    no meio do dia não tem desconto. Com quatro batidas ou mais (acionamento), sai quando um
    dos períodos passa por ele e nenhum intervalo da jornada tem tamanho de almoço (30 min a 3h). Com duas, mesma conta em sql_horas.HTRAB."""
    if len(batidas) < 2 or len(batidas) % 2 or not previsto or len(previsto) < 4 or not previsto[3] or previsto[1] == previsto[2]:
        return 0
    if len(batidas) > 2:
        fim_da_jornada = previsto[3] + (1440 if previsto[3] < previsto[0] else 0)
        if any(30 <= (volta - sai) % 1440 <= 180 and sai < fim_da_jornada for sai, volta in zip(batidas[1::2], batidas[2::2])):
            return 0  # almoçou, em outro horário
        return max(_almoco_do_periodo(par, previsto, False) for par in zip(batidas[::2], batidas[1::2]))
    return _almoco_do_periodo(batidas, previsto, True)


def _almoco_do_periodo(batidas, previsto, unico):
    entrada, saida = batidas
    s0, inicio, fim = previsto[:3]
    saida += 1440 if saida < entrada else 0
    inicio += 1440 if inicio < s0 else 0
    fim += 1440 if fim < s0 else 0
    passa = entrada <= inicio and saida >= fim
    fora = saida <= inicio or entrada >= fim
    return fim - inicio if passa or (unico and fora and saida - entrada > 360) else 0


def batidas_do_ponto(linha):
    """As batidas do dia. O turno do relógio que passa da meia-noite guarda a saída como hora
    do dia (02:00): aqui ela soma 1440, para não ir parar antes da entrada."""
    batidas = list(linha["batidas"] or [])
    if linha.get("origem") == "bruto":
        for i in range(1, len(batidas)):
            while batidas[i] < batidas[i - 1]:
                batidas[i] += 1440
    return batidas


def horas_do_ponto(linha, previsto):
    """htrab da linha de he_batidas; no dia que veio só do relógio, já sem o almoço não batido."""
    ht = linha["htrab"]
    if ht and linha.get("origem") == "bruto":
        ht -= almoco_nao_batido(linha["batidas"] or [], previsto)
    return ht


def horas(d):
    """O trabalhado do dia: o apurado ou, sem ele, a soma dos pares menos o almoço previsto que não foi batido."""
    if d.get("ht"):
        return d["ht"]
    return trabalhado(d["p"]) - almoco_nao_batido(d["p"], d.get("s"))


def _saida_da_vespera(anterior, atual, limites):
    """A primeira batida de 'atual' é a saída que falta em 'anterior' (que tem número ímpar)?
    De madrugada, sim. De manhã, só para quem fez a única entrada à noite (17:00 em diante) e
    está com o dia seguinte também ímpar: é o turno da noite, das 19:00 às 07:00."""
    a, b = anterior["p"], atual["p"]
    if len(a) % 2 == 0 or not b:
        return False
    if (anterior.get("bruto") or atual.get("bruto")) and b[0] + 1440 - a[0] >= TURNO_MAXIMO:
        return False
    if b[0] < limites["madrugada"]:
        return True
    return len(a) == 1 and a[0] >= ENTRADA_DA_NOITE and len(b) % 2 == 1 and b[0] < 720 and b[0] + 1440 - a[0] <= TURNO_DA_NOITE


def _noites_emendadas(dias, i):
    """Quantos dias depois de dias[i] têm a primeira batida como saída da véspera, e não como entrada?
    É quem entrou à tarde, saiu na manhã seguinte e voltou à noite: 12:53 | 08:59 19:50 | 07:50 18:27 | 01:47.
    Os dias do meio parecem jornadas fechadas, com número par de batidas, e só o último mostra que não são:
    ou começa com uma saída de madrugada sem entrada, ou o tratado contou a noite até ele, das 24:00 em
    diante. Sem uma das duas provas, o que houve foi batida esquecida, e nada muda: devolve 0."""
    n = 0
    while n < NOITES_EMENDADAS and i + n + 2 < len(dias):
        vespera, dia, seguinte = dias[i + n:i + n + 3]
        p, q = dia["p"], seguinte["p"]
        if any(d.get("bruto") for d in (vespera, dia, seguinte)) or seguinte["data"] - vespera["data"] != timedelta(days=2):
            return 0
        if len(p) != 2 or not 360 <= p[0] < min(720, vespera["p"][-1]) or p[1] < ENTRADA_DA_NOITE or not q:
            return 0
        if n and p[0] + 1440 - vespera["p"][-1] > TURNO_DA_NOITE:
            return 0
        n += 1
        if q[0] + 1440 - p[1] > TURNO_DA_NOITE:
            return 0
        depois = dias[i + n + 2]["p"] if i + n + 2 < len(dias) else []
        if q[0] < 360 and (len(q) % 2 or (q[1] >= 360 and depois and depois[0] < 360)):
            return n
        if len(q) % 2 and q[0] < 720 and abs((dia.get("ht") or 0) - (1440 - p[1])) <= 1 and (seguinte.get("ht") or 0) >= q[0] - 1:
            return n
    return 0


def _separar_repetida(anterior, atual, seguinte, limites):
    """A véspera do relógio guarda a saída depois da meia-noite, e o tratado repete essa mesma
    batida como a primeira do dia seguinte: ela só conta num dos dois. É a saída da véspera, a não
    ser que, de manhã, o tratado tenha o dia fechado a partir dela (07:00-18:00): aí é a entrada
    dele, e na véspera falta uma batida. Devolve o dia que mudou, ou None."""
    p, q = anterior["p"], atual["p"]
    if not anterior.get("bruto") or atual.get("bruto") or not q or q[0] + 1440 not in p:
        return None
    resto = q[1:]
    if q[0] >= limites["madrugada"] and len(resto) % 2 and not (
            seguinte and seguinte["data"] - atual["data"] == timedelta(days=1)
            and _saida_da_vespera({**atual, "p": resto}, seguinte, limites)):
        anterior.update(p=p[:p.index(q[0] + 1440)], ht=None)
        return anterior
    while resto and resto[0] + 1440 in p:  # acionamento inteiro depois da meia-noite
        resto = resto[1:]
    atual["p"] = resto
    if atual.get("ht"):  # sem as horas do pedaço que era da véspera
        ht = atual["ht"] - sum(max(b, 1440) - max(a, 1440) for a, b in zip(p[::2], p[1::2]))
        if len(resto) % 2:  # só a entrada: as horas valem se vão dela até a meia-noite
            ate_meia_noite = trabalhado([*resto, 1440])
            ht = ht if ate_meia_noite - ALMOCO_MAXIMO <= ht <= ate_meia_noite else 0
        atual["ht"] = max(ht, 0) if resto else 0
    return atual


def _continua_da_vespera(anterior, atual, limites):
    """O turno da véspera seguiu pela madrugada da folga? É o par de batidas que começa antes das
    06:00 e a menos de 2h da última saída: as horas são do dia em que o turno começou (Termo
    Aditivo, cl. 4ª, §7º), e a folga não foi trabalhada."""
    a, b = anterior["p"], atual["p"]
    return (bool(atual.get("folga")) and bool(a) and len(a) % 2 == 0 and len(b) >= 2 and b[0] < limites["madrugada"]
            and 0 <= b[0] + 1440 - a[-1] < limites["pausa_na_virada"])


def _passar_para_a_vespera(anterior, atual):
    entrada, saida = atual["p"][:2]
    anterior["p"] = [*anterior["p"], entrada + 1440, saida + 1440]
    atual["p"] = atual["p"][2:]
    if anterior.get("ht"):
        anterior["ht"] += saida - entrada
    if atual.get("bruto"):  # refeitas com as batidas que ficaram
        atual["ht"] = None
    elif atual.get("ht"):
        atual["ht"] = max(atual["ht"] - (saida - entrada), 0)


def resto_da_noite(r):
    """A jornada do dia que pode ser o pedaço, depois da meia-noite, da noite que começou na véspera
    (juntar_jornada_da_noite): o dia não tem horário de entrada, ou a jornada não cabe entre a entrada e
    a meia-noite (na segunda-feira a planilha traz o horário da semana, 19h, com as 7h da madrugada)."""
    entrada, base = (r["previsto"] or [0])[0] or 0, r["hbase"] or 0
    return base if not entrada or base > 1440 - entrada else 0


def juntar_jornada_da_noite(dias):
    """A planilha reparte a noite do vigia em dois dias, nas horas e na jornada prevista (19h às 7h:
    4h até a meia-noite e 7h depois). Se a saída passou para a véspera, a jornada vai junto; senão a
    noite inteira seria comparada só com o primeiro pedaço. Com mais de 12h somadas são duas jornadas,
    e a Escala ('da_escala') já traz a noite inteira num dia só. Muda os dias recebidos."""
    for anterior, atual in zip(dias, dias[1:]):
        base, resto = anterior.get("hb") or 0, atual.get("resto") or 0
        if (anterior["p"] and anterior["p"][-1] >= 1440 and not atual["p"] and not anterior.get("da_escala")
                and base and resto and base + resto <= NOITE_MAXIMA and atual["data"] - anterior["data"] == timedelta(days=1)):
            anterior["hb"] = base + resto
            if not atual.get("da_escala"):
                atual["hb"] = 0


def ajustar_viradas(dias, limites=LIMITES):
    """Jornada que vira a noite: a batida que fecha a véspera (_saida_da_vespera) passa para ela
    (soma 1440) e sai do dia seguinte. Vale também para o acionamento depois da jornada; o de antes
    dela, com entrada e saída na madrugada, fica no próprio dia, a não ser na folga, quando ele
    emenda na véspera (_continua_da_vespera). O ponto tratado corta as horas à
    meia-noite: o pedaço depois dela muda de dia junto com a batida."""
    ajustados = [{**d, "p": sorted(d["p"])} for d in dias]
    mudaram = {}
    emendas = 0  # quantos dias seguintes ainda começam com a saída da véspera (_noites_emendadas)
    for i, (anterior, atual, seguinte) in enumerate(zip(ajustados, ajustados[1:], [*ajustados[2:], None])):
        if atual["data"] - anterior["data"] != timedelta(days=1):
            continue
        if not emendas and len(anterior["p"]) == 1:
            emendas = _noites_emendadas(ajustados, i)
        if emendas:
            # o tratado leu estes dias como fechados: as horas dele não servem, e valem as das batidas
            emendas -= 1
            anterior["p"] = [*anterior["p"], atual["p"][0] + 1440]
            atual["p"] = atual["p"][1:]
            anterior["ht"] = atual["ht"] = None
            mudaram.update({id(anterior): anterior, id(atual): atual})
        elif mudou := _separar_repetida(anterior, atual, seguinte, limites):
            mudaram[id(mudou)] = mudou
        elif _saida_da_vespera(anterior, atual, limites):
            saida = atual["p"][0]
            anterior["p"] = anterior["p"] + [saida + 1440]
            atual["p"] = atual["p"][1:]
            if anterior.get("ht") and not anterior.get("bruto") and anterior["ht"] + saida <= trabalhado(anterior["p"]):
                anterior["ht"] += saida  # passando disso, o tratado já tinha contado a saída
            if atual.get("bruto"):  # as horas contavam a batida que saiu daqui
                atual["ht"] = None
            elif atual.get("ht"):
                atual["ht"] = max(atual["ht"] - saida, 0)
            mudaram.update({id(anterior): anterior, id(atual): atual})
        while _continua_da_vespera(anterior, atual, limites):
            _passar_para_a_vespera(anterior, atual)
            mudaram.update({id(anterior): anterior, id(atual): atual})
    for d in mudaram.values():
        if d.get("bruto") or not d["p"] or len(d["p"]) % 2:
            continue
        # as horas do tratado só servem se cabem nas batidas, com até 2h de almoço descontado
        periodos = trabalhado(d["p"])
        if d.get("ht") and not periodos - ALMOCO_MAXIMO <= d["ht"] <= periodos:
            d["ht"] = periodos - almoco_nao_batido(d["p"], d.get("s"))
    juntar_jornada_da_noite(ajustados)
    return ajustados


def alerta(codigo, detalhe):
    return {
        "codigo": codigo,
        "nivel": "grave" if codigo in GRAVES else "info" if codigo in INFORMATIVOS else "atencao",
        "texto": ARTIGOS[codigo],
        "detalhe": detalhe,
    }


def _jornada_maxima(d, limites):
    if d.get("reg12"):
        return limites["jornada_12x36"] + limites["tolerancia_marcacao"]
    return limites["jornada_max"]


def analisar(dias, limites=LIMITES, ajustados=False):
    """{data: [alertas]} de uma pessoa, com 'dias' em ordem de data ('ajustados' quando já passaram por ajustar_viradas)."""
    dias = dias if ajustados else ajustar_viradas(dias, limites)
    achados = {d["data"]: [] for d in dias}
    seguidos, anterior = 0, None

    for d in dias:
        p, s, base = d["p"], d.get("s") or [0, 0, 0, 0], d.get("hb")
        lista = achados[d["data"]]
        trabalhou = len(p) > 0
        emenda = anterior is not None and d["data"] - anterior["data"] == timedelta(days=1)
        seguidos = (seguidos + 1 if emenda else 1) if trabalhou else 0

        if not trabalhou:
            if (base or 0) > 0 or s[0] > 0:
                lista.append(alerta("sem_batida", "Previsto trabalhar e não há batidas."))
        else:
            if d.get("folga"):
                feito = f"trabalhou {duracao(horas(d))}, das {hora(p[0])} às {hora(p[-1])}" if len(p) % 2 == 0 else f"há batida às {hora(p[0])}"
                lista.append(alerta("folga_trabalhada", f"O dia era de folga e {feito}."))
            if len(p) % 2 == 1:
                lista.append(alerta("batida_impar", f"{len(p)} batida(s); falta a entrada ou a saída."))
            ht = horas(d)
            # os dois limites do art. 59 viram um alerta só: num dia de base 8h são o mesmo excesso
            passou = []
            if ht > _jornada_maxima(d, limites):
                passou.append(f"{duracao(ht)} trabalhadas (limite {'12h00 no 12x36' if d.get('reg12') else duracao(limites['jornada_max'])})")
            if base and ht - base > limites["extra_max_dia"]:
                passou.append(f"{duracao(ht - base)} além da jornada base de {duracao(base)} (limite {duracao(limites['extra_max_dia'])})")
            if passou:
                lista.append(alerta("jornada_longa", "; ".join(passou) + "."))
            if d.get("reg12"):
                pass  # 12x36: o intervalo pode ser concedido ou indenizado (cl. 9ª, §4º)
            elif len(p) >= 4:
                folga = p[2] - p[1]
                if ht > 360 and folga < limites["intervalo_min"]:
                    lista.append(alerta("intervalo_curto", f"Intervalo de {duracao(folga)}; o mínimo é {duracao(limites['intervalo_min'])}."))
                elif 240 < ht <= 360 and folga < limites["intervalo_curto"]:
                    lista.append(alerta("intervalo_curto", f"Intervalo de {duracao(folga)}; o mínimo é {duracao(limites['intervalo_curto'])}."))
            elif len(p) == 2 and ht > 360:
                descontado = max((p[1] - p[0]) - ht, 0)  # intervalo pré-assinalado
                if descontado < limites["intervalo_min"]:
                    lista.append(alerta("sem_intervalo", f"{duracao(ht)} seguidas; o intervalo descontado é de {duracao(descontado)}."))

            if seguidos > limites["dias_seguidos_max"]:
                lista.append(alerta("dias_seguidos", f"{seguidos}º dia seguido de trabalho."))

            if emenda and anterior["p"]:
                descanso = (1440 - anterior["p"][-1]) + p[0] if anterior["p"][-1] < 1440 else p[0] - (anterior["p"][-1] - 1440)
                if descanso < limites["interjornada_min"]:
                    lista.append(alerta("interjornada", f"{duracao(descanso)} entre as jornadas (mínimo {duracao(limites['interjornada_min'])})."))

            if len(p) >= 4 and s[2] - s[1] >= limites["almoco_previsto"]:
                almoco = p[2] - p[1]
                if almoco < limites["almoco_previsto"] - limites["tolerancia_almoco"]:
                    lista.append(alerta("almoco_curto", f"Almoço de {duracao(almoco)}; o previsto é {duracao(s[2] - s[1])}."))

            desvios = []
            if s[0] > 0:
                desvios.append(p[0] - s[0])
            if s[3] > 0 and len(p) % 2 == 0 and len(p) >= 2:
                desvios.append(p[-1] - s[3])
            if desvios and max(abs(x) for x in desvios) > limites["tolerancia_marcacao"]:
                partes = []
                if s[0] > 0:
                    partes.append(f"entrada {hora(p[0])} (previsto {hora(s[0])})")
                if s[3] > 0 and len(p) % 2 == 0:
                    partes.append(f"saída {hora(p[-1])} (previsto {hora(s[3])})")
                lista.append(alerta("desvio", "; ".join(partes) + "."))
        anterior = d
    return achados


def sequencia_final(dias, limites=LIMITES):
    """Dias seguidos trabalhados até o último dia informado."""
    dias = ajustar_viradas(dias, limites)
    n, proximo = 0, None
    for d in reversed(dias):
        if proximo is not None and proximo - d["data"] != timedelta(days=1):
            break
        if not d["p"]:
            break
        n += 1
        proximo = d["data"]
    return n


def sugestoes(dias, limites=LIMITES, proximo=None):
    """O que ajustar nos dias que vêm depois do último informado, para a
    pessoa não cair em regra da CLT. É proposta: quem aprova é o supervisor.
    'proximo' é o dia seguinte já na escala ({"s": previsto, "hb": base}): a
    entrada dele é a que vale; sendo folga, não há o que adiantar."""
    if not dias:
        return []
    dias = ajustar_viradas(dias, limites)
    ultimo = dias[-1]
    seguinte = ultimo["data"] + timedelta(days=1)
    lista = []

    n = sequencia_final(dias, limites)
    if n >= limites["dias_seguidos_max"]:
        lista.append({
            "data": seguinte.isoformat(), "tipo": "folga",
            "texto": f"Folga em {seguinte:%d/%m}",
            "motivo": f"Art. 67: {n} dias seguidos trabalhados; o próximo precisa ser de descanso.",
        })
    elif ultimo["p"]:
        fim = ultimo["p"][-1]
        cedo = (fim + limites["interjornada_min"]) % 1440
        habituais = sorted(d["s"][0] for d in dias if d.get("s") and d["s"][0] > 0)
        habitual = habituais[len(habituais) // 2] if habituais else None
        if proximo is not None:
            habitual = proximo["s"][0] if proximo.get("s") and proximo["s"][0] > 0 else None
        if habitual is not None and ((habitual - fim) % 1440 or 1440) < limites["interjornada_min"]:  # entra antes de 11h de descanso
            lista.append({
                "data": seguinte.isoformat(), "tipo": "entrada",
                "texto": f"Entrada em {seguinte:%d/%m} a partir de {hora(cedo)}",
                "motivo": f"Art. 66: a jornada terminou às {hora(fim)}; são 11h de descanso até a próxima.",
            })

    longas = sum(1 for d in dias[-5:] if horas(d) > _jornada_maxima(d, limites))
    if longas >= 3:
        lista.append({
            "data": seguinte.isoformat(), "tipo": "jornada",
            "texto": "Reduzir a jornada dos próximos dias",
            "motivo": f"Art. 59: {longas} dos últimos 5 dias passaram de {'12h' if ultimo.get('reg12') else '10h'}.",
        })
    return lista


ALERTAS_DA_ESCALA = {"jornada_longa", "interjornada", "dias_seguidos"}


def analisar_escala(dias, limites=LIMITES):
    """Os alertas da CLT sobre a escala PLANEJADA, para revisar antes de o dia
    chegar. 'dias' em ordem: [{"data", "s": previsto do ponto, "hb": minutos}].
    O previsto vira batidas (entrada e saída, com o intervalo quando há) e passa
    pelas mesmas regras; ficam só as que cabem ao planejamento: jornada acima de
    10h, menos de 11h entre jornadas e mais de 6 dias seguidos. Intervalo e
    desvio dependem do ponto batido."""
    simulados = []
    for d in dias:
        s = d["s"]
        if d["hb"] and s[0]:
            p = [s[0], s[1], s[2], s[3]] if s[1] and s[2] else [s[0], s[3]]
        else:
            p = []
        simulados.append({"data": d["data"], "p": p, "s": s, "hb": d["hb"], "ht": d["hb"] or None,
                          "reg12": d.get("reg12")})
    achados = analisar(simulados, limites)
    return {data: [a for a in lista if a["codigo"] in ALERTAS_DA_ESCALA] for data, lista in achados.items()}
