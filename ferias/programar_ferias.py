"""Programação automática das férias.

Distribui o início das férias de quem ainda não tem férias marcadas, sem passar da
cota de cada mês. A cota é a da linha "Programação" da tela (total do grupo ÷ 12;
os 12 meses somam o total). O grupo é o supervisor + o tipo de função: o supervisor
que precisa folgar 1 motorista por mês não pode ficar com 4 no mesmo mês.

Regras:
- só entra quem tem data limite e ainda não tem férias marcadas dentro do prazo;
- férias já marcadas (à mão ou por uma rodada anterior), em curso ou futuras, são respeitadas:
  quem tem uma não recebe outra, mesmo que ela caia depois da data limite;
- o início é sempre uma segunda-feira (art. 134, §3º da CLT veda começar nos 2 dias
  que antecedem o repouso semanal) e com pelo menos 30 dias de aviso (art. 135);
- o último dia para sair é 30 dias antes da data limite; o primeiro, quando o período
  aquisitivo está completo (12 meses antes da data limite);
- dentro dessa janela, a curva de saídas fica a mais suave possível: o mês com menos
  saídas do grupo, depois o menos cheio no total e, no empate, o mais perto do prazo;
- quem não tem mais janela sai na primeira segunda possível e vai marcado "atrasada".
Função pura: não lê nem grava no banco.
"""

from datetime import date, timedelta

DIAS_DE_FERIAS = 30
AVISO = 30  # dias de antecedência mínima para começar


def cota_do_mes(total, mes):
    """Igual à tela (cotaDoMes): o total do grupo dividido pelos 12 meses, e os 12 somam o total."""
    arredondar = lambda x: int(x + 0.5)  # Math.round do JavaScript
    return arredondar(total * mes / 12) - arredondar(total * (mes - 1) / 12)


def _mes_seguinte(ano, mes):
    return (ano + 1, 1) if mes == 12 else (ano, mes + 1)


def _meses(de, ate):
    ano, mes = de.year, de.month
    while (ano, mes) <= (ate.year, ate.month):
        yield ano, mes
        ano, mes = _mes_seguinte(ano, mes)


def _segunda(minimo, maximo):
    """A primeira segunda-feira entre as datas; sem segunda, a primeira terça a quinta."""
    dia = minimo
    candidata = None
    while dia <= maximo:
        if dia.weekday() == 0:
            return dia
        if candidata is None and dia.weekday() in (1, 2, 3):
            candidata = dia
        dia += timedelta(days=1)
    return candidata


def _inicio_no_mes(ano, mes, minimo, limite):
    primeiro = date(ano, mes, 1)
    ultimo = _mes_seguinte(ano, mes)
    ultimo = date(*ultimo, 1) - timedelta(days=1)
    de = max(primeiro, minimo)
    ate = min(ultimo, limite) if limite else ultimo
    return _segunda(de, ate) if de <= ate else None


def _um_ano_antes(dia):
    try:
        return dia.replace(year=dia.year - 1)
    except ValueError:  # 29 de fevereiro
        return dia.replace(year=dia.year - 1, day=28)


def programar(pessoas, hoje):
    """pessoas: dicts com chapa, nome, supervisor, grupo_funcao, ferias{situacao, limite} e
    lancamentos [[saída, volta], ...]. Devolve (propostas, sem_data_limite)."""
    grupos = {}
    for p in pessoas:
        grupos.setdefault((p.get("supervisor") or "", p.get("grupo_funcao") or ""), []).append(p)

    minimo = hoje + timedelta(days=AVISO)
    do_grupo, geral = {}, {}  # quantas saídas em cada mês
    pendentes, sem_limite = [], []
    for chave, membros in grupos.items():
        uso = do_grupo[chave] = {}
        for p in membros:  # o que já está marcado entra na curva
            for saida, _ in p.get("lancamentos") or []:
                mes = (int(saida[:4]), int(saida[5:7]))
                uso[mes] = uso.get(mes, 0) + 1
                geral[mes] = geral.get(mes, 0) + 1
        for p in membros:
            ferias = p.get("ferias") or {}
            if ferias.get("situacao") in ("programada", "em_ferias"):
                continue
            if any(saida >= hoje.isoformat() or volta > hoje.isoformat() for saida, volta in p.get("lancamentos") or []):
                continue  # já tem férias marcadas: a marcação existente vale
            if not ferias.get("limite"):
                sem_limite.append(p["chapa"])
                continue
            pendentes.append((date.fromisoformat(ferias["limite"]), p.get("nome") or "", p["chapa"], chave, p))
    pendentes.sort(key=lambda x: x[:3])  # quem vence primeiro escolhe primeiro

    propostas = []
    for limite, _, _, chave, p in pendentes:
        uso, total = do_grupo[chave], len(grupos[chave])
        # o último dia para sair é 30 dias antes da data limite; o primeiro é quando o período está completo
        ultimo = limite - timedelta(days=AVISO)
        primeiro = max(minimo, _um_ano_antes(limite) + timedelta(days=1))
        candidatos = []
        if primeiro <= ultimo:
            for ano, mes in _meses(primeiro, ultimo):
                inicio = _inicio_no_mes(ano, mes, primeiro, ultimo)
                if inicio:
                    candidatos.append(((ano, mes), inicio))
        fora_do_prazo = not candidatos
        if fora_do_prazo:  # vencida ou em cima da hora: a primeira segunda possível
            inicio = minimo + timedelta(days=(7 - minimo.weekday()) % 7)
            candidatos = [((inicio.year, inicio.month), inicio)]
        # curva suave: o mês com menos saídas do grupo, depois o de maior necessidade,
        # depois o menos cheio no total e, no empate, o mais perto do prazo
        mes, inicio = min(candidatos, key=lambda c: (
            uso.get(c[0], 0), -cota_do_mes(total, c[0][1]), geral.get(c[0], 0), -c[1].toordinal()))
        acima = uso.get(mes, 0) >= max(1, cota_do_mes(total, mes[1]))
        uso[mes] = uso.get(mes, 0) + 1
        geral[mes] = geral.get(mes, 0) + 1
        propostas.append({
            "chapa": p["chapa"], "nome": p.get("nome") or "", "supervisor": chave[0], "grupo": chave[1],
            "inicio": inicio.isoformat(), "fim": (inicio + timedelta(days=DIAS_DE_FERIAS - 1)).isoformat(),
            "limite": limite.isoformat(), "acima_da_cota": acima, "atrasada": fora_do_prazo,
        })
    propostas.sort(key=lambda x: (x["inicio"], x["nome"]))
    return propostas, sorted(sem_limite)
