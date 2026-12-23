"""Ponto bruto (arquivo AFD do relógio, Portaria 671) para as Horas Extras.

A leitura do arquivo é no navegador (frontend/src/utils/he/afd.js); aqui, só funções
puras: agrupar as marcações em turnos e montar a linha do dia
no mesmo formato da planilha de batidas (he_regras.normalizar_batida). O dia de um
turno é o do início dele, mesmo que a saída passe da meia-noite.

O tratado tem prioridade: o bruto entra em he_batidas como 'bruto' (provisório) só onde
ele ainda não fechou o dia (tratado_incompleto); quando fecha, ele substitui e a
diferença fica em he_ajustes."""

from datetime import date, datetime, time, timedelta
from difflib import SequenceMatcher

from he import he_regras as regras
from ponto.ponto_regras import LIMITES, TURNO_MAXIMO

# Medidos contra o ponto tratado de 16/11 a 15/12/2026: as batidas saem idênticas em
# cerca de 88% dos dias (as demais diferenças são ajustes feitos no tratado).
# só a entrada marcada: a saída ainda é dele até este intervalo (turnos de 12 a 13 horas)
LIMITE_SO_ENTRADA = timedelta(hours=16)
# turno com outras marcações em número ímpar: a próxima ainda é dele até este intervalo
LIMITE_TURNO_ABERTO = timedelta(hours=10)
# turno com as marcações em par: a próxima ainda é dele (volta do almoço) até este intervalo
LIMITE_VOLTA_INTERVALO = timedelta(hours=5)
# um turno inteiro nunca passa disto desde a primeira marcação
LIMITE_TURNO_TOTAL = timedelta(minutes=TURNO_MAXIMO)
# duas marcações com até este intervalo são o mesmo toque duplicado
DUPLICADA = timedelta(minutes=2)
# turno aberto que recebe uma marcação depois de tanto tempo: se ela já tem par logo adiante,
# ela abre o turno seguinte (a marcação que faltava era do turno anterior)
ABRE_NOVO_APOS = timedelta(hours=10)
ABRE_NOVO_SE_PAR_EM = timedelta(hours=8)
# marcação antes desta hora, com a véspera sem par, é a saída da véspera (mesma regra do Ponto Diário)
MADRUGADA = timedelta(minutes=LIMITES["madrugada"])
# marcação com hora muito depois da gravação não existe: data errada do relógio ou lançamento manual
FOLGA_FUTURO = timedelta(hours=12)


def tratado_incompleto(batidas, htrab):
    """O tratado ainda não fechou o dia: nenhuma batida, ou número ímpar delas sem hora apurada.
    Ímpar com horas é turno da noite (a saída fica no dia seguinte). Mesma regra do SQL."""
    return not batidas or (len(batidas) % 2 == 1 and not htrab)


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
            if (n % 2 and t.date() - atual[0].date() == timedelta(days=1) and t - datetime.combine(t.date(), time()) < MADRUGADA
                    and t - atual[0] < LIMITE_TURNO_TOTAL):
                cabe = True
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


# ------------------------------------------------------------
# Sugestão de chapa para quem não foi ligado sozinho
# ------------------------------------------------------------

# semelhança mínima entre o nome do relógio e o do ponto (1 = igual)
SEMELHANCA_MINIMA = 0.8


def ligar_por_nome(pendentes, fontes, ligadas):
    """[{cpf, chapa}] de quem tem uma chapa só com o mesmo nome, no ponto tratado ou no
    cadastro ('fontes' é [{chapa, nome}] dos dois). Nome repetido, em chapas ou em CPFs, e
    chapa que já é de outro CPF ficam para a pessoa resolver."""
    chapas, cpfs = {}, {}
    for x in fontes:
        chapas.setdefault(regras.normalizar_nome(x["nome"]), set()).add(x["chapa"])
    for x in pendentes:
        cpfs.setdefault(regras.normalizar_nome(x["nome"]), []).append(x["cpf"])
    achados = []
    for nome, lista in cpfs.items():
        candidatas = chapas.get(nome, set()) if nome else set()
        if len(lista) == 1 and len(candidatas) == 1 and not candidatas & ligadas:
            achados.append({"cpf": lista[0], "chapa": next(iter(candidatas))})
    return achados


