"""Prova de que a virada não mexeu nas alocações: fotografa antes e compara depois.

Só lê o banco (transação somente leitura). Guarda, por tabela, a quantidade de
linhas e um resumo (hash) do conteúdo; nenhum dado pessoal vai para o arquivo.

    python scripts/conferir_alocacoes.py --destino producao            # antes
    python scripts/conferir_alocacoes.py --destino producao --comparar # depois

Rode os dois logo antes e logo depois das migrations: uma alocação feita pelos
usuários no intervalo também aparece como diferença.
"""

import argparse
import json
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, text

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from database.models import (  # noqa: E402
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
    SetorGerencia,
    Usuario,
    VagaIndireto,
    VinculoUsuario,
)
from scripts import ambiente_teste  # noqa: E402

MODELOS = (
    Equipe, ComposicaoEquipe, MembroEquipe, AlocacaoIndireto, VagaIndireto,
    SetorGerencia, Colaborador, Usuario, VinculoUsuario,
)
ARQUIVO = RAIZ / "conferencia-alocacoes.json"


def fotografar(url):
    motor = create_engine(url)
    try:
        with motor.connect() as conexao:
            conexao.execute(text("set transaction read only"))
            foto = {}
            for modelo in MODELOS:
                tabela = modelo.__tablename__
                n, resumo = conexao.execute(text(
                    f'select count(*), md5(coalesce(string_agg(t::text, \'|\' order by t::text), \'\')) from "{tabela}" t'
                )).one()
                foto[tabela] = {"linhas": n, "resumo": resumo}
            return foto
    finally:
        motor.dispose()


def diferencas(antes, depois):
    return [
        f"{tabela}: {antes.get(tabela, {}).get('linhas')} -> {depois.get(tabela, {}).get('linhas')} linhas"
        for tabela in sorted(set(antes) | set(depois))
        if antes.get(tabela) != depois.get(tabela)
    ]


def _url(destino):
    if destino == "teste":
        return ambiente_teste.carregar()
    url = dotenv_values(RAIZ / ".env").get("DATABASE_URL")
    if not url:
        raise SystemExit("PARADO: falta a DATABASE_URL no .env.")
    for prefixo in ("postgresql://", "postgres://"):
        if url.startswith(prefixo):
            return "postgresql+psycopg://" + url[len(prefixo):]
    return url


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Confere que as alocações não mudaram.")
    p.add_argument("--destino", choices=("teste", "producao"), default="teste")
    p.add_argument("--comparar", action="store_true")
    a = p.parse_args(argumentos)

    if a.comparar and not ARQUIVO.exists():
        raise SystemExit(f"PARADO: rode antes sem --comparar (não achei {ARQUIVO.name}).")
    foto = fotografar(_url(a.destino))
    for tabela, dados in foto.items():
        print(f"  {tabela}: {dados['linhas']} linhas")

    if not a.comparar:
        ARQUIVO.write_text(json.dumps({"destino": a.destino, "tabelas": foto}, indent=2), encoding="utf-8")
        print(f"Foto guardada em {ARQUIVO.name}.")
        return

    antes = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    if antes["destino"] != a.destino:
        raise SystemExit(f"PARADO: a foto é do banco de {antes['destino']}.")
    mudou = diferencas(antes["tabelas"], foto)
    if mudou:
        raise SystemExit("MUDOU:\n  " + "\n  ".join(mudou))
    print("Nada mudou: alocações, cadastro e usuários iguais à foto.")


if __name__ == "__main__":
    main()
