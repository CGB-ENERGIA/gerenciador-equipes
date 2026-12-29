"""Horas Extras: os dias que a conta simples (duas ou quatro batidas) não resolve.

    saída depois da meia-noite   07:45 | 01:12          a saída é da véspera
    acionamento após a jornada   07:45 18:00 23:33 | 01:12   conta na véspera
    acionamento antes da jornada 07:45 18:00 | 01:12 03:13   conta no dia seguinte

Quem decide de que dia é a batida é ponto_regras.ajustar_viradas, a mesma regra do
Ponto Diário. Aqui o dia refeito é repartido em entrada, almoço e saída, e segue para o
SQL (sql_horas._pontos) no lugar do que está gravado: nada muda em he_batidas.
Só funções puras.
"""

from datetime import date

from ponto import ponto_regras as regras


def repartir(batidas, previsto, saldo):
    """{e, a, z, l}: extra da entrada, do almoço e da saída (somam o saldo do dia) e a duração do
    almoço feito (ou None). O acionamento antes da jornada entra na entrada; o de depois, na saída."""
    s0, s1, s2, s3 = (list(previsto or []) + [0, 0, 0, 0])[:4]
    fim = s3 or s2 or s1
    if saldo is None or not s0:
        return {"e": 0, "a": 0, "z": saldo or 0, "l": None}
    fim += 1440 if fim < s0 else 0
    inicio_almoco = s1 + (1440 if s1 < s0 else 0)
    fim_almoco = s2 + (1440 if s2 < s0 else 0)
    pares = list(zip(batidas[::2], batidas[1::2]))
    antes = [p for p in pares if p[1] <= s0]
    jornada = [p for p in pares if p[1] > s0 and p[0] < fim]
    entrada = sum(b - a for a, b in antes) + (s0 - jornada[0][0] if jornada else 0)
    almoco = duracao = None
    if s3 and s1 and s2:
        # o almoço é o intervalo que cai no horário previsto para ele
        for (_, sai), (volta, _) in zip(jornada, jornada[1:]):
            if sai < fim_almoco and volta > inicio_almoco and (duracao is None or volta - sai > duracao):
                duracao = volta - sai
        if duracao is not None and not regras.almoco_nao_batido(batidas, previsto):
            almoco = fim_almoco - inicio_almoco - duracao
    return {"e": entrada, "a": almoco or 0, "z": saldo - entrada - (almoco or 0), "l": duracao}


def _precisa(antes, depois, desconto):
    """O dia mudou de batidas ou de jornada, ou tem acionamento, ou o relógio não descontou o almoço dele."""
    n = len(depois["p"])
    if antes["p"] != depois["p"] or antes["hb"] != depois["hb"]:
        return True
    if n < 4 or n % 2:
        return False
    s = depois["s"]
    fim = s[3] or s[2] or s[1]
    fim += 1440 if fim < s[0] else 0
    fora = bool(s[0]) and (depois["p"][1] <= s[0] or depois["p"][-2] >= fim)
    return n >= 6 or fora or desconto


def refazer(linhas, previstos):
    """Os dias refeitos: [{c: chapa, d: dia, p: batidas, ht, e, a, z, l, hb}], na forma que o SQL recebe.
    'linhas' são as de he_batidas (chapa, data, batidas, previsto, htrab, hbase, origem) e 'previstos'
    é {(chapa sem zeros, 'AAAA-MM-DD'): dia da Escala}, que vale mais que o previsto da planilha.
    Sem e/a/z, o dia ficou sem batidas ou com número ímpar delas. 'hb' só vem quando a jornada mudou."""
    por_chapa = {}
    for r in linhas:
        data = r["data"] if isinstance(r["data"], date) else date.fromisoformat(str(r["data"])[:10])
        e = previstos.get((str(r["chapa"]).lstrip("0"), data.isoformat()))
        s = [e["s0"], e["s1"], e["s2"], e["s3"]] if e else list(r["previsto"] or [0, 0, 0, 0])
        por_chapa.setdefault(r["chapa"], []).append({
            "data": data, "p": regras.batidas_do_ponto(r), "s": s, "hb": e["hb"] if e else r["hbase"],
            "ht": regras.horas_do_ponto(r, s), "bruto": r.get("origem") == "bruto",
            "da_escala": bool(e), "resto": regras.resto_da_noite(r),
        })
    saida = []
    for chapa, dias in por_chapa.items():
        dias.sort(key=lambda d: d["data"])
        for antes, depois in zip(dias, regras.ajustar_viradas(dias)):
            desconto = depois["bruto"] and regras.almoco_nao_batido(depois["p"], depois["s"]) > 0
            if not _precisa(antes, depois, desconto):
                continue
            n = len(depois["p"])
            dia = {"c": chapa, "d": depois["data"].isoformat(), "p": [x % 1440 for x in depois["p"]], "ht": depois["ht"]}
            if antes["hb"] != depois["hb"]:
                dia["hb"] = depois["hb"]
            if n and n % 2 == 0:
                dia["ht"] = regras.horas(depois)
                dia.update(repartir(depois["p"], depois["s"], None if depois["hb"] is None else dia["ht"] - depois["hb"]))
            saida.append(dia)
    return saida
