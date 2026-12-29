"""Troca de matrícula: leva para a chapa nova o que a pessoa tem guardado em
documentos (férias e baixada em folgas_docs, escala e ajustes em jornada_docs).

As tabelas do cadastro têm ligação com colaboradores e são movidas na própria
rota (rotas/colaboradores.py). Estes documentos guardam a chapa no id e no
conteúdo, sem ligação nenhuma: sem este passo as férias e a escala ficavam na
chapa antiga e sumiam das telas. As batidas e as cargas de Horas Extras não
entram: são o que o relógio registrou, com a chapa daquele dia.
"""

import json

from sqlalchemy import text

from jornada import jornada_escopo as escopos
from jornada import registro_escala

COLECOES_POR_PESSOA = ("emps", "aj", "pt")


def _doc(valor):
    return json.loads(valor) if isinstance(valor, str) else (valor or {})


def _gravar(session, tabela, col, antigo, novo, dados):
    session.execute(
        text(f"update {tabela} set id = :novo, data = :dados where col = :col and id = :antigo"),
        {"col": col, "antigo": antigo, "novo": novo, "dados": json.dumps(dados, ensure_ascii=False)},
    )


def _ids_da_chapa(session, tabela, colecoes, chapa, separador):
    """[(col, id)] dos documentos desta chapa e o conjunto de todos os ids. Lê só
    os ids: o conteúdo é grande e vem depois, um a um."""
    linhas = [
        (col, identificador)
        for col, identificador in session.execute(text(f"select col, id from {tabela}")) if col in colecoes
    ]
    alvo = escopos.chp(chapa)
    return [x for x in linhas if escopos.chp(x[1].split(separador)[0]) == alvo], set(linhas)


def mover_documentos(session, antiga, nova):
    """Sem commit: quem chama grava junto com a troca no cadastro. Se a chapa
    nova já tiver um documento igual, ele fica e o antigo não é tocado."""
    for tabela, colecoes, separador in (
        ("folgas_docs", ("baixada", "ausencia"), "|"),
        ("jornada_docs", COLECOES_POR_PESSOA, "_"),
    ):
        da_pessoa, existentes = _ids_da_chapa(session, tabela, colecoes, antiga, separador)
        for col, identificador in da_pessoa:
            partes = identificador.split(separador)
            novo = separador.join([nova, *partes[1:]])
            if (col, novo) in existentes:
                continue
            dados = _doc(session.execute(
                text(f"select data from {tabela} where col = :col and id = :id"), {"col": col, "id": identificador}
            ).scalar())
            for campo in ("chapa", "mat"):
                if campo in dados:
                    dados[campo] = nova
            _gravar(session, tabela, col, identificador, novo, dados)

    # tp/cfg: quadro de horário, sobreaviso e ordem na fila ficam em chaves '<tipo>|<chapa>...'
    linha = session.execute(text("select data from jornada_docs where col = 'tp' and id = 'cfg'")).first()
    cfg = _doc(linha[0]) if linha else {}
    chaves = cfg.get("t") or {}
    alvo, trocou = escopos.chp(antiga), False
    for chave in list(chaves):
        partes = chave.split("|")
        if partes[0] in escopos.CHAVES_DE_PESSOA and len(partes) > 1 and escopos.chp(partes[1]) == alvo:
            nova_chave = "|".join([partes[0], escopos.chp(nova), *partes[2:]])
            if nova_chave not in chaves:
                chaves[nova_chave] = chaves.pop(chave)
                trocou = True
    if trocou:
        _gravar(session, "jornada_docs", "tp", "cfg", "cfg", cfg)
    registro_escala.trocar_chapa(session, antiga, nova)
