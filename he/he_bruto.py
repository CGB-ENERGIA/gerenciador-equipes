"""Ponto bruto (arquivo AFD do relógio, Portaria 671) para as Horas Extras.

A leitura do arquivo é no navegador (frontend/src/utils/he/afd.js); aqui, só funções
puras: agrupar as marcações em turnos e montar a linha do dia
no mesmo formato da planilha de batidas (he_regras.normalizar_batida). O dia de um
turno é o do início dele, mesmo que a saída passe da meia-noite.

O bruto entra em he_batidas como 'bruto' (provisório) só onde ainda não há o tratado;
quando o tratado do dia chega, ele substitui e a diferença fica em he_ajustes."""

from datetime import timedelta

from he import he_regras as regras

# Medidos contra o ponto tratado de 16/11 a 15/12/2026: acertam o mesmo dia em cerca de três
# quartos dos dias (as demais diferenças são ajustes feitos no tratado).
# só a entrada marcada: a saída ainda é dele até este intervalo (turnos de 12 a 13 horas)
LIMITE_SO_ENTRADA = timedelta(hours=16)
# turno com outras marcações em número ímpar: a próxima ainda é dele até este intervalo
LIMITE_TURNO_ABERTO = timedelta(hours=10)
# turno com as marcações em par: a próxima ainda é dele (volta do almoço) até este intervalo
LIMITE_VOLTA_INTERVALO = timedelta(hours=5)
# um turno inteiro nunca passa disto desde a primeira marcação
LIMITE_TURNO_TOTAL = timedelta(hours=20)
# duas marcações com até este intervalo são o mesmo toque duplicado
DUPLICADA = timedelta(minutes=2)
# turno aberto que recebe uma marcação depois de tanto tempo: se ela já tem par logo adiante,
# ela abre o turno seguinte (a marcação que faltava era do turno anterior)
ABRE_NOVO_APOS = timedelta(hours=10)
ABRE_NOVO_SE_PAR_EM = timedelta(hours=8)
# marcação com hora muito depois da gravação não existe: data errada do relógio ou lançamento manual
FOLGA_FUTURO = timedelta(hours=12)

def marcacao_valida(marcada, gravada):
    """False para marcação com data/hora depois da gravação (não pode ter acontecido)."""
    return marcada <= gravada + FOLGA_FUTURO


def agrupar_turnos(marcas):
    """Lista de turnos (cada um, a lista de datetimes em ordem) de uma pessoa."""
    unicas = []
    for t in sorted(set(marcas)):
        if not unicas or t - unicas[-1] > DUPLICADA:
            unicas.append(t)
    turnos = []
    for i, t in enumerate(unicas):
        if turnos:
            atual = turnos[-1]
            intervalo, n = t - atual[-1], len(atual)
            if n % 2:
                limite = LIMITE_SO_ENTRADA if n == 1 else LIMITE_TURNO_ABERTO
            else:
                limite = LIMITE_VOLTA_INTERVALO
            cabe = intervalo < limite and t - atual[0] < LIMITE_TURNO_TOTAL
            if cabe and n % 2 and intervalo >= ABRE_NOVO_APOS:
                seguinte = unicas[i + 1] if i + 1 < len(unicas) else None
                if seguinte and seguinte - t <= ABRE_NOVO_SE_PAR_EM:
                    cabe = False
            if cabe:
                atual.append(t)
                continue
        turnos.append([t])
    return turnos


def _minutos_do_dia(t):
    return t.hour * 60 + t.minute


def linha_do_turno(chapa, nome, funcao, turno):
    """Linha no formato de normalizar_batida, ou None se não passar na validação.
    htrab só existe com marcações em par; o previsto e as horas da jornada vêm da Escala."""
    pares = len(turno) % 2 == 0
    htrab = None
    if pares:
        htrab = sum(int((turno[i + 1] - turno[i]).total_seconds() // 60) for i in range(0, len(turno), 2))
    return regras.normalizar_batida({
        "chapa": chapa, "data": turno[0].date().isoformat(), "nome": nome, "funcao": funcao,
        "p": [_minutos_do_dia(t) for t in turno][:10], "s": [0, 0, 0, 0],
        "ht": htrab, "hb": None, "x": {},
    })

