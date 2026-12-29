"""As folgas de cada mês do calendário: as programadas na Escala, o mínimo do mês e as já tiradas.

Quem diz que o dia é de folga é a Escala, seja feriado ou não. O mínimo é de 2 folgas a cada 7 dias,
arredondado para cima: 9 nos meses de 30 e 31 dias e 8 em fevereiro. Férias e afastamento diminuem
os dias do mês, e dezembro de 2026 vale desde o dia 16, quando a Escala começa; nesses meses
incompletos, o do plantão arredonda para baixo. É a conta da tela Escala (evalEmp0 em
frontend/src/utils/jornada/motor.js).
"""

import calendar
from datetime import date, timedelta

from jornada.escala_prevista import INICIO_PREVISTO_ESCALA
from ponto import ponto_regras as regras

AUSENTE = {"FER", "AF", "DES"}
SEM_ESCALA = {"BR", "?"}  # dia em branco: ainda não dá para dizer que falta folga
MESES = ("Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
         "Setembro", "Outubro", "Novembro", "Dezembro")


def meses(de, ate):
    """[(primeiro, último dia)] de cada mês com algum dia entre 'de' e 'ate', a partir do início da Escala."""
    saida, dia = [], max(de, INICIO_PREVISTO_ESCALA)
    while dia <= ate:
        ultimo = dia.replace(day=calendar.monthrange(dia.year, dia.month)[1])
        saida.append((max(dia.replace(day=1), INICIO_PREVISTO_ESCALA), ultimo))
        dia = ultimo + timedelta(days=1)
    return saida


def fim_da_reposicao(fim):
    """A folga trabalhada num mês pode ser reposta até o fim do mês seguinte."""
    return fim + timedelta(days=calendar.monthrange((fim + timedelta(days=1)).year, (fim + timedelta(days=1)).month)[1])


def _a_mais_no_mes_seguinte(escala_da_pessoa, bateu, fim):
    """Quantas folgas o mês seguinte tem além das que o ciclo da pessoa já dava: são as reposições."""
    a_mais, d = 0, fim
    while d < fim_da_reposicao(fim):
        d += timedelta(days=1)
        e = escala_da_pessoa.get(d) or {}
        do_ciclo = e.get("base") in regras.FOLGAS
        if e.get("cod") in regras.FOLGAS:
            a_mais += not do_ciclo and d not in bateu
        elif do_ciclo and e.get("trabalha"):
            a_mais -= 1  # trocou a folga de dia: a nova não é reposição
    return max(0, a_mais)


def conta(escala_da_pessoa, bateu, de, fim, ate):
    """As folgas do mês que vai de 'de' a 'fim'. 'bateu' são os dias com batida e 'ate', até que
    dia conferir se a folga foi tirada; as de depois dele ainda estão por vir."""
    codigos = {}
    for n in range((fim - de).days + 1):
        d = de + timedelta(days=n)
        codigos[d] = (escala_da_pessoa.get(d) or {}).get("cod") or "?"
    programadas = [d for d, c in codigos.items() if c in regras.FOLGAS]
    ate_a_data = [d for d in programadas if ate and d <= ate]
    trabalhadas = [d for d in ate_a_data if d in bateu]
    no_mes = sum(c not in AUSENTE for c in codigos.values())
    incompleto = de.day > 1 or no_mes < len(codigos)
    gira = any((escala_da_pessoa.get(d) or {}).get("gira") for d in codigos)
    minimo = 2 * no_mes // 7 if incompleto and gira else -(-2 * no_mes // 7)
    deve = min(len(trabalhadas), max(0, minimo - len(programadas) + len(trabalhadas)))
    repostas = min(deve, _a_mais_no_mes_seguinte(escala_da_pessoa, bateu, fim)) if deve else 0
    return {
        "mes": f"{fim:%Y-%m}", "programadas": len(programadas), "minimo": minimo,
        "deve": deve - repostas, "repostas": repostas,
        "tiradas": len(ate_a_data) - len(trabalhadas), "ate_a_data": len(ate_a_data),
        "trabalhadas": [d.isoformat() for d in trabalhadas],
        "incompleta": any(c in SEM_ESCALA for c in codigos.values()),
    }


def _folgas(n):
    return f"{n} folga" + ("" if n == 1 else "s")


def alertas(c):
    """Os alertas de uma conta. Folga trabalhada só alerta quando as já tiradas e as que ainda estão
    programadas no mês não chegam ao mínimo e o mês seguinte não traz a reposição: com ela marcada,
    não há o que cobrar."""
    nome, saida = MESES[int(c["mes"][5:]) - 1], []
    programadas = f"{nome}: {_folgas(c['programadas'])} na escala; o mínimo é {c['minimo']}."
    falta = c["minimo"] - c["programadas"]
    if falta > 0 and not c["incompleta"]:
        saida.append(regras.alerta("folga_abaixo", f"{programadas} Falta programar {falta}."))
    if falta < 0:
        saida.append(regras.alerta("folga_acima", f"{programadas} {'É' if falta == -1 else 'São'} {-falta} a mais."))
    ficam = c["programadas"] - len(c["trabalhadas"])
    if c["deve"]:
        quais = ", ".join(f"{date.fromisoformat(d):%d/%m}" for d in c["trabalhadas"])
        saida.append(regras.alerta(
            "menos_folga", f"{nome}: trabalhou na folga de {quais}. Com as já tiradas e as que ainda estão "
                           f"programadas, o mês fica com {_folgas(ficam)}; o mínimo é {c['minimo']}. "
                           f"Falta programar a reposição de {c['deve']}."))
    return [{**a, "mes": c["mes"]} for a in saida]
