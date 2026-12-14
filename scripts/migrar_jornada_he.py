"""Copia os dados de Jornada e Horas Extras da Gestão Administrativa para o
Gerenciador de Equipes. A origem é só lida.

    set GESTAO_DATABASE_URL=...   (URL do banco da Gestão)

    python scripts/migrar_jornada_he.py                      ensaio no banco de teste: só conta
    python scripts/migrar_jornada_he.py --gravar             grava no banco de teste
    python scripts/migrar_jornada_he.py --destino producao            ensaio na produção
    python scripts/migrar_jornada_he.py --destino producao --gravar   virada

Pode rodar de novo: o que já está igual não muda. Se houver no destino linha
com a mesma chave e conteúdo diferente, nada é gravado sem --sobrescrever
(nas tabelas de histórico, que não aceitam alteração, nem com ele).
A gravação é uma transação só: entra tudo ou nada.
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.types import JSON

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ambiente_teste  # noqa: E402

# (destino, origem, chave, filtro na origem) — na ordem das chaves estrangeiras
TABELAS = [
    ("he_cargas", "he_cargas", ("id",), ""),
    ("he_base", "he_base", ("chapa",), ""),
    ("he_cadastro", "he_cadastro", ("chapa",), ""),
    ("he_cadastro_log", "he_cadastro_log", ("id",), ""),
    ("he_batidas", "he_batidas", ("chapa", "data"), ""),
    ("he_ajustes", "he_ajustes", ("id",), ""),
    ("he_banco", "he_banco", ("periodo", "chapa", "codccusto"), ""),
    ("he_banco_ajustes", "he_banco_ajustes", ("id",), ""),
    ("he_banco_din", "he_banco_din", ("referencia", "chapa"), ""),
    ("he_premissas", "he_premissas", ("tipo", "chave"), ""),
    ("he_config", "he_config", ("chave",), ""),
    ("jornada_docs", "jornada_docs", ("col", "id"), ""),
    # da auditoria geral da Gestão só vêm Jornada e Horas Extras
    ("jornada_auditoria", "auditoria", ("id",), " where acao like 'jornada.%' or acao like 'he.%'"),
]
SO_INSERCAO = {"he_cadastro_log", "he_ajustes", "he_banco_ajustes", "jornada_auditoria"}
COM_SEQUENCIA = SO_INSERCAO | {"he_cargas"}
# os usuários dos dois sistemas não são os mesmos: fica o nome, sai o id
SEM_ID_DE_USUARIO = {"he_cargas": "usuario_id", "jornada_auditoria": "ator_id"}
# valores que a própria migration cria no destino: a origem pode sobrescrever
SEMPRE_SOBRESCREVE = {"he_config"}


class Recusado(Exception):
    pass


def _canonico(valor, e_json):
    if e_json and isinstance(valor, str):
        valor = json.loads(valor)
    if isinstance(valor, datetime):
        if valor.tzinfo:
            valor = valor.astimezone(timezone.utc).replace(tzinfo=None)
        return valor.isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return str(valor.normalize())
    return valor


def assinatura(linha, colunas, jsons):
    corpo = [_canonico(linha[c], c in jsons) for c in colunas]
    return hashlib.md5(json.dumps(corpo, sort_keys=True, default=str).encode()).hexdigest()


def comparar(origem, destino, chave, colunas, jsons):
    """(novas, diferentes, iguais, só no destino) comparando pela chave."""
    def da_chave(linha):
        return tuple(str(linha[c]) for c in chave)

    la = {da_chave(x): assinatura(x, colunas, jsons) for x in destino}
    novas, diferentes, iguais, vistas = [], [], 0, set()
    for linha in origem:
        k = da_chave(linha)
        vistas.add(k)
        if k not in la:
            novas.append(linha)
        elif la[k] != assinatura(linha, colunas, jsons):
            diferentes.append(linha)
        else:
            iguais += 1
    return novas, diferentes, iguais, len(set(la) - vistas)


def _colunas(conexao, tabela):
    if not inspect(conexao).has_table(tabela):
        raise Recusado(f"A tabela {tabela} não existe.")
    return {c["name"]: c["type"] for c in inspect(conexao).get_columns(tabela)}


def _ler(conexao, tabela, colunas, filtro=""):
    nomes = ", ".join(f'"{c}"' for c in colunas)
    return [dict(x) for x in conexao.execute(text(f"select {nomes} from {tabela}{filtro}")).mappings()]


def planejar(origem, destino):
    """O que mudaria em cada tabela, sem gravar."""
    planos = []
    for tabela, na_origem, chave, filtro in TABELAS:
        cd, co = _colunas(destino, tabela), _colunas(origem, na_origem)
        colunas = [c for c in cd if c in co]
        faltam = set(chave) - set(colunas)
        if faltam:
            raise Recusado(f"{tabela}: faltam as colunas {sorted(faltam)}.")
        jsons = {c for c in colunas if isinstance(cd[c], JSON)}
        linhas = _ler(origem, na_origem, colunas, filtro)
        if tabela in SEM_ID_DE_USUARIO and SEM_ID_DE_USUARIO[tabela] in colunas:
            for x in linhas:
                x[SEM_ID_DE_USUARIO[tabela]] = None
        novas, diferentes, iguais, so_no_destino = comparar(
            linhas, _ler(destino, tabela, colunas), chave, colunas, jsons
        )
        planos.append({
            "tabela": tabela, "chave": chave, "colunas": colunas, "jsons": jsons,
            "origem": len(linhas), "linhas": linhas, "novas": novas, "diferentes": diferentes,
            "iguais": iguais, "so_no_destino": so_no_destino,
        })
    return planos


def _para_gravar(linha, jsons):
    return {
        c: json.dumps(v, ensure_ascii=False) if c in jsons and v is not None and not isinstance(v, str) else v
        for c, v in linha.items()
    }


def gravar(destino, planos, sobrescrever):
    travadas = [p["tabela"] for p in planos if p["diferentes"] and p["tabela"] in SO_INSERCAO]
    if travadas:
        raise Recusado(
            "Histórico com o mesmo id e conteúdo diferente no destino (não aceita alteração): "
            + ", ".join(travadas)
        )
    divergentes = [p["tabela"] for p in planos if p["diferentes"] and p["tabela"] not in SEMPRE_SOBRESCREVE]
    if divergentes and not sobrescrever:
        raise Recusado(
            "Há linhas diferentes no destino em: " + ", ".join(divergentes)
            + ". Se a Gestão é que vale, rode de novo com --sobrescrever."
        )
    for p in planos:
        linhas = p["novas"] + p["diferentes"]
        if not linhas:
            continue
        colunas = p["colunas"]
        nomes = ", ".join(f'"{c}"' for c in colunas)
        valores = ", ".join(f":{c}" for c in colunas)
        sql = f"insert into {p['tabela']} ({nomes}) values ({valores})"
        if p["tabela"] not in SO_INSERCAO:
            trocas = ", ".join(f'"{c}" = excluded."{c}"' for c in colunas if c not in p["chave"])
            sql += f" on conflict ({', '.join(p['chave'])}) do update set {trocas}"
        for i in range(0, len(linhas), 500):
            destino.execute(text(sql), [_para_gravar(x, p["jsons"]) for x in linhas[i:i + 500]])
    if destino.dialect.name == "postgresql":
        for tabela in sorted(COM_SEQUENCIA):
            destino.execute(text(
                f"select setval(pg_get_serial_sequence('{tabela}', 'id'), "
                f"greatest(coalesce(max(id), 0), 1), count(*) > 0) from {tabela}"
            ))


def mostrar(planos):
    print(f"{'tabela':<20}{'origem':>8}{'novas':>8}{'difer.':>8}{'iguais':>8}{'só destino':>12}")
    for p in planos:
        print(f"{p['tabela']:<20}{p['origem']:>8}{len(p['novas']):>8}{len(p['diferentes']):>8}"
              f"{p['iguais']:>8}{p['so_no_destino']:>12}")


def migrar(origem, destino, gravando, sobrescrever=False):
    """Devolve True quando toda linha da origem está igual no destino."""
    planos = planejar(origem, destino)
    mostrar(planos)
    if not gravando:
        print("\nEnsaio: nada foi gravado.")
        return False
    gravar(destino, planos, sobrescrever)
    conferidos = planejar(origem, destino)
    errados = [p["tabela"] for p in conferidos if p["novas"] or p["diferentes"]]
    if errados:
        raise Recusado("A conferência não fechou em: " + ", ".join(errados) + ". Nada foi gravado.")
    print("\nConferido: toda linha da origem está igual no destino.")
    return True


def _url_de_producao():
    from dotenv import dotenv_values

    url = dotenv_values(RAIZ / ".env").get("DATABASE_URL")
    if not url:
        raise Recusado("Falta a DATABASE_URL no .env.")
    return url


def _com_driver(url):
    for prefixo in ("postgresql://", "postgres://"):
        if url.startswith(prefixo):
            return "postgresql+psycopg://" + url[len(prefixo):]
    return url


# os feriados da Jornada passam a valer no cadastro único (precisa da migration 032)
FERIADOS_PARA_O_CADASTRO = """
    insert into folgas_docs (col, id, data, atualizado_por)
    select 'feriado', (data->>'data') || '|' || coalesce(data->>'base', 'Todas'), data - 'id', 'migração'
      from jornada_docs where col = 'fer' and data->>'data' is not null
    on conflict (col, id) do nothing
