"""Ambiente de ensaio: um branch de teste do Neon, nunca a produção.

    .env        continua com a produção (só é lido para saber qual host recusar)
    .env.teste  tem só DATABASE_URL = endereço do branch de teste no Neon

Trava: sem os dois arquivos, ou se o endereço de teste apontar para o mesmo
servidor da produção (com ou sem "-pooler"), nada sobe e nada é gravado.

    .venv/Scripts/python.exe scripts/ambiente_teste.py conferir
    .venv/Scripts/python.exe scripts/ambiente_teste.py migration migrations/031_jornada_horas_extras.sql
    .venv/Scripts/python.exe scripts/ambiente_teste.py servidor
"""

import os
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

RAIZ = Path(__file__).resolve().parent.parent


class BancoRecusado(Exception):
    pass


def _host(url):
    try:
        return (make_url((url or "").strip()).host or "").lower().replace("-pooler", "")
    except Exception:
        return ""


def url_de_teste(url_producao, url_teste):
    """Devolve a URL de teste pronta para o SQLAlchemy, ou recusa."""
    producao, teste = _host(url_producao), _host(url_teste)
    if not producao:
        raise BancoRecusado("Sem DATABASE_URL no .env não dá para saber qual é a produção.")
    if not teste:
        raise BancoRecusado("DATABASE_URL do .env.teste está vazia ou inválida.")
    if teste == producao:
        raise BancoRecusado(
            "O .env.teste aponta para o banco de PRODUÇÃO. Use o endereço do branch de teste do Neon."
        )
    url = make_url(url_teste.strip())
    # o endereço copiado do painel do Neon vem sem o driver
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg")
    return url.render_as_string(hide_password=False)


def carregar():
    """Põe a URL de teste no ambiente. Chamar ANTES de importar o app."""
    if not (RAIZ / ".env.teste").exists():
        raise BancoRecusado("Falta o arquivo .env.teste com a DATABASE_URL do branch de teste do Neon.")
    url = url_de_teste(
        dotenv_values(RAIZ / ".env").get("DATABASE_URL"),
        dotenv_values(RAIZ / ".env.teste").get("DATABASE_URL"),
    )
    # o load_dotenv do database.database não sobrescreve o que já está no ambiente
    os.environ["DATABASE_URL"] = url
    os.environ["AUTO_CREATE_SCHEMA"] = "false"
    print(f"Banco de TESTE: {_host(url)}")
    return url


def rodar_migration(url, arquivo):
    sql = Path(arquivo).read_text(encoding="utf-8")
    engine = create_engine(url)
    conexao = engine.raw_connection()
    try:
        # sem parâmetros, o psycopg aceita o arquivo inteiro (vários comandos) de uma vez
        conexao.cursor().execute(sql)
        conexao.commit()
    finally:
        conexao.close()
        engine.dispose()
    print(f"Aplicada no banco de teste: {arquivo}")


def main(argumentos):
    comando = argumentos[0] if argumentos else ""
    if comando not in ("conferir", "migration", "servidor") or (comando == "migration" and len(argumentos) != 2):
        raise SystemExit(__doc__)
    try:
        url = carregar()
    except BancoRecusado as erro:
        raise SystemExit(f"PARADO: {erro}")

    if comando == "migration":
        rodar_migration(url, argumentos[1])
    elif comando == "servidor":
        sys.path.insert(0, str(RAIZ))
        import app as modulo_app

        modulo_app.app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main(sys.argv[1:])
