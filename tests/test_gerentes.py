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


def test_equipe_de_quem_esta_na_gerencia_fica_com_ele_mesmo_com_ligacao_do_setor(session):
    from database.models import SetorGerencia
    # gerente geral > gerente operacional > coordenador; outro coordenador direto no geral
    _indireto(session, "1", "Ana Geral", "GERENTE DE CONTRATO", "GERÊNCIA", "GERAL", "1")
    _indireto(session, "2", "Leo Operacional", "GERENTE OPERACIONAL", "GERÊNCIA", "GERAL", "1")
    _indireto(session, "3", "Marcos Coord", "COORDENADOR OPERACIONAL", "GERÊNCIA", "GERAL", "2")
    _indireto(session, "4", "Jair Coord", "COORDENADOR OPERACIONAL", "GERÊNCIA", "GERAL", "1")
    _indireto(session, "5", "Luis Sup", "SUPERVISOR", "GERÊNCIA", "GERAL", "4")
    # equipe do GOMAN cujo responsável (Luis) está na Gerência, abaixo de Jair
    _indireto(session, "10", "Raimundo", "SUPERVISOR", "GOMAN", "BCB", "5")
    _indireto(session, "11", "Abraao", "ELETRICISTA", "GOMAN", "BCB", "10")
    # equipe do GOMAN sem responsável na Gerência
    _indireto(session, "20", "Fora", "SUPERVISOR", "GOMAN", "BCB", "")
    # o setor GOMAN inteiro ligado a Marcos (que responde ao Leo)
    session.add(SetorGerencia(SETOR="GOMAN", RESPONSAVEL_CHAPA="", GERENTE_CHAPA="3"))
    session.commit()

    mapa = gerentes_por_chapa(session)

    # quem responde ao Luis segue a cadeia dele (Jair > Ana), não a ligação do setor
    assert mapa["10"] == "ANA GERAL"
    assert mapa["11"] == "ANA GERAL"
    # quem não tem responsável na Gerência continua seguindo a ligação do setor
    assert mapa["20"] == "LEO OPERACIONAL"
