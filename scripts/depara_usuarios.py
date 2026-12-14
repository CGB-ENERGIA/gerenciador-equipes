"""Planilha local cruzando, pelo NOME, quem usa Jornada/Horas Extras na Gestão
com as contas do Gerenciador. Só lê os dois bancos e não cria conta nenhuma: a
planilha é para conferir linha a linha. Tem nomes de pessoas: não envie nem
suba para o repositório (já está no .gitignore).

    set GESTAO_DATABASE_URL=...
    python scripts/depara_usuarios.py                    contas do banco de teste
    python scripts/depara_usuarios.py --destino producao contas da produção
"""

import argparse
import os
import unicodedata
from difflib import SequenceMatcher

from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import create_engine, text

import migrar_jornada_he as migracao

SAIDA = migracao.RAIZ / "de-para-usuarios.xlsx"
SQL_GESTAO = """select nome, usuario, horas_extras, admin, perfil, ativo from usuarios
                 where excluido_em is null and (admin or horas_extras is not null or perfil is not null)
                 order by nome"""
SQL_GERENCIADOR = 'select "NOME" as nome, "USUARIO" as usuario, "NIVEL" as nivel from usuarios'


def normalizar(nome):
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", nome or "") if not unicodedata.combining(c))
    return " ".join(sem_acento.upper().split())


def casar(nome, contas):
    """(conta ou None, "igual" | "parecido" | "não encontrado")."""
    alvo = normalizar(nome)
    exatas = [c for c in contas if normalizar(c["nome"]) == alvo]
    if len(exatas) == 1:
        return exatas[0], "igual"

    def pontas(texto):
        partes = texto.split()
        return (partes[0], partes[-1]) if len(partes) > 1 else None

    def nota(conta):
        outro = normalizar(conta["nome"])
        razao = SequenceMatcher(None, alvo, outro).ratio()
        return max(razao, 0.9) if pontas(alvo) and pontas(alvo) == pontas(outro) else razao

    melhor = max(contas, key=nota, default=None)
    if melhor is None or nota(melhor) < 0.8:
        return None, "não encontrado"
    return melhor, "parecido"


def montar_planilha(gestao, contas):
    livro = Workbook()
    aba = livro.active
    aba.title = "De-para"
    aba.append([
        "Nome na Gestão", "Login na Gestão", "Horas Extras", "Administrador", "Perfil", "Ativo",
        "Nome no Gerenciador", "Login no Gerenciador", "Nível", "Correspondência", "Confere? (S/N)",
    ])
    for pessoa in gestao:
        conta, grau = casar(pessoa["nome"], contas)
        aba.append([
            pessoa["nome"], pessoa["usuario"], pessoa["horas_extras"], "Sim" if pessoa["admin"] else "",
            pessoa["perfil"], "Sim" if pessoa["ativo"] else "Não",
            conta["nome"] if conta else None, conta["usuario"] if conta else None,
            conta["nivel"] if conta else None, grau, None,
        ])
    for celula in aba[1]:
        celula.font = Font(bold=True)
    for coluna, largura in zip("ABCDEFGHIJK", (38, 22, 13, 14, 13, 7, 38, 22, 16, 17, 15)):
        aba.column_dimensions[coluna].width = largura
    aba.freeze_panes = "B2"
    aba.auto_filter.ref = aba.dimensions
    return livro


def main(argumentos=None):
    p = argparse.ArgumentParser(description="De-para de usuários da Gestão para o Gerenciador.")
    p.add_argument("--destino", choices=("teste", "producao"), default="teste")
    a = p.parse_args(argumentos)
    try:
        origem = os.environ.get("GESTAO_DATABASE_URL")
        if not origem:
            raise migracao.Recusado("Defina GESTAO_DATABASE_URL com o banco da Gestão.")
        destino = migracao.ambiente_teste.carregar() if a.destino == "teste" else migracao._url_de_producao()
        with create_engine(migracao._com_driver(origem)).connect() as c:
            c.execute(text("set transaction read only"))
            gestao = [dict(x) for x in c.execute(text(SQL_GESTAO)).mappings()]
        with create_engine(migracao._com_driver(destino)).connect() as c:
            c.execute(text("set transaction read only"))
            contas = [dict(x) for x in c.execute(text(SQL_GERENCIADOR)).mappings()]
    except (migracao.Recusado, migracao.ambiente_teste.BancoRecusado) as erro:
        raise SystemExit(f"PARADO: {erro}")
    montar_planilha(gestao, contas).save(SAIDA)
    print(f"{len(gestao)} pessoas da Gestão, {len(contas)} contas aqui. Planilha: {SAIDA}")


if __name__ == "__main__":
    main()
