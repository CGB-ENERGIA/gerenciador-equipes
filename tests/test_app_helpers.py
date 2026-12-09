import pytest

from app import base_da_secao, normalizar, padronizar_funcao


@pytest.mark.parametrize(
    ("secao", "base", "codigo"),
    [
        ("CT 127 - SETOR BACABAL", "BACABAL", "BCB"),
        # nomes curtos: é o que o de-para (database/depara.py) produz e o que
        # está gravado em equipes.BASE no banco
        ("CT 169 - SETOR PRESIDENTE DUTRA", "PRES DUTRA", "PDT"),
        ("CT 127 - SETOR DE ITAPECURU MIRIM", "ITAPECURU", "ITM"),
        ("CT 170 - SETOR DE BARRA DO CORDA", "BARRA DO CORDA", "BDC"),
    ],
)
def test_base_da_secao_aplica_de_para(secao, base, codigo):
    assert base_da_secao(secao) == {"nome": base, "codigo": codigo}


def test_normalizar_remove_acentos_e_padroniza():
    assert normalizar("Santa Inês") == "SANTA INES"


@pytest.mark.parametrize(
    ("cadastro", "categoria"),
    [
        # variacoes que o cadastro traz e precisam cair na mesma categoria
        ("MOTORISTA OP DE GUINCHO", "MOTORISTA"),
        ("Munqueiro/Motorista", "MOTORISTA"),
        ("ENCARREGADO OPERACIONAL", "ENCARREGADO"),
        ("ENCARREGADO OPERACIONAL II", "ENCARREGADO"),
        ("ENCARREGADO DE PODA", "ENCARREGADO"),
        ("ENCARREGADO LINHA VIVA DE DISTRIBUICAO", "ENCARREGADO"),
        ("ELETRICISTA MONTADOR", "ELETRICISTA"),
        ("ELETRICISTA LINHA VIVA DE DISTRIBUICAO", "ELETRICISTA"),
        ("Podador", "PODADOR"),
        ("Auxiliar de Eletricista", "AUXILIAR DE ELETRICISTA"),
        # nao sao auxiliar de eletricista: precisam das duas palavras
        ("AUXILIAR ADMINISTRATIVO", "AUXILIAR ADMINISTRATIVO"),
        ("AUXILIAR DE ALMOXARIFADO", "AUXILIAR DE ALMOXARIFADO"),
        ("AUXILIAR SERVICOS GERAIS", "AUXILIAR SERVICOS GERAIS"),
    ],
)
def test_padronizar_funcao_agrupa_por_palavra(cadastro, categoria):
    assert padronizar_funcao(cadastro) == categoria


def test_padronizar_funcao_ignora_vazio():
    assert padronizar_funcao(None) == ""
    assert padronizar_funcao("   ") == ""


def test_gerente_da_vaga_sobe_a_hierarquia_a_partir_do_coordenador():
    from types import SimpleNamespace
    import app as aplicacao

    hierarquia = {
        1: ("GERENTE UM", "GERENTE", None),
        2: ("COORD DOIS", "COORDENADOR", 1),
        3: ("SUP TRES", "SUPERVISOR", 2),
        4: ("COORD SEM GERENTE", "COORDENADOR", None),
    }
    vaga = lambda coord, sup=None, gerente=None: SimpleNamespace(COORDENADOR_ID=coord, SUPERVISOR_ID=sup, GERENTE=gerente)

    assert aplicacao.gerente_da_vaga(vaga(2), hierarquia) == "GERENTE UM"
    assert aplicacao.gerente_da_vaga(vaga(1), hierarquia) == "GERENTE UM"       # o coordenador e o proprio gerente
    assert aplicacao.gerente_da_vaga(vaga(None, 3), hierarquia) == "GERENTE UM"  # sem coordenador, pelo supervisor
    assert aplicacao.gerente_da_vaga(vaga(4), hierarquia) == ""                  # sem gerente acima
    assert aplicacao.gerente_da_vaga(vaga(None, None), hierarquia) == ""
    assert aplicacao.gerente_da_vaga(vaga(99), hierarquia) == ""                 # conta inexistente
    # o gerente gravado na vaga (tela ou planilha) vale mais que a hierarquia
    assert aplicacao.gerente_da_vaga(vaga(4, None, "OUTRO GERENTE"), hierarquia) == "OUTRO GERENTE"
    assert aplicacao.gerente_da_vaga(vaga(2, None, "  "), hierarquia) == "GERENTE UM"
