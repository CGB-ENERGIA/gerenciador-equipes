"""Filtro "Gerente": quem responde por cada pessoa, na operação e nos indiretos."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.models import (
    AlocacaoIndireto,
    Base,
    Colaborador,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
)
from nucleo.gerentes import gerentes_por_chapa


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessao = sessionmaker(bind=engine)()
    yield sessao
    sessao.close()


def _indireto(sessao, chapa, nome, funcao, setor, base, responsavel, bases=None):
    sessao.add(Colaborador(CHAPA=chapa, NOME=nome, FUNÇÃO=funcao))
    sessao.add(AlocacaoIndireto(CHAPA=chapa, SETOR=setor, BASE=base,
                                RESPONSAVEL_CHAPA=responsavel, BASES_RESPONSAVEL=bases))


def test_indireto_sobe_ate_o_gerente_e_vaga_vence(session):
    _indireto(session, "1", "Ana Gerente", "GERENTE DE CONTRATO", "GERÊNCIA", "GERAL", "1")
    _indireto(session, "2", "Bia Coordenadora", "COORDENADOR", "GERÊNCIA", "BCB", "1", "BCB")
    _indireto(session, "3", "Caio", "ANALISTA", "ALMOXARIFADO", "BCB", "3")
    session.add(Colaborador(CHAPA="4", NOME="Davi"))
    equipe = Equipe(PREFIXO="E01", BASE="BACABAL")
    vaga = ComposicaoEquipe(equipe=equipe, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="PADRÃO", GERENTE="Outro Gerente")
    session.add_all([equipe, vaga])
    session.flush()
    session.add(MembroEquipe(composicao_id=vaga.id, CHAPA="4"))
    session.commit()

    mapa = gerentes_por_chapa(session)

    assert mapa["2"] == "ANA GERENTE"
    assert mapa["3"] == "ANA GERENTE"  # pela base da coordenadora, que responde à gerente
    assert mapa["4"] == "OUTRO GERENTE"