"""


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Copia Jornada e Horas Extras da Gestão para o Gerenciador.")
    p.add_argument("--destino", choices=("teste", "producao"), default="teste")
    p.add_argument("--gravar", action="store_true", help="sem isto, só conta")
    p.add_argument("--sobrescrever", action="store_true", help="a Gestão vale sobre linhas diferentes")
    a = p.parse_args(argumentos)
    try:
        url_origem = os.environ.get("GESTAO_DATABASE_URL")
        if not url_origem:
            raise Recusado("Defina GESTAO_DATABASE_URL com o banco da Gestão.")
        url_destino = ambiente_teste.carregar() if a.destino == "teste" else _url_de_producao()
        motor_origem = create_engine(_com_driver(url_origem))
        motor_destino = create_engine(_com_driver(url_destino))
        if (motor_origem.url.host, motor_origem.url.database) == (motor_destino.url.host, motor_destino.url.database):
            raise Recusado("Origem e destino são o mesmo banco.")
        print(f"Origem:  {motor_origem.url.host}\nDestino: {motor_destino.url.host} ({a.destino})\n")
        with motor_origem.connect() as origem, motor_destino.connect() as destino:
            if origem.dialect.name == "postgresql":
                # uma foto só da origem: a Gestão segue em uso durante a cópia
                origem.execute(text("set transaction isolation level repeatable read, read only"))
            with destino.begin():
                migrar(origem, destino, a.gravar, a.sobrescrever)
                if a.gravar:  # o vínculo volta a ser o do Gerenciador na próxima abertura
                    destino.execute(text("delete from he_vinculo"))
                    destino.execute(text(FERIADOS_PARA_O_CADASTRO))
    except (Recusado, ambiente_teste.BancoRecusado) as erro:
        raise SystemExit(f"PARADO: {erro}")


if __name__ == "__main__":
    main()
