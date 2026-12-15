"""Programação automática das férias.

Distribui o início das férias de quem ainda não tem férias marcadas, sem passar da
cota de cada mês. A cota é a da linha "Programação" da tela (total do grupo ÷ 12;
os 12 meses somam o total). O grupo é o supervisor + o tipo de função: o supervisor
que precisa folgar 1 motorista por mês não pode ficar com 4 no mesmo mês.

Regras:
- só entra quem tem data limite e ainda não tem férias marcadas dentro do prazo;
- o início é sempre uma segunda-feira (art. 134, §3º da CLT veda começar nos 2 dias
  que antecedem o repouso semanal) e com pelo menos 30 dias de aviso (art. 135);
- o mês ideal é o da data limite menos 30 dias; se estiver cheio, tenta adiantar
  (mês anterior) e adiar (mês seguinte), mais perto primeiro, sempre começando até a
  data limite;
- quem não cabe em nenhum mês fica no mês menos cheio e vai marcado "acima da cota".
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


def _ordem(ideal, meses):
    """Do mês ideal para fora: ele, o anterior, o seguinte, dois antes, dois depois..."""
    indice = {m: i for i, m in enumerate(meses)}
    base = indice.get(ideal, 0)
    saida, d = [], 0
    while len(saida) < len(meses):
        for i in ((base,) if d == 0 else (base - d, base + d)):
            if 0 <= i < len(meses) and meses[i] not in saida:
                saida.append(meses[i])
        d += 1
    return saida


def programar(pessoas, hoje):
    """pessoas: dicts com chapa, nome, supervisor, grupo_funcao, ferias{situacao, limite} e
    lancamentos [[saída, volta], ...]. Devolve (propostas, sem_data_limite)."""
    grupos = {}
    for p in pessoas:
        grupos.setdefault((p.get("supervisor") or "", p.get("grupo_funcao") or ""), []).append(p)

    minimo = hoje + timedelta(days=AVISO)
    propostas, sem_limite = [], []
    for (supervisor, funcao), membros in grupos.items():
        total = len(membros)
        uso = {}
        for p in membros:  # o que já está marcado ocupa a cota do mês
            for saida, _ in p.get("lancamentos") or []:
                ano, mes = int(saida[:4]), int(saida[5:7])
                uso[(ano, mes)] = uso.get((ano, mes), 0) + 1

        pendentes = []
        for p in membros:
            situacao = (p.get("ferias") or {}).get("situacao")
            if situacao in ("programada", "em_ferias"):
                continue
            limite = (p.get("ferias") or {}).get("limite")
            if not limite:
                sem_limite.append(p["chapa"])
                continue
            pendentes.append((date.fromisoformat(limite), p["chapa"], p))
        pendentes.sort(key=lambda x: (x[0], x[1]))  # os mais urgentes escolhem primeiro

        for limite, _, p in pendentes:
            primeiro = date(minimo.year, minimo.month, 1)
            fim_da_janela = max(limite, minimo)
            meses = list(_meses(primeiro, fim_da_janela))
            ideal_dia = max(limite - timedelta(days=AVISO), minimo)
            ideal = (ideal_dia.year, ideal_dia.month)
            if ideal not in meses:
                ideal = meses[-1]

            escolhido, acima = None, False
            candidatos = []
            for ano, mes in _ordem(ideal, meses):
                inicio = _inicio_no_mes(ano, mes, minimo, limite if limite >= minimo else None)
                if inicio is None:
                    continue
                folga = cota_do_mes(total, mes) - uso.get((ano, mes), 0)
                candidatos.append((ano, mes, inicio, folga))
                if folga > 0:
                    escolhido = (ano, mes, inicio)
                    break
            if escolhido is None and candidatos:  # ninguém cabe: o mês menos cheio, avisando
                ano, mes, inicio, _ = max(candidatos, key=lambda c: c[3])
                escolhido, acima = (ano, mes, inicio), True
            if escolhido is None:
                continue
            ano, mes, inicio = escolhido
            uso[(ano, mes)] = uso.get((ano, mes), 0) + 1
            propostas.append({
                "chapa": p["chapa"], "nome": p.get("nome") or "", "supervisor": supervisor, "grupo": funcao,
                "inicio": inicio.isoformat(), "fim": (inicio + timedelta(days=DIAS_DE_FERIAS - 1)).isoformat(),
                "limite": limite.isoformat(), "acima_da_cota": acima, "atrasada": limite < minimo,
            })
    propostas.sort(key=lambda x: (x["inicio"], x["nome"]))
    return propostas, sorted(sem_limite)