def sugerir_chapas(pendentes, ponto, ligadas):
    """{cpf: {chapa, nome, motivo}} para a pessoa conferir; nada é ligado sozinho.

    'pendentes' é [{cpf, nome}]; 'ponto' é [{chapa, nome, data}] com o último dia de cada
    chapa (ou a admissão, com 'cadastro': True, de quem ainda não tem ponto); 'ligadas' são as chapas que já têm CPF (não são sugeridas de novo)."""
    por_nome = {}
    for x in ponto:
        nome = regras.normalizar_nome(x["nome"])
        if nome and x["chapa"] not in ligadas:
            por_nome.setdefault(nome, []).append(x)
    # só compara quem tem o primeiro ou o último nome em comum
    por_ponta = {}
    for nome in por_nome:
        partes = nome.split()
        for ponta in {partes[0], partes[-1]}:
            por_ponta.setdefault(ponta, set()).add(nome)

    sugestoes = {}
    for pessoa in pendentes:
        nome = regras.normalizar_nome(pessoa["nome"])
        if not nome:
            continue
        motivo = "mesmo nome, chapa mais recente"
        achado = nome if nome in por_nome else None
        if not achado:
            motivo = "nome parecido"
            partes = nome.split()
            candidatos = por_ponta.get(partes[0], set()) | por_ponta.get(partes[-1], set())
            notas = sorted(((SequenceMatcher(None, nome, x).ratio(), x) for x in candidatos), reverse=True)
            if notas and notas[0][0] >= SEMELHANCA_MINIMA:
                achado = notas[0][1]
        if achado:
            melhor = max(por_nome[achado], key=lambda x: (x["data"], x["chapa"]))
            sugestoes[pessoa["cpf"]] = {"chapa": melhor["chapa"], "nome": melhor["nome"],
                                        "motivo": motivo + (" (cadastro de Colaboradores)" if melhor.get("cadastro") else "")}
    return sugestoes


# ------------------------------------------------------------
# Troca de chapa: a mesma pessoa (CPF) com chapas diferentes ao longo do tempo
# ------------------------------------------------------------

def chapa_do_dia(dia, atual, anteriores):
    """A chapa que valia no dia (AAAA-MM-DD). 'anteriores' é [{chapa, ate}]."""
    for x in sorted(anteriores or [], key=lambda x: x["ate"]):
        if dia <= x["ate"]:
            return x["chapa"]
    return atual


def registrar_troca(anteriores, antiga, nova, desde):
    """'anteriores' com a chapa antiga valendo até a véspera de 'desde'."""
    vespera = (date.fromisoformat(desde) - timedelta(days=1)).isoformat()
    outras = [x for x in anteriores or [] if x["chapa"] not in (antiga, nova)]
    return sorted([*outras, {"chapa": antiga, "ate": vespera}], key=lambda x: x["ate"])


def possiveis_trocas(ligados, ponto):
    """Quem já tem chapa e aparece no ponto tratado, com o mesmo nome, em outra que
    ninguém explicou: [{cpf, nome, antiga, nova, desde, antiga_ate, juntas}]. É só um
    aviso (pode ser homônimo); a pessoa confirma ou recusa.

    'ligados' é [{cpf, chapa, anteriores, recusadas}]; 'ponto' é [{chapa, nome, primeiro, data}]
    com o primeiro e o último dia tratado de cada chapa."""
    ficha, por_nome, em_uso = {}, {}, set()
    for x in ponto:
        nome = regras.normalizar_nome(x["nome"])
        ficha[x["chapa"]] = nome
        if nome:
            por_nome.setdefault(nome, []).append(x)
    for p in ligados:
        em_uso |= {p["chapa"], *(x["chapa"] for x in p.get("anteriores") or [])}

    avisos = []
    for p in ligados:
        recusadas = set(p.get("recusadas") or [])
        # da mais antiga para a mais nova, sem as recusadas
        fila = sorted((x for x in por_nome.get(ficha.get(p["chapa"]), []) if x["chapa"] not in recusadas),
                      key=lambda x: (x["data"], x["primeiro"], x["chapa"]))
        atual = next((i for i, x in enumerate(fila) if x["chapa"] == p["chapa"]), None)
        novas = [i for i, x in enumerate(fila) if x["chapa"] not in em_uso]
        if atual is None or not novas:
            continue
        # uma por vez, a mais próxima da atual; as outras aparecem depois desta
        i = min(novas, key=lambda i: abs(i - atual))
        antiga, nova = (fila[atual], fila[i]) if i > atual else (fila[i], fila[i + 1])
        avisos.append({
            "cpf": p["cpf"], "nome": nova["nome"], "outra": fila[i]["chapa"],
            "antiga": antiga["chapa"], "nova": nova["chapa"],
            "desde": nova["primeiro"], "antiga_ate": antiga["data"],
            "juntas": antiga["data"] >= nova["primeiro"],
        })
    return sorted(avisos, key=lambda x: x["nome"])
