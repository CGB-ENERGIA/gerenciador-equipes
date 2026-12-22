"""Servidor de TESTE da API: banco SQLite descartável com dados de exemplo.

Não toca no banco de verdade (Supabase): ignora o DATABASE_URL do .env e recria o
arquivo de teste a cada início. Serve para validar telas e fluxos à mão.

    .venv/Scripts/python.exe scripts/servidor_teste.py

Entrar com  admin / teste123  (conta que só existe neste banco de teste).
O frontend (npm --prefix frontend run dev, porta 9000) já aponta para a porta 5000.
"""

import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

ARQUIVO = Path(tempfile.gettempdir()) / "gerenciador_equipes_teste.db"
if ARQUIVO.exists():
    ARQUIVO.unlink()
# antes de importar o app: database.database lê isto (e o load_dotenv não sobrescreve)
os.environ["DATABASE_URL"] = f"sqlite:///{ARQUIVO.as_posix()}"
os.environ["AUTO_CREATE_SCHEMA"] = "true"
# Ponto Diário com batidas fictícias (ponto/ponto_simulado.py): só liga com SQLite, nunca no banco de verdade
os.environ["PONTO_SIMULADO"] = "1"

from werkzeug.security import generate_password_hash  # noqa: E402

import app as modulo_app  # noqa: E402
from database.base import Base  # noqa: E402
from database.database import SessionLocal, engine  # noqa: E402
from database.models import (  # noqa: E402
    Colaborador,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
    Usuario,
)


def semear():
    Base.metadata.create_all(engine)
    s = SessionLocal()

    s.add(Usuario(
        USUARIO="admin", NOME="ADMIN TESTE", NIVEL="ADMINISTRADOR", ATIVO=True,
        SENHA_HASH=generate_password_hash("teste123"),
    ))

    equipes = {}
    for base, prefixo in [
        ("BACABAL", "BCB-01"), ("BACABAL", "BCB-02"),
        ("PEDREIRAS", "PED-01"), ("PEDREIRAS", "PED-02"),
    ]:
        equipe = Equipe(BASE=base, PREFIXO=prefixo)
        s.add(equipe)
        equipes[prefixo] = equipe
    s.flush()

    vagas = {}
    for prefixo, equipe in equipes.items():
        for funcao in ("ELETRICISTA", "ELETRICISTA", "MOTORISTA"):
            vaga = ComposicaoEquipe(
                equipe_id=equipe.id, FUNÇÃO_ER=funcao, ESTRUTURA="CONSTRUÇÃO",
            )
            s.add(vaga)
            vagas.setdefault(prefixo, []).append(vaga)
    s.flush()

    nomes = [
        ("1001", "ANA ELETRICISTA", "ELETRICISTA"),
        ("1002", "BRUNO ELETRICISTA", "ELETRICISTA"),
        ("1003", "CARLOS MOTORISTA", "MOTORISTA"),
        ("1004", "DANIELA ELETRICISTA", "ELETRICISTA"),
        ("1005", "EDUARDO MOTORISTA", "MOTORISTA"),
        ("1006", "FABIO LIVRE", "ELETRICISTA"),
        ("1007", "GISELE LIVRE", "ELETRICISTA"),
        ("1008", "HUGO LIVRE", "MOTORISTA"),
    ]
    secoes = {"1004": "PEDREIRAS", "1005": "PEDREIRAS", "1008": "PEDREIRAS"}
    for chapa, nome, funcao in nomes:
        s.add(Colaborador(
            CHAPA=chapa, NOME=nome, FUNÇÃO=funcao, TIPO_FUNÇÃO="DIRETO", AFASTADO=False,
            SEÇÃO=secoes.get(chapa, "BACABAL"),
        ))
    # mais gente (fictícia) para o Ponto Diário simulado cobrir todos os cenários
    for n, (nome, funcao) in enumerate([
        ("JOAO PLANTONISTA", "ELETRICISTA"), ("KARLA PLANTONISTA", "ELETRICISTA"), ("LUCAS NOTURNO", "MOTORISTA"),
        ("MARIA TURNO", "ELETRICISTA"), ("NELSON TURNO", "MOTORISTA"), ("OLIVIA TURNO", "ELETRICISTA"),
        ("PAULO TURNO", "ELETRICISTA"), ("QUITERIA TURNO", "MOTORISTA"), ("RAUL TURNO", "ELETRICISTA"),
        ("SANDRA TURNO", "ELETRICISTA"), ("TIAGO TURNO", "MOTORISTA"), ("URSULA TURNO", "ELETRICISTA"),
    ]):
        s.add(Colaborador(
            CHAPA=str(1010 + n), NOME=nome, FUNÇÃO=funcao, TIPO_FUNÇÃO="DIRETO", AFASTADO=False,
            SEÇÃO="BACABAL" if n % 2 == 0 else "PEDREIRAS",
        ))
    s.add(Colaborador(
        CHAPA="1009", NOME="IRENE AFASTADA", FUNÇÃO="ELETRICISTA", TIPO_FUNÇÃO="DIRETO",
        SEÇÃO="BACABAL", AFASTADO=True, JUSTIFICATIVA_AFASTAMENTO="LICENÇA MÉDICA", AFASTADO_POR="admin",
    ))
    s.flush()

    s.add_all([
        MembroEquipe(composicao_id=vagas["BCB-01"][0].id, CHAPA="1001"),
        MembroEquipe(composicao_id=vagas["BCB-01"][1].id, CHAPA="1002"),
        MembroEquipe(composicao_id=vagas["BCB-01"][2].id, CHAPA="1003"),
        MembroEquipe(composicao_id=vagas["PED-01"][0].id, CHAPA="1004"),
        MembroEquipe(composicao_id=vagas["PED-01"][2].id, CHAPA="1005"),
    ])
    s.commit()
    s.close()

    # tabelas de documentos de Folgas e Férias, Cadastros e Jornada (no banco de verdade vem da migration 032);
    # vazia, só para essas telas abrirem no banco de teste
    from sqlalchemy import text

    with engine.begin() as con:
        con.execute(text(
            "create table if not exists folgas_docs(col text not null, id text not null, "
            "data text not null default '{}', atualizado_por text, atualizado_em text default CURRENT_TIMESTAMP, "
            "primary key(col, id))"
        ))
        con.execute(text(
            "create table if not exists jornada_docs(col text not null, id text not null, ym text, "
            "data text not null default '{}', atualizado_por text, atualizado_em text default CURRENT_TIMESTAMP, "
            "primary key(col, id))"
        ))


if __name__ == "__main__":
    semear()
    print("=" * 60)
    print("SERVIDOR DE TESTE (SQLite descartável, não é o banco de verdade)")
    print(f"Banco: {ARQUIVO}")
    print("Login: admin / teste123")
    print("=" * 60)
    modulo_app.app.run(host="127.0.0.1", port=5000, debug=False)
