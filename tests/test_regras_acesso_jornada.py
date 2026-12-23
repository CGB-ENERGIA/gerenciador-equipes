"""Quem vê e grava quem na Jornada e nas Horas Extras (jornada/jornada_escopo.py), com as
contas montadas como numa sessão de verdade. SQLite em memória."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import auth
from jornada import jornada_escopo as escopo
from database.base import Base
from database.models import (
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
    Usuario,
    VinculoUsuario,
)


def vaga(id, equipe_id, tipo="CONSTRUÇÃO", setor="GOMAN"):
    return ComposicaoEquipe(
        id=id, equipe_id=equipe_id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA=tipo, SETOR=setor
    )


def pessoa(chapa, tipo="DIRETO"):
    return Colaborador(CHAPA=chapa, NOME=f"PESSOA {chapa}", TIPO_FUNÇÃO=tipo, AFASTADO=False)


def conta(id, nivel, vinculos=(), **campos):
    usuario = Usuario(
        id=id, USUARIO=f"u{id}", NOME=f"U{id}", SENHA_HASH="x", NIVEL=nivel, ATIVO=True, **campos
    )
    for tipo, valor in vinculos:
        usuario.vinculos.append(VinculoUsuario(TIPO=tipo, VALOR=valor))
    return usuario


ADMIN, GERENTE, COORDENADOR, SUP_BACABAL, SUP_PEDREIRAS, INDIRETO, SEM_VINCULO, SUP_GSTC = range(1, 9)


@pytest.fixture
def sessao():
    motor = create_engine("sqlite://")
    Base.metadata.create_all(motor)
    s = sessionmaker(bind=motor, autoflush=False)()
    s.add_all([
        Equipe(id=1, BASE="BCB", PREFIXO="MA-BCB-E001M"),
        Equipe(id=2, BASE="PDS", PREFIXO="MA-PDS-E002M"),
        vaga(1, 1),
        vaga(2, 2),
        vaga(3, 1, setor="GSTC"),
        pessoa("0010"), pessoa("20"), pessoa("30"),
        pessoa("40"),  # direto sem vaga
        pessoa("60", "INDIRETO"), pessoa("70", "INDIRETO"), pessoa("80", "INDIRETO"),
        MembroEquipe(composicao_id=1, CHAPA="0010"),
        MembroEquipe(composicao_id=2, CHAPA="20"),
        MembroEquipe(composicao_id=3, CHAPA="30"),
        AlocacaoIndireto(CHAPA="60", SETOR="GOMAN", BASE="BCB"),
        AlocacaoIndireto(CHAPA="70", SETOR="FROTA", BASE="BCB"),
        AlocacaoIndireto(CHAPA="80", SETOR="GERÊNCIA", BASE="BCB"),
        conta(ADMIN, "ADMINISTRADOR"),
        conta(GERENTE, "GERENTE"),
        conta(COORDENADOR, "COORDENADOR", RESPONSAVEL_ID=GERENTE),
        conta(SUP_BACABAL, "SUPERVISOR", [("BASE", "BCB"), ("SETOR", "GOMAN")], RESPONSAVEL_ID=COORDENADOR),
        conta(SUP_PEDREIRAS, "SUPERVISOR", [("BASE", "PDS")], RESPONSAVEL_ID=GERENTE),
        conta(INDIRETO, "SUPERVISOR", [("SETOR_INDIRETO", "FROTA")]),
        conta(SEM_VINCULO, "SUPERVISOR"),
        conta(SUP_GSTC, "SUPERVISOR", [("SETOR", "GSTC")]),
    ])
    s.commit()
    yield s
    s.close()


def logado(s, id):
    return auth.descrever_sessao(s.get(Usuario, id), s)


def ve(s, id, **kw):
    # a Escala é quem esconde a Gerência; Horas Extras e o resto seguem a regra geral
    return escopo.chapas_no_escopo(s, logado(s, id), False, sem_gerencia=True, **kw)


def grava(s, id, **kw):
    return escopo.chapas_no_escopo(s, logado(s, id), True, **kw)


INDIRETOS = {"60", "70", "80"}


def test_permissoes_padrao_da_jornada():
    for nivel in ("GERENTE", "COORDENADOR", "SUPERVISOR"):
        permissoes = auth.permissoes_do_nivel(nivel)
        assert {"ver_jornada", "editar_escala", "ver_horas_extras"} <= permissoes
        assert not {"configurar_jornada", "gerenciar_horas_extras"} & permissoes
    assert {"configurar_jornada", "gerenciar_horas_extras"} <= auth.permissoes_do_nivel("ADMINISTRADOR")


def test_administrador_ve_e_grava_todos(sessao):
    assert ve(sessao, ADMIN) is None and grava(sessao, ADMIN) is None


def test_supervisor_so_a_propria_equipe_e_os_indiretos_do_setor(sessao):
    # indiretos: só o setor GOMAN da base dele (60); a Gerência (80) não aparece
    assert ve(sessao, SUP_BACABAL) == {"10", "60"}
    assert grava(sessao, SUP_BACABAL) == {"10", "60"}


def test_supervisor_de_setor_nao_alcanca_o_outro_setor_da_mesma_equipe(sessao):
    assert ve(sessao, SUP_GSTC) - INDIRETOS == {"30"}


def test_gerencia_so_aparece_para_administrador_e_visualizador(sessao):
    s = sessao
    s.add(conta(96, "VISUALIZADOR"))
    s.commit()
    assert ve(s, ADMIN) is None
    assert ve(s, 96) is None  # Visualizador sem vínculo lê tudo, a Gerência incluída
    for quem in (GERENTE, COORDENADOR, SUP_BACABAL, SUP_PEDREIRAS, INDIRETO, SUP_GSTC):
        assert "80" not in (ve(s, quem) or set())
        assert "80" not in (grava(s, quem) or set())
    # fora da Escala (Horas Extras) a Gerência continua visível como antes
    assert "80" in escopo.chapas_no_escopo(s, logado(s, SUP_BACABAL), False)


def test_coordenador_e_gerente_herdam_pela_arvore(sessao):
    assert ve(sessao, COORDENADOR) - INDIRETOS == {"10"}
    assert ve(sessao, GERENTE) - INDIRETOS == {"10", "20"}
    assert grava(sessao, GERENTE) - INDIRETOS == {"10", "20"}


def test_conta_so_de_indiretos_ve_e_grava_apenas_o_setor_dela(sessao):
    # sem vínculo de base, vale qualquer base daquele setor; sem operação
    assert ve(sessao, INDIRETO) == {"70"}
    assert grava(sessao, INDIRETO) == {"70"}


def test_indireto_so_entra_quando_setor_e_base_batem(sessao):
    s = sessao
    s.add(conta(95, "COORDENADOR", [("SETOR_INDIRETO", "FROTA"), ("BASE", "PEDREIRAS")]))
    s.commit()
    # o indireto da FROTA está em BCB (Bacabal), e a conta é de PEDREIRAS
    assert grava(s, 95) == set()
    s.query(AlocacaoIndireto).filter_by(CHAPA="70").update({"BASE": "PDS"})
    s.commit()
    assert grava(s, 95) == {"70"}


def test_setor_indireto_todos_nao_alcanca_a_gerencia(sessao):
    s = sessao
    s.get(Usuario, INDIRETO).vinculos[0].VALOR = "TODOS"
    s.commit()
    assert grava(s, INDIRETO) == {"60", "70"}


def test_conta_sem_vinculo_nao_alcanca_ninguem(sessao):
    assert ve(sessao, SEM_VINCULO) == set() and grava(sessao, SEM_VINCULO) == set()
    assert "ver_jornada" not in logado(sessao, SEM_VINCULO)["permissoes"]
    assert escopo.chapas_no_escopo(sessao, None, False) == set()


def test_desligado_continua_com_quem_cobria_a_filiacao(sessao):
    saidas = [
        {"chapa": "90", "grupo": "Alocado", "base": "Bacabal", "equipe": "MA-BCB-E001M",
         "tipo_equipe": "CONSTRUÇÃO", "setor": "GOMAN"},
        {"chapa": "91", "grupo": "Indireto", "setor": "GOMAN", "base": "BCB"},
        {"chapa": "92", "grupo": "Indireto", "setor": "FROTA", "base": "BCB"},
        # voltou a uma vaga: vale a vaga atual, não a saída antiga
        {"chapa": "20", "grupo": "Alocado", "equipe": "MA-BCB-E001M", "setor": "GOMAN"},
    ]
    assert {"90", "91"} <= ve(sessao, SUP_BACABAL, saidas=saidas)
    assert "20" not in ve(sessao, SUP_BACABAL, saidas=saidas)
    assert "90" not in ve(sessao, SUP_PEDREIRAS, saidas=saidas)
    assert grava(sessao, INDIRETO, saidas=saidas) == {"70", "92"}


def test_documento_por_pessoa_e_por_mes():
    assert escopo.chapa_do_documento("00123_2026-12") == "123"
    assert escopo.no_escopo({"123"}, "000123") and not escopo.no_escopo({"123"}, "124")
    assert escopo.no_escopo(None, "124")


FILIACAO = {
    "10": {"grupo": "Alocado", "base": "BCB", "equipe": "MA-BCB-E001M", "tipo_equipe": "PLANTÃO"},
    "11": {"grupo": "Alocado", "base": "BCB", "equipe": "Folguista 1", "tipo_equipe": "Poda"},
    "20": {"grupo": "Alocado", "base": "PDS", "equipe": "MA-PDS-E002M", "tipo_equipe": "CONSTRUÇÃO"},
    "60": {"grupo": "Indireto", "base": "BCB", "responsavel": "MARIA SOUZA"},
}


@pytest.mark.parametrize("chave", [
    "sob|10|2026-12-20", "hq|0010", "rg|10", "tv|10", "fora|10", "of|10",
    "ini|BCB|MA-BCB-E001", "ini|BCB|FOLGUISTA PODA",
    "cf|2026-12|BCB · MA-BCB-E001M", "cf|2026-12@2026-12-16..2027-01-15|BCB · MA-BCB-E001M/T",
    "cf|2026-12|BCB · FOLGUISTA PODA", "cf|2026-12|BCB · MARIA SOUZA",
])
def test_chaves_de_pessoa_e_equipe_dentro_do_escopo(chave):
    assert escopo.pode_gravar_chave_cfg(chave, {"10", "11", "60"}, FILIACAO, False)


@pytest.mark.parametrize("chave", [
    "sob|20|2026-12-20", "hq|20", "tv|20", "ini|PDS|MA-PDS-E002", "cf|2026-12|PDS · MA-PDS-E002M",
    "cf|2026-12|BCB · EQUIPE QUE NAO EXISTE", "tipos", "hq", "ini",
])
def test_chaves_fora_do_escopo_ou_de_todos_sao_recusadas(chave):
    assert not escopo.pode_gravar_chave_cfg(chave, {"10", "11", "60"}, FILIACAO, False)


def test_chave_de_todos_so_para_quem_configura():
    assert escopo.pode_gravar_chave_cfg("tipos", None, FILIACAO, True)
    assert not escopo.pode_gravar_chave_cfg("tipos", None, FILIACAO, False)
