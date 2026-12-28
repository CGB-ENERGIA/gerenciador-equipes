"""O que o Pegasus precisa saber da equipe além das horas: quem folgou, faltou ou está ausente, e quem
pode sair hoje e amanhã. Só funções puras; as rotas ficam em integracao_ponto.py.

As regras são as do Ponto Diário (ponto/) e as da Escala (jornada/escala_prevista.py). O motivo da ausência
(férias, atestado, afastamento) não sai daqui: no Pegasus todos entram com a mesma senha.
"""

from datetime import timedelta

from jornada import jornada_escopo as escopos
from jornada.escala_prevista import TRABALHO
from ponto import ponto_diario
from ponto import ponto_regras as regras

# código da Escala -> o que o Pegasus mostra; os que não estão aqui ("?", "BR") são dia sem escala
SITUACOES = {
    **{cod: "trabalha" for cod in TRABALHO}, **{cod: "folga" for cod in regras.FOLGAS}, "FE": "feriado", "SA": "sobreaviso",
    "FI": "falta", "SB": "falta", "FER": "ausente", "AF": "ausente", "FJ": "ausente", "DES": "ausente",
}
# depois disso sem nenhum registro, a pessoa não está mais no ponto (mesmo prazo de ponto_diario.sem_registro)
DIAS_SEM_REGISTRO = 15


def situacao(da_escala):
    return SITUACOES.get(da_escala["cod"]) if da_escala else None


def _ausente(dia, ausencias):
    return any(inicio <= dia <= fim for inicio, fim in ausencias)


def _dias(de, ate):
    return [de + timedelta(days=n) for n in range((ate - de).days + 1)]


def sem_ponto(linhas, previstos, ausencias, faixa, fim, com_ponto, de, ate):
    """[{data, motivo}] dos dias em que a pessoa não bateu e se sabe por quê: "folga", "feriado", "sobreaviso",
    "ausente" ou "falta". 'linhas' é {data: linha de he_batidas}, 'faixa' o (primeiro, último) registro dela e
    'fim' o último dia com batidas na base: só há falta em dia já encerrado."""
    saida = []
    for dia in _dias(de, min(ate, fim) if fim else ate):
        if dia in com_ponto:
            continue
        da_escala, linha = ponto_diario._da_escala(previstos, dia), linhas.get(dia)
        if _ausente(dia, ausencias):
            motivo = "ausente"
        elif da_escala:
            motivo = situacao(da_escala)
        elif linha:
            motivo = "folga" if regras.folga_prevista(None, linha["previsto"] or [], linha["hbase"]) else "trabalha" if linha["hbase"] else None
        else:
            motivo = None
        if motivo == "trabalha":
            encerrado = fim is not None and dia < fim
            no_ponto = faixa is not None and faixa[0] <= dia <= faixa[1] + timedelta(days=DIAS_SEM_REGISTRO)
            motivo = "falta" if encerrado and no_ponto else None
        if motivo:
            saida.append({"data": dia.isoformat(), "motivo": motivo})
    return saida


def _aviso(sugestao, batidas, limites):
    entrada = sugestao["tipo"] == "entrada"
    return {
        "tipo": sugestao["tipo"], "motivo": sugestao["motivo"],
        "a_partir": regras.hora(batidas[-1] + limites["interjornada_min"]) if entrada else None,
    }


def proximos_dias(pessoas, linhas, previstos, ausencias, de, ate, limites=regras.LIMITES):
    """Cada pessoa da equipe, em ordem de nome, com a situação de 'de' a 'ate' e o que a CLT pede em cada dia,
    pelo ponto da véspera: as mesmas sugestões do Ponto Diário."""
    saida = {escopos.chp(p["chapa"]): [] for p in pessoas}
    for dia in _dias(de, ate):
        vespera, _ = ponto_diario.montar(pessoas, linhas, dia - timedelta(days=1), limites=limites, previstos=previstos)
        # com número ímpar de batidas a jornada ainda está aberta: não se sabe a que horas terminou
        fechadas = {escopos.chp(p["chapa"]): p for p in vespera if p["batidas"] and len(p["batidas"]) % 2 == 0}
        for chave, dias in saida.items():
            da_escala = ponto_diario._da_escala(previstos.get(chave, {}), dia)
            como = "ausente" if _ausente(dia, ausencias.get(chave, ())) else situacao(da_escala)
            trabalha = como == "trabalha"
            ontem = fechadas.get(chave) if trabalha or como is None else None
            dias.append({
                "data": dia.isoformat(), "situacao": como,
                "entrada": regras.hora(da_escala["s"][0]) if trabalha else None,
                "saida": regras.hora(da_escala["s"][3]) if trabalha else None,
                "avisos": [_aviso(s, ontem["batidas"], limites) for s in ontem["sugestoes"]] if ontem else [],
            })
    return [
        {"nome": p["nome"], "funcao": p["funcao"], "dias": saida[escopos.chp(p["chapa"])]}
        for p in sorted(pessoas, key=lambda p: p["nome"] or "")
    ]
