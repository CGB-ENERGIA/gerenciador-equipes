"""Regras de acesso e de troca pelas rotas, como uma pessoa usaria: um SQLite em
memória com chaves estrangeiras ligadas (para o ON DELETE CASCADE valer como no
Postgres). Não toca no banco de verdade."""

import json
import sys
import io
from datetime import date

import pandas as pd
import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app as modulo_app
from nucleo.equipes import SETORES_NEGOCIO
from rotas.acesso import MAX_CADASTROS_POR_IP
import auth
from rotas import indiretos
from integracoes import integracao
from database.base import Base
from database.models import (
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
    NivelPermissao,
    SetorGerencia,
    Usuario,
    VagaIndireto,
    VinculoUsuario,
)


@pytest.fixture
def Sessao(monkeypatch):
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    event.listen(motor, "connect", lambda con, _: con.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(motor)
    with motor.begin() as con:
        for tabela in ("folgas_docs", "jornada_docs"):
            con.execute(text(f"create table {tabela} (col text, id text, data json, primary key (col, id))"))
    fabrica = sessionmaker(autocommit=False, autoflush=False, bind=motor)
    for nome, modulo in list(sys.modules.items()):
        if nome.startswith(("rotas.", "nucleo.")) and hasattr(modulo, "SessionLocal"):
            monkeypatch.setattr(modulo, "SessionLocal", fabrica)
    monkeypatch.setattr(auth, "SessionLocal", fabrica)
    monkeypatch.setattr(indiretos, "SessionLocal", fabrica)
    monkeypatch.setattr(integracao, "SessionLocal", fabrica)
    monkeypatch.setitem(modulo_app.app.config, "SECRET_KEY", "teste")

    s = fabrica()
    bacabal = Equipe(BASE="BACABAL", PREFIXO="BCB-01")
    pedreiras = Equipe(BASE="PEDREIRAS", PREFIXO="PED-01")
    s.add_all([bacabal, pedreiras])
    s.flush()
    s.add_all([
        ComposicaoEquipe(id=1, equipe_id=bacabal.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO"),
        ComposicaoEquipe(id=2, equipe_id=bacabal.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO"),
        ComposicaoEquipe(id=3, equipe_id=pedreiras.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO"),
        ComposicaoEquipe(id=4, equipe_id=pedreiras.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO"),
        Colaborador(CHAPA="10", NOME="ANA DA MINHA EQUIPE", TIPO_FUNÇÃO="DIRETO", AFASTADO=False),
        Colaborador(CHAPA="30", NOME="BIA DE OUTRA BASE", TIPO_FUNÇÃO="DIRETO", AFASTADO=False),
        Colaborador(CHAPA="40", NOME="CAIO LIVRE", TIPO_FUNÇÃO="DIRETO", AFASTADO=False),
        Colaborador(
            CHAPA="50", NOME="DITO AFASTADO", TIPO_FUNÇÃO="DIRETO", AFASTADO=True,
            JUSTIFICATIVA_AFASTAMENTO="LICENÇA", AFASTADO_POR="alguem",
        ),
        Colaborador(CHAPA="60", NOME="EVA INDIRETA", TIPO_FUNÇÃO="INDIRETO", AFASTADO=False),
        MembroEquipe(composicao_id=1, CHAPA="10"),
        MembroEquipe(composicao_id=3, CHAPA="30"),
        Usuario(id=1, USUARIO="admin", NOME="ADMIN", SENHA_HASH="x", NIVEL="ADMINISTRADOR", ATIVO=True),
        Usuario(id=2, USUARIO="sup", NOME="SUP", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True),
        Usuario(id=3, USUARIO="semvinculo", NOME="SEM", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True),
        Usuario(id=4, USUARIO="gerente", NOME="GER", SENHA_HASH="x", NIVEL="GERENTE", ATIVO=True),
        Usuario(id=5, USUARIO="outroadmin", NOME="ADMIN 2", SENHA_HASH="y", NIVEL="ADMINISTRADOR", ATIVO=True),
        VinculoUsuario(usuario_id=2, TIPO="BASE", VALOR="BACABAL"),
        VinculoUsuario(usuario_id=2, TIPO="TIPO_EQUIPE", VALOR="CONSTRUÇÃO"),
    ])
    s.commit()
    s.close()
    return fabrica


def cliente(usuario_id, senha_hash="x"):
    c = modulo_app.app.test_client()
    with c.session_transaction() as sessao_http:
        sessao_http[auth.CHAVE_SESSAO] = usuario_id
        sessao_http[auth.CHAVE_MARCA_SENHA] = auth.marca_da_senha(senha_hash)
    return c


def ler(Sessao, consulta):
    s = Sessao()
    try:
        return consulta(s)
    finally:
        s.close()


def ocupante(Sessao, vaga):
    membro = ler(Sessao, lambda s: s.query(MembroEquipe).filter_by(composicao_id=vaga).first())
    return membro.CHAPA if membro else None


def colaborador(Sessao, chapa):
    return ler(Sessao, lambda s: s.query(Colaborador).filter_by(CHAPA=chapa).first())


def so_consulta(Sessao, nivel="SUPERVISOR"):
    s = Sessao()
    s.add(NivelPermissao(NIVEL=nivel, PERMISSAO=auth.VER_EQUIPES))
    s.commit()
    s.close()


# ------------------------------------------------------------
# Decisão A: traz ou substitui para as suas equipes, não edita as dos outros
# ------------------------------------------------------------

def test_supervisor_traz_colaborador_de_outra_base_com_confirmacao(Sessao):
    sup = cliente(2)
    r = sup.post("/api/equipes/alocar", json={"composicao_id": 2, "chapa": "30"})
    assert r.status_code == 409 and r.get_json()["conflito"]
    assert ocupante(Sessao, 3) == "30"

    r = sup.post("/api/equipes/alocar", json={"composicao_id": 2, "chapa": "30", "confirmar_transferencia": True})
    assert r.status_code == 200
    assert ocupante(Sessao, 2) == "30" and ocupante(Sessao, 3) is None


def test_supervisor_substitui_na_sua_vaga_por_colaborador_de_outra_base(Sessao):
    r = cliente(2).post("/api/equipes/editar-alocacao", json={
        "composicao_id": 1, "chapa": "30", "confirmar_transferencia": True,
    })
    assert r.status_code == 200
    assert ocupante(Sessao, 1) == "30" and ocupante(Sessao, 3) is None


@pytest.mark.parametrize(
    ("rota", "corpo"),
    [
        ("/api/equipes/alocar", {"composicao_id": 4, "chapa": "40"}),
        ("/api/equipes/editar-alocacao", {"composicao_id": 3, "chapa": "40"}),
        ("/api/equipes/remover", {"composicao_id": 3}),
        ("/api/colaboradores/afastar", {"chapa": "30", "justificativa": "X"}),
        ("/api/colaboradores/observacao", {"chapa": "30", "observacao": "X"}),
        ("/api/colaboradores/tipo-funcao", {"chapa": "30", "tipo_funcao": "INDIRETO"}),
    ],
)
def test_supervisor_nao_edita_outra_base(Sessao, rota, corpo):
    assert cliente(2).post(rota, json=corpo).status_code == 403
    assert ocupante(Sessao, 3) == "30" and ocupante(Sessao, 4) is None
    pessoa = colaborador(Sessao, "30")
    assert not pessoa.AFASTADO and not pessoa.OBSERVACAO and pessoa.TIPO_FUNÇÃO == "DIRETO"


def test_supervisor_nao_esvazia_equipe_de_outra_base(Sessao):
    equipe = ler(Sessao, lambda s: s.query(Equipe).filter_by(PREFIXO="PED-01").first().id)
    assert cliente(2).delete(f"/api/equipes/{equipe}/membros").status_code == 403
    assert ocupante(Sessao, 3) == "30"


def test_supervisor_opera_a_propria_base(Sessao):
    sup = cliente(2)
    assert sup.post("/api/colaboradores/observacao", json={"chapa": "10", "observacao": "X"}).status_code == 200
    assert sup.post("/api/equipes/remover", json={"composicao_id": 1}).status_code == 200


def test_folguista_extra_de_outra_base_exige_vinculo(Sessao):
    s = Sessao()
    folguista = Equipe(BASE="PEDREIRAS", PREFIXO="FOLGUISTA")
    s.add(folguista)
    s.flush()
    vaga = ComposicaoEquipe(
        equipe_id=folguista.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO", ORIGEM="EXTRA"
    )
    s.add(vaga)
    s.flush()
    s.add(MembroEquipe(composicao_id=vaga.id, CHAPA="40"))
    s.commit()
    equipe_id, vaga_id = folguista.id, vaga.id
    s.close()

    sup = cliente(2)
    r = sup.post(f"/api/equipes/{equipe_id}/folguista-extra", json={
        "funcao_er": "ELETRICISTA", "chapa": "50", "setor": SETORES_NEGOCIO[0],
    })
    assert r.status_code == 403
    assert sup.post("/api/equipes/remover", json={"composicao_id": vaga_id}).status_code == 403
    assert ocupante(Sessao, vaga_id) == "40"


def test_administrador_continua_sem_restricao(Sessao):
    assert cliente(1).post("/api/equipes/remover", json={"composicao_id": 3}).status_code == 200


# ------------------------------------------------------------
# Troca: afastado e indireto
# ------------------------------------------------------------

def test_troca_retira_o_afastamento(Sessao):
    r = cliente(2).post("/api/equipes/editar-alocacao", json={"composicao_id": 1, "chapa": "50"})
    assert r.status_code == 200
    assert ocupante(Sessao, 1) == "50"
    pessoa = colaborador(Sessao, "50")
    assert not pessoa.AFASTADO
    assert pessoa.JUSTIFICATIVA_AFASTAMENTO is None and pessoa.AFASTADO_POR is None


def test_troca_recusa_indireto(Sessao):
    r = cliente(2).post("/api/equipes/editar-alocacao", json={"composicao_id": 1, "chapa": "60"})
    assert r.status_code == 400
    assert ocupante(Sessao, 1) == "10"


def planilha_alocacoes(vaga, chapa):
    arquivo = io.BytesIO()
    pd.DataFrame([{"COMPOSICAO_ID": vaga, "CHAPA": chapa}]).to_excel(
        arquivo, index=False, sheet_name="Alocações"
    )
    arquivo.seek(0)
    return {"arquivo": (arquivo, "alocacoes.xlsx")}


def test_planilha_sinaliza_e_retira_o_afastamento(Sessao):
    sup = cliente(2)
    previa = sup.post("/api/alocacoes/planilha/previa", data=planilha_alocacoes(2, 50)).get_json()
    assert previa["alocar"][0]["afastado"] is True

    assert sup.post("/api/alocacoes/planilha/aplicar", data=planilha_alocacoes(2, 50)).status_code == 200
    assert ocupante(Sessao, 2) == "50" and not colaborador(Sessao, "50").AFASTADO


def test_planilha_recusa_indireto(Sessao):
    previa = cliente(2).post("/api/alocacoes/planilha/previa", data=planilha_alocacoes(2, 60)).get_json()
    assert previa["erros"] and not previa["alocar"]


# ------------------------------------------------------------
# Afastar exige permissão e vínculo
# ------------------------------------------------------------

def test_nivel_de_consulta_nao_afasta_nem_reativa(Sessao):
    so_consulta(Sessao)
    sup = cliente(2)
    for chapa in ("10", "40"):
        r = sup.post("/api/colaboradores/afastar", json={"chapa": chapa, "justificativa": "X"})
        assert r.status_code == 403
    assert sup.post("/api/colaboradores/reativar", json={"chapa": "50"}).status_code == 403
    assert ocupante(Sessao, 1) == "10"
    assert colaborador(Sessao, "50").AFASTADO


def test_afastar_alocado_exige_a_permissao_de_remover(Sessao):
    s = Sessao()
    s.add_all([
        NivelPermissao(NIVEL="SUPERVISOR", PERMISSAO=auth.VER_EQUIPES),
        NivelPermissao(NIVEL="SUPERVISOR", PERMISSAO=auth.ALOCAR),
    ])
    s.commit()
    s.close()
    sup = cliente(2)
    assert sup.post("/api/colaboradores/afastar", json={"chapa": "10", "justificativa": "X"}).status_code == 403
    assert sup.post("/api/colaboradores/afastar", json={"chapa": "40", "justificativa": "X"}).status_code == 200


def test_conta_sem_vinculo_nao_afasta_ninguem(Sessao):
    r = cliente(3).post("/api/colaboradores/afastar", json={"chapa": "40", "justificativa": "X"})
    assert r.status_code == 403
    assert not colaborador(Sessao, "40").AFASTADO


def test_supervisor_afasta_livre_e_alocado_da_propria_base(Sessao):
    sup = cliente(2)
    assert sup.post("/api/colaboradores/afastar", json={"chapa": "40", "justificativa": "X"}).status_code == 200
    assert sup.post("/api/colaboradores/afastar", json={"chapa": "10", "justificativa": "X"}).status_code == 200
    assert ocupante(Sessao, 1) is None


# ------------------------------------------------------------
# Conta sem vínculo não acessa dados
# ------------------------------------------------------------

@pytest.mark.parametrize(
    "rota",
    [
        "/api/resumo",
        "/api/pessoas-nao-alocadas",
        "/api/pessoas-afastadas",
        "/api/equipes",
        "/api/alocacoes/planilha",
        "/api/opcoes-alocacao",
        "/api/colaboradores",
    ],
)
def test_conta_sem_vinculo_nao_le_dados(Sessao, rota):
    assert cliente(3).get(rota).status_code == 403


def test_sessao_sem_vinculo_avisa_e_nao_entrega_permissao_de_dados(Sessao):
    dados = cliente(3).get("/api/sessao").get_json()["usuario"]
    assert dados["sem_vinculo"] is True and dados["permissoes"] == ["ver_indiretos"]


def test_vinculo_proprio_e_administrador_continuam_lendo(Sessao):
    for usuario_id in (1, 2):
        assert cliente(usuario_id).get("/api/colaboradores").status_code == 200
    assert cliente(2).get("/api/sessao").get_json()["usuario"]["sem_vinculo"] is False


def test_gerente_com_vinculo_herdado_de_subordinado_continua_lendo(Sessao):
    s = Sessao()
    s.add_all([
        Usuario(id=6, USUARIO="coord", NOME="COORD", SENHA_HASH="x", NIVEL="COORDENADOR", ATIVO=True, RESPONSAVEL_ID=4),
        Usuario(id=7, USUARIO="sup2", NOME="SUP 2", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True, RESPONSAVEL_ID=6),
    ])
    s.flush()
    s.add(VinculoUsuario(usuario_id=7, TIPO="BASE", VALOR="PEDREIRAS"))
    s.commit()
    s.close()
    assert cliente(4).get("/api/colaboradores").status_code == 200
    assert cliente(6).get("/api/colaboradores").status_code == 200


def test_gerenciar_usuarios_continua_sem_vinculo_mas_o_resto_nao(Sessao, gerente_de_usuarios):
    assert gerente_de_usuarios.get("/api/usuarios").status_code == 200
    assert gerente_de_usuarios.get("/api/colaboradores").status_code == 403


# ------------------------------------------------------------
# Troca de chapa mantém os vínculos
# ------------------------------------------------------------

def indireto_com_equipe(Sessao):
    s = Sessao()
    s.add_all([
        Colaborador(CHAPA="70", NOME="FABIO CHEFE", TIPO_FUNÇÃO="INDIRETO", AFASTADO=False),
        Colaborador(CHAPA="71", NOME="GIL SUBORDINADO", TIPO_FUNÇÃO="INDIRETO", AFASTADO=False),
    ])
    s.flush()
    s.add_all([
        AlocacaoIndireto(CHAPA="70", SETOR="FROTA", BASE="BCB", SUBSETOR="OFICINA"),
        AlocacaoIndireto(CHAPA="71", SETOR="FROTA", BASE="BCB", RESPONSAVEL_CHAPA="70"),
        SetorGerencia(SETOR="FROTA", RESPONSAVEL_CHAPA="70", GERENTE_CHAPA="71"),
        SetorGerencia(SETOR="OBRAS", RESPONSAVEL_CHAPA="", GERENTE_CHAPA="70"),
    ])
    s.commit()
    s.close()


def corpo_cadastro(chapa, nome):
    return {
        "chapa": chapa, "nome": nome, "tipo_funcao": "INDIRETO",
        "rateios": [{"rateio": "R1", "grpccusto": "1"}],
    }


def test_trocar_so_a_chapa_mantem_os_vinculos(Sessao):
    indireto_com_equipe(Sessao)
    r = cliente(1).put("/api/colaboradores/cadastro/70", json=corpo_cadastro("7000", "Fabio Chefe"))
    assert r.status_code == 200, r.get_json()

    s = Sessao()
    assert not s.query(Colaborador).filter_by(CHAPA="70").first()
    propria = s.query(AlocacaoIndireto).filter_by(CHAPA="7000").one()
    assert (propria.SETOR, propria.SUBSETOR) == ("FROTA", "OFICINA")
    assert s.query(AlocacaoIndireto).filter_by(CHAPA="71").one().RESPONSAVEL_CHAPA == "7000"
    assert s.query(SetorGerencia).filter_by(SETOR="FROTA").one().RESPONSAVEL_CHAPA == "7000"
    assert s.query(SetorGerencia).filter_by(SETOR="OBRAS").one().GERENTE_CHAPA == "7000"
    s.close()


def test_trocar_a_chapa_leva_ferias_escala_e_conta(Sessao):
    s = Sessao()
    s.get(Usuario, 2).CHAPA = "10"
    s.add(VagaIndireto(SETOR="FROTA", FUNCAO="MOTORISTA", RESPONSAVEL_CHAPA="10"))
    for tabela, col, identificador, dados in (
        ("folgas_docs", "ausencia", "10|2027-01-04|FER", {"chapa": "10", "tipo": "FER", "inicio": "2027-01-04", "fim": "2027-02-02"}),
        ("folgas_docs", "ausencia", "100|2027-01-04|FER", {"chapa": "100", "tipo": "FER"}),
        ("folgas_docs", "baixada", "10", {"trabalho": 60, "folga": 7}),
        ("jornada_docs", "emps", "10", {"mat": "10", "nome": "ANA"}),
        ("jornada_docs", "aj", "10", {"2027-01-05": {"c": "F"}}),
        ("jornada_docs", "pt", "10_2027-01", {"mat": "10"}),
        ("jornada_docs", "tp", "cfg", {"t": {"of|10": {"o": 1}, "sob|10|2027-01-05": 1, "of|100": {"o": 2}, "ini|BCB|X": 3}}),
    ):
        s.execute(text(f"insert into {tabela} (col, id, data) values (:c, :i, :d)"),
                  {"c": col, "i": identificador, "d": json.dumps(dados)})
    s.commit()
    s.close()

    r = cliente(1).put("/api/colaboradores/cadastro/10", json={
        **corpo_cadastro("1000", "ANA DA MINHA EQUIPE"), "tipo_funcao": "DIRETO",
    })
    assert r.status_code == 200, r.get_json()

    s = Sessao()
    folgas_ = {i: json.loads(d) for i, d in s.execute(text("select id, data from folgas_docs"))}
    assert set(folgas_) == {"1000|2027-01-04|FER", "100|2027-01-04|FER", "1000"}
    assert folgas_["1000|2027-01-04|FER"]["chapa"] == "1000"
    jornada = {i: json.loads(d) for i, d in s.execute(text("select id, data from jornada_docs where col <> 'aj'"))}
    assert set(jornada) == {"1000", "1000_2027-01", "cfg"} and jornada["1000"]["mat"] == "1000"
    assert set(jornada["cfg"]["t"]) == {"of|1000", "sob|1000|2027-01-05", "of|100", "ini|BCB|X"}
    assert s.get(Usuario, 2).CHAPA == "1000"
    assert s.query(VagaIndireto).one().RESPONSAVEL_CHAPA == "1000"
    s.close()


def test_trocar_chapa_de_alocado_mantem_a_vaga(Sessao):
    r = cliente(1).put("/api/colaboradores/cadastro/10", json={
        **corpo_cadastro("1000", "ANA DA MINHA EQUIPE"), "tipo_funcao": "DIRETO",
    })
    assert r.status_code == 200, r.get_json()
    assert ocupante(Sessao, 1) == "1000"


def test_trocar_chapa_e_nome_juntos_e_recusado_sem_perder_nada(Sessao):
    indireto_com_equipe(Sessao)
    r = cliente(1).put("/api/colaboradores/cadastro/70", json=corpo_cadastro("7000", "OUTRA PESSOA"))
    assert r.status_code == 409

    s = Sessao()
    assert s.query(AlocacaoIndireto).filter_by(CHAPA="70").one().SETOR == "FROTA"
    assert not s.query(Colaborador).filter_by(CHAPA="7000").first()
    s.close()


# ------------------------------------------------------------
# Auditoria de 12/2026
# ------------------------------------------------------------

def test_nivel_sem_nenhuma_permissao_e_recusado(Sessao):
    r = cliente(1).put("/api/niveis/GERENTE/permissoes", json={"permissoes": []})
    assert r.status_code == 400


def test_carga_da_base_e_so_do_administrador(Sessao):
    """Nem personalizando o nível, nem com a permissão já gravada no banco."""
    todas = list(auth.TODAS_PERMISSOES)
    assert cliente(1).put("/api/niveis/GERENTE/permissoes", json={"permissoes": todas}).status_code == 200
    s = Sessao()
    s.add(NivelPermissao(NIVEL="GERENTE", PERMISSAO=auth.GERENCIAR_HORAS_EXTRAS))
    s.commit()
    s.close()
    permissoes = ler(Sessao, lambda s: auth.permissoes_do_nivel("GERENTE", s))
    assert auth.CONFIGURAR_JORNADA in permissoes and auth.GERENCIAR_HORAS_EXTRAS not in permissoes
    assert auth.GERENCIAR_HORAS_EXTRAS in ler(Sessao, lambda s: auth.permissoes_do_nivel("ADMINISTRADOR", s))


def test_planilha_de_usuarios_sem_a_coluna_responsavel_nao_mexe_nele(Sessao):
    s = Sessao()
    s.get(Usuario, 2).RESPONSAVEL_ID = 4
    s.commit()
    s.close()
    arquivo = io.BytesIO()
    pd.DataFrame([{"USUARIO": "sup", "NOME": "SUP NOVO", "NIVEL": "Supervisor"}]).to_excel(arquivo, index=False)
    arquivo.seek(0)
    r = cliente(1).post("/api/usuarios/planilha/aplicar", data={"arquivo": (arquivo, "u.xlsx")})
    assert r.status_code == 200, r.get_json()
    s = Sessao()
    assert (s.get(Usuario, 2).NOME, s.get(Usuario, 2).RESPONSAVEL_ID) == ("SUP NOVO", 4)
    s.close()


@pytest.mark.parametrize("rota", ["alocar", "remover", "editar-alocacao"])
@pytest.mark.parametrize("vaga_", ["abc", [1], 99999999999])
def test_vaga_malformada_nao_derruba_a_rota(Sessao, rota, vaga_):
    r = cliente(1).post(f"/api/equipes/{rota}", json={"composicao_id": vaga_, "chapa": "40"})
    assert r.status_code == 400


def test_folguista_extra_nao_entra_em_equipe_inativa(Sessao):
    s = Sessao()
    equipe = Equipe(BASE="BACABAL", PREFIXO="FOLGUISTA", ATIVA=False)
    s.add(equipe)
    s.commit()
    numero = equipe.id
    s.close()
    r = cliente(1).post(f"/api/equipes/{numero}/folguista-extra", json={
        "chapa": "40", "funcao_er": "ELETRICISTA", "setor": "GOMAN"})
    assert r.status_code == 400 and "inativa" in r.get_json()["erro"]


def test_opcoes_de_alocacao_so_trazem_o_escopo_da_conta(Sessao):
    assert set(cliente(1).get("/api/opcoes-alocacao").get_json()) == {"BACABAL", "PEDREIRAS"}
    assert set(cliente(2).get("/api/opcoes-alocacao").get_json()) == {"BACABAL"}


# ------------------------------------------------------------
# Ciclo na cadeia de responsáveis
# ------------------------------------------------------------

def alocar_indireto_corpo(chapa, responsavel):
    return {"chapa": chapa, "setor": "FROTA", "base": "BCB", "responsavel_chapa": responsavel}


def test_formulario_e_troca_de_responsavel_recusam_ciclo(Sessao):
    indireto_com_equipe(Sessao)  # 71 responde a 70
    admin = cliente(1)
    assert admin.post("/api/indiretos/alocar", json=alocar_indireto_corpo("70", "71")).status_code == 400
    r = admin.post("/api/indiretos/responsavel", json={"chapas": ["70"], "responsavel_chapa": "71"})
    assert r.status_code == 400
    assert ler(Sessao, lambda s: s.query(AlocacaoIndireto).filter_by(CHAPA="70").one().RESPONSAVEL_CHAPA) is None


def test_chefe_de_setor_continua_respondendo_a_si_mesmo(Sessao):
    indireto_com_equipe(Sessao)
    r = cliente(1).post("/api/indiretos/alocar", json=alocar_indireto_corpo("70", "70"))
    assert r.status_code == 200, r.get_json()


def planilha_indiretos(linhas):
    colunas = ["SETOR", "BASE", "CHAPA RESPONSÁVEL", "CHAPA INDIRETO"]
    arquivo = io.BytesIO()
    pd.DataFrame(linhas, columns=colunas).to_excel(arquivo, index=False, sheet_name="Alocação")
    arquivo.seek(0)
    return arquivo


def test_planilha_de_indiretos_recusa_ciclo_entre_linhas(Sessao):
    indireto_com_equipe(Sessao)
    s = Sessao()
    plano = indiretos.analisar_planilha_indiretos(planilha_indiretos([
        ["FROTA", "BCB", 71, 70],
        ["FROTA", "BCB", 70, 71],
    ]), s)
    s.close()
    assert len(plano["erros"]) >= 1


# ------------------------------------------------------------
# Excluir colaborador com subordinados
# ------------------------------------------------------------

def test_excluir_responsavel_pede_confirmacao_e_nao_deixa_chapa_solta(Sessao):
    indireto_com_equipe(Sessao)
    admin = cliente(1)

    r = admin.delete("/api/colaboradores/cadastro/70")
    assert r.status_code == 409
    assert r.get_json()["subordinados"] == 1 and r.get_json()["setores"] == 2
    assert colaborador(Sessao, "70")

    assert admin.delete("/api/colaboradores/cadastro/70?confirmar_subordinados=1").status_code == 200
    assert not colaborador(Sessao, "70")
    assert ler(Sessao, lambda s: s.query(AlocacaoIndireto).filter_by(CHAPA="71").one().RESPONSAVEL_CHAPA) is None
    assert ler(Sessao, lambda s: s.query(SetorGerencia).count()) == 0


def test_excluir_em_massa_pede_confirmacao_e_ignora_quem_tambem_sai(Sessao):
    indireto_com_equipe(Sessao)
    admin = cliente(1)

    r = admin.post("/api/colaboradores/cadastro/excluir-massa", json={"chapas": ["70"]})
    assert r.status_code == 409 and r.get_json()["subordinados"] == 1

    r = admin.post("/api/colaboradores/cadastro/excluir-massa", json={"chapas": ["70", "71"]})
    assert r.status_code == 409 and r.get_json()["subordinados"] == 0

    r = admin.post("/api/colaboradores/cadastro/excluir-massa", json={
        "chapas": ["70", "71"], "confirmar_subordinados": True,
    })
    assert r.status_code == 200


def test_excluir_sem_dependentes_nao_pede_confirmacao(Sessao):
    assert cliente(1).delete("/api/colaboradores/cadastro/40").status_code == 200


# ------------------------------------------------------------
# Texto com "=" nas exportações
# ------------------------------------------------------------

def celulas_da_resposta(resposta):
    livro = load_workbook(io.BytesIO(resposta.data))
    return {
        (aba.title, celula.value): celula
        for aba in livro.worksheets for linha in aba.iter_rows() for celula in linha
    }


def test_exportacao_grava_texto_com_igual_como_texto(Sessao):
    s = Sessao()
    s.query(Colaborador).filter_by(CHAPA="10").update({"OBSERVACAO": "=1+1"})
    s.commit()
    s.close()

    r = cliente(1).post("/api/exportar-pessoas", json={"alocadas": [{"chapa": "10"}]})
    assert r.status_code == 200, r.get_json()
    celula = celulas_da_resposta(r)[("Colaboradores", "=1+1")]
    assert celula.data_type == "s"


def test_planilha_de_indiretos_protege_texto_e_mantem_as_formulas_dela(Sessao):
    indireto_com_equipe(Sessao)
    s = Sessao()
    s.query(AlocacaoIndireto).filter_by(CHAPA="70").update({"OBSERVACAO": "=2+2"})
    s.commit()
    s.close()

    r = cliente(1).get("/api/indiretos/planilha")
    assert r.status_code == 200
    aba = load_workbook(io.BytesIO(r.data))["Alocação"]
    # C = NOME INDIRETO (preenchido), K = OBSERVAÇÃO, D = CHAPA INDIRETO (fórmula)
    linha = next(n for n in range(2, aba.max_row + 1) if aba.cell(row=n, column=3).value == "FABIO CHEFE")
    assert aba.cell(row=linha, column=11).data_type == "s"
    assert aba.cell(row=linha, column=4).data_type == "f"


# ------------------------------------------------------------
# Sessão depois de trocar a senha
# ------------------------------------------------------------

def test_trocar_a_senha_derruba_as_outras_sessoes_mas_nao_a_atual(Sessao):
    hash_atual = auth.gerar_hash_senha("senha-atual")
    s = Sessao()
    s.query(Usuario).filter_by(id=2).update({"SENHA_HASH": hash_atual})
    s.commit()
    s.close()

    outro_computador = cliente(2, hash_atual)
    este_computador = cliente(2, hash_atual)
    assert outro_computador.get("/api/equipes").status_code == 200

    r = este_computador.put("/api/minha-senha", json={"senha_atual": "senha-atual", "senha_nova": "senha-nova"})
    assert r.status_code == 200, r.get_json()

    assert este_computador.get("/api/equipes").status_code == 200
    assert outro_computador.get("/api/equipes").status_code == 401


def test_administrador_troca_a_senha_de_outro_e_derruba_a_sessao_dele(Sessao):
    sup = cliente(2)
    assert sup.get("/api/equipes").status_code == 200

    admin = cliente(1)
    r = admin.put("/api/usuarios/2", json=corpo_usuario("sup", "SUP", "SUPERVISOR", senha="senha-nova"))
    assert r.status_code == 200, r.get_json()
    assert sup.get("/api/equipes").status_code == 401
    assert admin.get("/api/equipes").status_code == 200


def test_administrador_troca_a_propria_senha_e_continua_logado(Sessao):
    admin = cliente(1)
    r = admin.put("/api/usuarios/1", json=corpo_usuario("admin", "ADMIN", "ADMINISTRADOR", senha="senha-nova"))
    assert r.status_code == 200, r.get_json()
    assert admin.get("/api/equipes").status_code == 200


def test_cookie_sem_marca_da_senha_nao_vale(Sessao):
    c = modulo_app.app.test_client()
    with c.session_transaction() as sessao_http:
        sessao_http[auth.CHAVE_SESSAO] = 1
    assert c.get("/api/equipes").status_code == 401


# ------------------------------------------------------------
# Conta de Administrador e níveis: só Administrador
# ------------------------------------------------------------

@pytest.fixture
def gerente_de_usuarios(Sessao):
    s = Sessao()
    s.add_all([
        NivelPermissao(NIVEL="GERENTE", PERMISSAO=auth.VER_EQUIPES),
        NivelPermissao(NIVEL="GERENTE", PERMISSAO=auth.GERENCIAR_USUARIOS),
    ])
    s.commit()
    s.close()
    return cliente(4)


def corpo_usuario(login, nome, nivel, **extra):
    return {"usuario": login, "nome": nome, "nivel": nivel, "ativo": True, **extra}


def test_gerente_de_usuarios_nao_altera_administrador(Sessao, gerente_de_usuarios):
    r = gerente_de_usuarios.put("/api/usuarios/5", json=corpo_usuario(
        "outroadmin", "ADMIN 2", "ADMINISTRADOR", senha="senha-nova",
    ))
    assert r.status_code == 403
    assert ler(Sessao, lambda s: s.query(Usuario).filter_by(id=5).one().SENHA_HASH) == "y"

    r = gerente_de_usuarios.put("/api/usuarios/5", json=corpo_usuario("outroadmin", "ADMIN 2", "SUPERVISOR"))
    assert r.status_code == 403
    assert gerente_de_usuarios.delete("/api/usuarios/5").status_code == 403
    assert gerente_de_usuarios.post("/api/usuarios/5/desbloquear").status_code == 403
    assert ler(Sessao, lambda s: s.query(Usuario).filter_by(id=5).one().NIVEL) == "ADMINISTRADOR"


def test_gerente_de_usuarios_nao_edita_niveis(Sessao, gerente_de_usuarios):
    r = gerente_de_usuarios.put("/api/niveis/GERENTE/permissoes", json={"permissoes": list(auth.TODAS_PERMISSOES)})
    assert r.status_code == 403
    assert auth.GERENCIAR_VAGAS not in ler(Sessao, lambda s: auth.permissoes_do_nivel("GERENTE", s))


def test_gerente_de_usuarios_nao_altera_administrador_pela_planilha(Sessao, gerente_de_usuarios):
    arquivo = io.BytesIO()
    pd.DataFrame([{"USUARIO": "outroadmin", "NOME": "ADMIN 2", "NIVEL": "Administrador", "SENHA": "senha-nova"}]).to_excel(
        arquivo, index=False
    )
    arquivo.seek(0)
    r = gerente_de_usuarios.post("/api/usuarios/planilha/aplicar", data={"arquivo": (arquivo, "u.xlsx")})
    assert r.status_code == 400
    assert ler(Sessao, lambda s: s.query(Usuario).filter_by(id=5).one().SENHA_HASH) == "y"


def test_gerente_de_usuarios_altera_quem_nao_e_administrador(Sessao, gerente_de_usuarios):
    r = gerente_de_usuarios.put("/api/usuarios/3", json=corpo_usuario("semvinculo", "NOVO NOME", "SUPERVISOR"))
    assert r.status_code == 200


def test_administrador_altera_administrador_e_niveis(Sessao):
    admin = cliente(1)
    assert admin.put("/api/usuarios/5", json=corpo_usuario("outroadmin", "RENOMEADO", "ADMINISTRADOR")).status_code == 200
    r = admin.put("/api/niveis/GERENTE/permissoes", json={"permissoes": [auth.VER_EQUIPES]})
    assert r.status_code == 200
    assert admin.delete("/api/usuarios/5").status_code == 200


# ------------------------------------------------------------
# Vínculo TODOS
# ------------------------------------------------------------

def test_todos_libera_a_dimensao_e_conta_como_vinculo():
    usuario = {"vinculos": {"BASE": ["TODOS"], "TIPO_EQUIPE": ["CONSTRUÇÃO"]}}
    assert auth.pode_atuar_na_base_e_tipo(usuario, "PEDREIRAS", "CONSTRUÇÃO") is True
    assert auth.pode_atuar_na_base_e_tipo(usuario, "BACABAL", "PODA") is False
    assert auth.tem_algum_vinculo({"vinculos": {"SETOR": ["TODOS"]}}) is True
    tudo = {"vinculos": {"BASE": ["TODOS"], "TIPO_EQUIPE": ["TODOS"], "SETOR": ["TODOS"]}}
    assert auth.pode_atuar_na_base_e_tipo(tudo, "QUALQUER", "PODA", setor="GSTC") is True


def test_salvar_todos_descarta_os_valores_avulsos(Sessao):
    r = cliente(1).put("/api/usuarios/3", json=corpo_usuario(
        "semvinculo", "SEM", "SUPERVISOR", vinculos={"BASE": ["BACABAL", "todos"], "SETOR": ["GSTC"]},
    ))
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["usuario"]["vinculos"] == {"BASE": ["TODOS"], "SETOR": ["GSTC"]}
    assert cliente(3).get("/api/colaboradores").status_code == 200


# ------------------------------------------------------------
# Virar indireto libera a vaga
# ------------------------------------------------------------

def test_cadastro_virar_indireto_libera_a_vaga(Sessao):
    r = cliente(1).put("/api/colaboradores/cadastro/10", json={
        **corpo_cadastro("10", "ANA DA MINHA EQUIPE"), "tipo_funcao": "INDIRETO",
    })
    assert r.status_code == 200, r.get_json()
    assert ocupante(Sessao, 1) is None
    assert colaborador(Sessao, "10").TIPO_FUNÇÃO == "INDIRETO"
    assert r.get_json()["vagas_liberadas"][0]["equipe"] == "BCB-01"
    assert "liberada" in r.get_json()["mensagem"]


def test_edicao_em_massa_virar_indireto_libera_as_vagas(Sessao):
    r = cliente(1).post("/api/colaboradores/cadastro/editar-massa", json={
        "chapas": ["10", "30", "40"], "tipo_funcao": "INDIRETO",
    })
    assert r.status_code == 200, r.get_json()
    assert ocupante(Sessao, 1) is None and ocupante(Sessao, 3) is None
    assert len(r.get_json()["vagas_liberadas"]) == 2


def test_botao_direto_indireto_libera_a_vaga_so_com_acesso_a_ela(Sessao):
    sup = cliente(2)
    assert sup.post("/api/colaboradores/tipo-funcao", json={"chapa": "30", "tipo_funcao": "INDIRETO"}).status_code == 403
    assert ocupante(Sessao, 3) == "30"
    r = sup.post("/api/colaboradores/tipo-funcao", json={"chapa": "10", "tipo_funcao": "INDIRETO"})
    assert r.status_code == 200, r.get_json()
    assert ocupante(Sessao, 1) is None and r.get_json()["colaborador"]["alocado"] is False


def test_planilha_do_cadastro_virar_indireto_libera_a_vaga(Sessao):
    from database.importacao.importar_colaboradores import processar_planilha_colaboradores
    arquivo = io.BytesIO()
    pd.DataFrame([{
        "CHAPA": "10", "NOME": "ANA DA MINHA EQUIPE", "FUNÇÃO": "AUX", "ADMISSÃO": "",
        "SEÇÃO": "", "SITUAÇÃO": "ATIVO", "TIPO_FUNÇÃO": "INDIRETO",
    }]).to_excel(arquivo, index=False)
    arquivo.seek(0)
    s = Sessao()
    resumo = processar_planilha_colaboradores(arquivo, s, aplicar=True)
    s.commit()
    s.close()
    assert resumo["vagas_liberadas"] == 1
    assert resumo["detalhes_vagas_liberadas"][0]["chapa"] == "10"
    assert ocupante(Sessao, 1) is None


# ------------------------------------------------------------
# Base errada nos Indiretos e arquivo grande
# ------------------------------------------------------------

def test_planilha_de_indiretos_recusa_base_que_nao_existe(Sessao):
    indireto_com_equipe(Sessao)
    s = Sessao()
    plano = indiretos.analisar_planilha_indiretos(planilha_indiretos([
        ["FROTA", "BCBB", 70, 71],
        ["FROTA", "PDT", 70, 70],
    ]), s)
    s.close()
    assert [e["chapa"] for e in plano["erros"]] == ["71"]
    assert "BCBB" in plano["erros"][0]["erro"]


def test_gerencia_aceita_base_geral_e_os_outros_setores_nao(Sessao):
    assert indiretos.problema_da_base("GERÊNCIA", "GERAL") is None
    assert indiretos.problema_da_base("FROTA", "GERAL")
    assert indiretos.problema_da_base("FROTA", "BCB") is None


def test_arquivo_grande_na_planilha_de_indiretos_explica_o_limite(Sessao):
    grande = io.BytesIO(b"0" * (5 * 1024 * 1024))
    r = cliente(1).post("/api/indiretos/planilha/previa", data={"arquivo": (grande, "x.xlsx")})
    assert r.status_code == 413
    assert "4 MB" in r.get_json()["erro"]


# ------------------------------------------------------------
# "Construção" e "CONSTRUÇÃO" iguais
# ------------------------------------------------------------

def test_tipo_de_equipe_gravado_em_maiusculas_e_vinculo_sem_diferenca(Sessao):
    s = Sessao()
    vaga = s.query(ComposicaoEquipe).filter_by(id=2).one()
    vaga.ESTRUTURA = "Construção"
    s.commit()
    assert s.query(ComposicaoEquipe).filter_by(id=2).one().ESTRUTURA == "CONSTRUÇÃO"
    s.close()
    usuario = {"vinculos": {"BASE": ["bacabal"], "TIPO_EQUIPE": ["Construção"]}}
    assert auth.pode_atuar_na_base_e_tipo(usuario, "BACABAL", "CONSTRUÇÃO") is True


# ------------------------------------------------------------
# Virar Direto não guarda a alocação de indireto
# ------------------------------------------------------------

def alocacao_de_indireto(Sessao, chapa):
    return ler(Sessao, lambda s: s.query(AlocacaoIndireto).filter_by(CHAPA=chapa).first())


def test_virar_direto_apaga_a_alocacao_e_ao_voltar_fica_sem_setor(Sessao):
    indireto_com_equipe(Sessao)  # 71 é indireto da FROTA e responde a 70
    admin = cliente(1)
    r = admin.post("/api/colaboradores/tipo-funcao", json={"chapa": "71", "tipo_funcao": "DIRETO"})
    assert r.status_code == 200, r.get_json()
    assert alocacao_de_indireto(Sessao, "71") is None

    r = admin.post("/api/colaboradores/tipo-funcao", json={"chapa": "71", "tipo_funcao": "INDIRETO"})
    assert r.status_code == 200
    assert alocacao_de_indireto(Sessao, "71") is None


def test_responsavel_que_vira_direto_mantem_quem_responde_a_ele(Sessao):
    indireto_com_equipe(Sessao)
    r = cliente(1).put("/api/colaboradores/cadastro/70", json={
        **corpo_cadastro("70", "FABIO CHEFE"), "tipo_funcao": "DIRETO",
    })
    assert r.status_code == 200, r.get_json()
    assert alocacao_de_indireto(Sessao, "70") is None
    assert alocacao_de_indireto(Sessao, "71").RESPONSAVEL_CHAPA == "70"


def test_edicao_em_massa_virar_direto_apaga_a_alocacao(Sessao):
    indireto_com_equipe(Sessao)
    r = cliente(1).post("/api/colaboradores/cadastro/editar-massa", json={
        "chapas": ["70", "71"], "tipo_funcao": "DIRETO",
    })
    assert r.status_code == 200, r.get_json()
    assert alocacao_de_indireto(Sessao, "70") is None and alocacao_de_indireto(Sessao, "71") is None


# ------------------------------------------------------------
# Lista de usuários montada de uma vez
# ------------------------------------------------------------

def test_lista_de_usuarios_igual_a_descricao_conta_por_conta(Sessao):
    from sqlalchemy.orm import joinedload
    s = Sessao()
    s.add_all([
        Usuario(id=6, USUARIO="coord", NOME="COORD", SENHA_HASH="x", NIVEL="COORDENADOR", ATIVO=True, RESPONSAVEL_ID=4),
        Usuario(id=7, USUARIO="sup2", NOME="SUP 2", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True, RESPONSAVEL_ID=6),
        NivelPermissao(NIVEL="SUPERVISOR", PERMISSAO=auth.VER_EQUIPES),
    ])
    s.flush()
    s.add(VinculoUsuario(usuario_id=7, TIPO="BASE", VALOR="PEDREIRAS"))
    s.commit()
    usuarios = s.query(Usuario).options(joinedload(Usuario.vinculos)).order_by(Usuario.id).all()
    um_a_um = [auth.descrever_usuario(u, session=s) for u in usuarios]
    em_lote = auth.descrever_usuarios(s, usuarios)
    s.close()
    assert em_lote == um_a_um
    gerente = next(d for d in em_lote if d["usuario"] == "gerente")
    assert gerente["vinculos"]["BASE"] == ["PEDREIRAS"]


# ------------------------------------------------------------
# Cadastro de vagas: responsáveis por disciplina
# ------------------------------------------------------------

def vagas_da_equipe(Sessao, equipe_id):
    return ler(Sessao, lambda s: [
        (c.ESTRUTURA, c.FUNÇÃO_ER, c.SETOR, c.SUPERVISOR, c.COORDENADOR, c.membro.CHAPA if c.membro else None)
        for c in s.query(ComposicaoEquipe).filter_by(equipe_id=equipe_id).order_by(ComposicaoEquipe.id).all()
    ])


def test_criar_equipe_e_vagas_com_responsaveis_por_disciplina(Sessao):
    admin = cliente(1)
    r = admin.post("/api/equipes", json={"base": "BACABAL", "prefixo": "NOVA-01"})
    assert r.status_code == 200, r.get_json()
    equipe_id = r.get_json()["equipe"]["id"]

    r = admin.put(f"/api/equipes/{equipe_id}", json={"base": "BACABAL", "prefixo": "NOVA-01", "vagas": [
        {"tipo": "CONSTRUÇÃO", "funcao": "ELETRICISTA", "quantidade": 2, "setor": "GOMAN", "supervisor": "ANA", "coordenador": "BIA"},
        {"tipo": "PODA", "funcao": "PODADOR", "quantidade": 1, "setor": "GSTC", "supervisor": "CAIO", "coordenador": "DITO"},
    ]})
    assert r.status_code == 200, r.get_json()
    vagas = vagas_da_equipe(Sessao, equipe_id)
    assert sorted(v[:5] for v in vagas) == sorted([
        ("CONSTRUÇÃO", "ELETRICISTA", "GOMAN", "ANA", "BIA"),
        ("CONSTRUÇÃO", "ELETRICISTA", "GOMAN", "ANA", "BIA"),
        ("PODA", "PODADOR", "GSTC", "CAIO", "DITO"),
    ])


def test_editar_quantidade_mantem_quem_esta_alocado(Sessao):
    admin = cliente(1)
    equipe_id = ler(Sessao, lambda s: s.query(Equipe).filter_by(PREFIXO="BCB-01").one().id)
    r = admin.put(f"/api/equipes/{equipe_id}", json={"base": "BACABAL", "prefixo": "BCB-01", "vagas": [
        {"tipo": "CONSTRUÇÃO", "funcao": "ELETRICISTA", "quantidade": 3, "setor": "GOMAN", "supervisor": "ANA", "coordenador": ""},
    ]})
    assert r.status_code == 200, r.get_json()
    vagas = vagas_da_equipe(Sessao, equipe_id)
    assert len(vagas) == 3 and [v[5] for v in vagas].count("10") == 1
    assert {v[2] for v in vagas} == {"GOMAN"}


def test_reduzir_abaixo_das_ocupadas_so_com_confirmacao(Sessao):
    admin = cliente(1)
    equipe_id = ler(Sessao, lambda s: s.query(Equipe).filter_by(PREFIXO="BCB-01").one().id)
    corpo = {"base": "BACABAL", "prefixo": "BCB-01", "vagas": [
        {"tipo": "CONSTRUÇÃO", "funcao": "ELETRICISTA", "quantidade": 0},
    ]}
    admin.put(f"/api/equipes/{equipe_id}", json=corpo)
    assert ocupante(Sessao, 1) == "10"

    r = admin.put(f"/api/equipes/{equipe_id}", json={**corpo, "confirmar_remocoes": [1]})
    assert r.status_code == 200, r.get_json()
    assert all(v[5] is None for v in vagas_da_equipe(Sessao, equipe_id))


def test_trocar_o_tipo_da_disciplina_mantem_quem_esta_alocado(Sessao):
    admin = cliente(1)
    equipe_id = ler(Sessao, lambda s: s.query(Equipe).filter_by(PREFIXO="BCB-01").one().id)
    r = admin.put(f"/api/equipes/{equipe_id}", json={"base": "BACABAL", "prefixo": "BCB-01", "vagas": [
        {"tipo": "PODA", "funcao": "ELETRICISTA", "quantidade": 2, "setor": "", "supervisor": "", "coordenador": ""},
        {"tipo": "CONSTRUÇÃO", "funcao": "ELETRICISTA", "quantidade": 0},
    ]})
    assert r.status_code == 200, r.get_json()
    vagas = vagas_da_equipe(Sessao, equipe_id)
    assert {v[0] for v in vagas} == {"PODA"} and [v[5] for v in vagas].count("10") == 1


def test_edicao_em_massa_respeita_responsaveis_por_disciplina(Sessao):
    admin = cliente(1)
    equipe_id = ler(Sessao, lambda s: s.query(Equipe).filter_by(PREFIXO="PED-01").one().id)
    r = admin.post("/api/equipes/edicao-massa", json={"equipes": [{
        "equipe_id": equipe_id, "base": "PEDREIRAS", "prefixo": "PED-01", "confirmar_remocoes": [],
        "vagas": [{"tipo": "CONSTRUÇÃO", "funcao": "ELETRICISTA", "quantidade": 2,
                   "setor": "GSTC", "supervisor": "NOVO SUP", "coordenador": ""}],
    }]})
    assert r.status_code == 200, r.get_json()
    vagas = vagas_da_equipe(Sessao, equipe_id)
    assert {(v[2], v[3]) for v in vagas} == {("GSTC", "NOVO SUP")} and ocupante(Sessao, 3) == "30"


# ------------------------------------------------------------
# Supervisor e coordenador da vaga ligados à conta
# ------------------------------------------------------------

def test_vaga_com_nome_de_conta_fica_ligada_e_renomear_a_conta_atualiza_a_vaga(Sessao):
    s = Sessao()
    s.add(Usuario(id=8, USUARIO="sup.ana", NOME="Ana Paula Souza", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True))
    s.commit()
    vaga = s.query(ComposicaoEquipe).filter_by(id=1).one()
    vaga.SUPERVISOR = "ANA PAULA SOUZA"
    vaga.COORDENADOR = "ALGUEM SEM CONTA"
    s.commit()
    assert (vaga.SUPERVISOR_ID, vaga.COORDENADOR_ID) == (8, None)

    s.query(Usuario).filter_by(id=8).one().NOME = "Ana Paula Souza Lima"
    s.commit()
    assert s.query(ComposicaoEquipe).filter_by(id=1).one().SUPERVISOR == "Ana Paula Souza Lima"
    s.close()


def test_conta_criada_depois_liga_as_vagas_que_ja_tinham_o_nome(Sessao):
    s = Sessao()
    s.query(ComposicaoEquipe).filter_by(id=2).one().COORDENADOR = "BRUNO COSTA"
    s.commit()
    s.add(Usuario(id=9, USUARIO="coord.bruno", NOME="Bruno Costa", SENHA_HASH="x", NIVEL="COORDENADOR", ATIVO=True))
    s.commit()
    assert s.query(ComposicaoEquipe).filter_by(id=2).one().COORDENADOR_ID == 9
    s.close()


def test_nome_de_conta_de_outro_nivel_nao_liga(Sessao):
    s = Sessao()
    s.query(ComposicaoEquipe).filter_by(id=1).one().SUPERVISOR = "GER"
    s.commit()
    assert s.query(ComposicaoEquipe).filter_by(id=1).one().SUPERVISOR_ID is None
    s.close()


def test_lista_de_contas_para_a_tela_de_vagas(Sessao):
    r = cliente(1).get("/api/responsaveis-vaga")
    assert r.status_code == 200
    assert {c["usuario"] for c in r.get_json()} == {"sup", "semvinculo", "gerente"}
    assert cliente(2).get("/api/responsaveis-vaga").status_code == 403


def test_chapa_da_conta_precisa_existir_e_ser_unica(Sessao):
    admin = cliente(1)
    corpo = corpo_usuario("semvinculo", "SEM", "SUPERVISOR")
    assert admin.put("/api/usuarios/3", json={**corpo, "chapa": "999"}).status_code == 400
    r = admin.put("/api/usuarios/3", json={**corpo, "chapa": "40"})
    assert r.status_code == 200 and r.get_json()["usuario"]["chapa"] == "40"
    r = admin.put("/api/usuarios/2", json={**corpo_usuario("sup", "SUP", "SUPERVISOR"), "chapa": "40"})
    assert r.status_code == 400 and "semvinculo" in r.get_json()["erro"]


def test_script_troca_nome_curto_pelo_da_conta_unica(Sessao, monkeypatch, capsys):
    from database import ligar_nomes_das_vagas
    monkeypatch.setattr(ligar_nomes_das_vagas, "SessionLocal", Sessao)
    s = Sessao()
    s.add_all([
        Usuario(id=8, USUARIO="a", NOME="Edson Carlos Rocha", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True),
        Usuario(id=9, USUARIO="b", NOME="Luis Alberto", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True),
        Usuario(id=10, USUARIO="c", NOME="Luis Bento", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True),
    ])
    s.flush()
    s.query(ComposicaoEquipe).filter_by(id=1).one().SUPERVISOR = "EDSON"
    s.query(ComposicaoEquipe).filter_by(id=2).one().SUPERVISOR = "LUIS"
    s.commit()
    s.close()

    ligar_nomes_das_vagas.main(aplicar=False)
    assert ler(Sessao, lambda s: s.query(ComposicaoEquipe).filter_by(id=1).one().SUPERVISOR) == "EDSON"

    ligar_nomes_das_vagas.main(aplicar=True)
    s = Sessao()
    v1, v2 = s.query(ComposicaoEquipe).filter_by(id=1).one(), s.query(ComposicaoEquipe).filter_by(id=2).one()
    assert (v1.SUPERVISOR, v1.SUPERVISOR_ID) == ("Edson Carlos Rocha", 8)
    assert (v2.SUPERVISOR, v2.SUPERVISOR_ID) == ("LUIS", None)
    s.close()
    assert "mais de uma conta" in capsys.readouterr().out


def test_gerente_com_todos_mostra_so_todos_e_o_formulario_recebe_so_o_vinculo_dele(Sessao):
    s = Sessao()
    s.add_all([
        Usuario(id=6, USUARIO="coord", NOME="COORD", SENHA_HASH="x", NIVEL="COORDENADOR", ATIVO=True, RESPONSAVEL_ID=4),
        Usuario(id=7, USUARIO="sup2", NOME="SUP 2", SENHA_HASH="x", NIVEL="SUPERVISOR", ATIVO=True, RESPONSAVEL_ID=6),
    ])
    s.flush()
    s.add_all([
        VinculoUsuario(usuario_id=7, TIPO="BASE", VALOR="PEDREIRAS"),
        VinculoUsuario(usuario_id=7, TIPO="SETOR", VALOR="GSTC"),
        VinculoUsuario(usuario_id=4, TIPO="BASE", VALOR="TODOS"),
    ])
    s.commit()
    s.close()
    gerente = next(u for u in cliente(1).get("/api/usuarios").get_json() if u["usuario"] == "gerente")
    assert gerente["vinculos"]["BASE"] == ["TODOS"]
    assert gerente["vinculos"]["SETOR"] == ["GSTC"]
    assert gerente["vinculos_proprios"] == {"BASE": ["TODOS"]}


def test_coordenador_da_vaga_aceita_conta_de_gerente(Sessao):
    s = Sessao()
    s.query(Usuario).filter_by(id=4).one().NOME = "Cesar Augusto Leal"
    s.commit()
    vaga = s.query(ComposicaoEquipe).filter_by(id=1).one()
    vaga.COORDENADOR = "CESAR AUGUSTO LEAL"
    vaga.SUPERVISOR = "CESAR AUGUSTO LEAL"
    s.commit()
    assert (vaga.COORDENADOR_ID, vaga.SUPERVISOR_ID) == (4, None)
    s.close()
    assert "gerente" in {c["usuario"] for c in cliente(1).get("/api/responsaveis-vaga").get_json()}


def test_supervisor_pode_responder_direto_ao_gerente_e_herda_o_escopo(Sessao):
    admin = cliente(1)
    r = admin.put("/api/usuarios/2", json={**corpo_usuario("sup", "SUP", "SUPERVISOR"), "responsavel_id": 4,
                                            "vinculos": {"BASE": ["BACABAL"], "TIPO_EQUIPE": ["CONSTRUÇÃO"]}})
    assert r.status_code == 200, r.get_json()
    gerente = next(u for u in admin.get("/api/usuarios").get_json() if u["usuario"] == "gerente")
    assert gerente["vinculos"]["BASE"] == ["BACABAL"]
    r = admin.put("/api/usuarios/2", json={**corpo_usuario("sup", "SUP", "SUPERVISOR"), "responsavel_id": 5})
    assert r.status_code == 400 and "Coordenador ou Gerente" in r.get_json()["erro"]
    niveis = {n["valor"]: n for n in admin.get("/api/sessao").get_json()["niveis"]}
    assert niveis["SUPERVISOR"]["niveis_do_responsavel"] == ["COORDENADOR", "GERENTE"]


# ------------------------------------------------------------
# Autocadastro: a pessoa pede o acesso, o administrador aprova
# ------------------------------------------------------------

def pedir_cadastro(usuario="novo", senha="senha-boa", nome="Novo Fulano", chapa="40"):
    c = modulo_app.app.test_client()  # sem login
    corpo = {"usuario": usuario, "nome": nome, "senha": senha}
    if chapa is not None:
        corpo["chapa"] = chapa
    return c, c.post("/api/cadastro", json=corpo)


def conta(Sessao, login):
    return ler(Sessao, lambda s: s.query(Usuario).filter_by(USUARIO=login).first())


def test_cadastro_cria_conta_pendente_sem_acesso(Sessao):
    c, r = pedir_cadastro()
    assert r.status_code == 200
    nova = conta(Sessao, "novo")
    assert nova.PENDENTE and not nova.ATIVO
    assert nova.NIVEL == "SUPERVISOR" and nova.SENHA_HASH != "senha-boa"
    assert nova.CHAPA == "40"  # a matrícula liga a conta ao cadastro

    # com a senha certa ainda nao entra, e a tela recebe o aviso proprio
    r = c.post("/api/login", json={"usuario": "novo", "senha": "senha-boa"})
    assert r.status_code == 403 and r.get_json()["pendente"] is True
    assert c.get("/api/equipes").status_code == 401


def test_cadastro_valida_dados_e_login_repetido(Sessao):
    assert pedir_cadastro(senha="123")[1].status_code == 400
    assert pedir_cadastro(nome="")[1].status_code == 400
    assert pedir_cadastro(usuario="ADMIN")[1].status_code == 400
    assert conta(Sessao, "ADMIN") is None
    assert pedir_cadastro()[1].status_code == 200
    assert pedir_cadastro(usuario="NOVO", chapa="30")[1].status_code == 400


def test_cadastro_exige_matricula_do_cadastro_de_colaboradores(Sessao):
    r = pedir_cadastro(chapa=None)[1]
    assert r.status_code == 400 and "matrícula" in r.get_json()["erro"]
    assert pedir_cadastro(chapa="   ")[1].status_code == 400
    r = pedir_cadastro(chapa="999999")[1]
    assert r.status_code == 400 and "não está no cadastro" in r.get_json()["erro"]
    assert conta(Sessao, "novo") is None
    assert pedir_cadastro(chapa="40.0")[1].status_code == 200  # número que veio do Excel
    outra = pedir_cadastro(usuario="outro", chapa="40")[1]
    assert outra.status_code == 400 and "já está na conta" in outra.get_json()["erro"]


def test_cadastro_nao_deixa_escolher_nivel(Sessao):
    c = modulo_app.app.test_client()
    r = c.post("/api/cadastro", json={
        "usuario": "esperto", "nome": "E", "senha": "senha-boa", "chapa": "40",
        "nivel": "ADMINISTRADOR", "ativo": True, "pendente": False,
    })
    assert r.status_code == 200
    esperta = conta(Sessao, "esperto")
    assert esperta.NIVEL == "SUPERVISOR" and esperta.PENDENTE and not esperta.ATIVO


def test_cadastro_tem_limite_por_ip(Sessao):
    s = Sessao()
    s.add_all([Colaborador(CHAPA=f"9{i}", NOME=f"EXTRA {i}", TIPO_FUNÇÃO="DIRETO", AFASTADO=False) for i in range(MAX_CADASTROS_POR_IP + 1)])
    s.commit()
    s.close()
    for i in range(MAX_CADASTROS_POR_IP):
        assert pedir_cadastro(usuario=f"u{i}", chapa=f"9{i}")[1].status_code == 200
    assert pedir_cadastro(usuario="u-extra", chapa=f"9{MAX_CADASTROS_POR_IP}")[1].status_code == 429


def test_admin_aprova_e_a_pessoa_entra(Sessao):
    c, _ = pedir_cadastro(senha="senha-boa")
    novo_id = conta(Sessao, "novo").id

    r = cliente(1).post(f"/api/usuarios/{novo_id}/aprovar", json={})
    assert r.status_code == 200
    aprovada = conta(Sessao, "novo")
    assert aprovada.ATIVO and not aprovada.PENDENTE

    r = c.post("/api/login", json={"usuario": "novo", "senha": "senha-boa"})
    assert r.status_code == 200
    # aprovada, mas sem vinculo: nao ve dado de equipe ate o admin definir
    assert r.get_json()["usuario"]["sem_vinculo"] is True

    # nao da para aprovar duas vezes nem conta que nunca foi pendente
    assert cliente(1).post(f"/api/usuarios/{novo_id}/aprovar", json={}).status_code == 400
    assert cliente(1).post("/api/usuarios/2/aprovar", json={}).status_code == 400


def test_so_quem_gerencia_usuarios_aprova(Sessao):
    pedir_cadastro()
    novo_id = conta(Sessao, "novo").id
    assert cliente(2).post(f"/api/usuarios/{novo_id}/aprovar", json={}).status_code == 403
    assert modulo_app.app.test_client().post(f"/api/usuarios/{novo_id}/aprovar", json={}).status_code == 401
    assert conta(Sessao, "novo").PENDENTE


def test_aprovar_como_administrador_exige_ser_administrador(Sessao, monkeypatch):
    pedir_cadastro()
    novo_id = conta(Sessao, "novo").id
    # GERENTE com permissao de gerenciar usuarios nao promove a Administrador
    s = Sessao()
    s.add(NivelPermissao(NIVEL="GERENTE", PERMISSAO=auth.GERENCIAR_USUARIOS))
    s.commit()
    s.close()
    r = cliente(4).post(f"/api/usuarios/{novo_id}/aprovar", json={"nivel": "ADMINISTRADOR"})
    assert r.status_code == 403
    assert conta(Sessao, "novo").PENDENTE

    r = cliente(1).post(f"/api/usuarios/{novo_id}/aprovar", json={"nivel": "COORDENADOR"})
    assert r.status_code == 200 and conta(Sessao, "novo").NIVEL == "COORDENADOR"


def test_ativar_pela_edicao_tambem_aprova(Sessao):
    pedir_cadastro()
    novo_id = conta(Sessao, "novo").id
    r = cliente(1).put(f"/api/usuarios/{novo_id}", json=corpo_usuario("novo", "Novo Fulano", "SUPERVISOR"))
    assert r.status_code == 200
    editada = conta(Sessao, "novo")
    assert editada.ATIVO and not editada.PENDENTE


def test_recusar_e_apagar_a_conta_pendente(Sessao):
    pedir_cadastro()
    novo_id = conta(Sessao, "novo").id
    assert cliente(1).delete(f"/api/usuarios/{novo_id}").status_code == 200
    assert conta(Sessao, "novo") is None


# ------------------------------------------------------------
# Fora de operação: afastamento (justificativa) ou desligamento (data)
# ------------------------------------------------------------

def test_desligamento_exige_data_valida(Sessao):
    adm = cliente(1)
    for corpo in (
        {"chapa": "40", "tipo": "desligamento"},
        {"chapa": "40", "tipo": "desligamento", "data_desligamento": "31/12/2026"},
        {"chapa": "40", "tipo": "desligamento", "data_desligamento": "2026-02-30"},
    ):
        assert adm.post("/api/colaboradores/afastar", json=corpo).status_code == 400
    assert not colaborador(Sessao, "40").AFASTADO


def test_desligamento_tira_da_vaga_e_guarda_a_data(Sessao):
    r = cliente(1).post("/api/colaboradores/afastar", json={
        "chapa": "10", "tipo": "desligamento", "data_desligamento": "2026-12-15",
    })
    assert r.status_code == 200
    corpo = r.get_json()["colaborador"]
    assert corpo["desligado"] and corpo["data_desligamento"] == "2026-12-15"
    assert ocupante(Sessao, 1) is None
    c = colaborador(Sessao, "10")
    assert c.AFASTADO and c.DATA_DESLIGAMENTO.isoformat() == "2026-12-15"
    assert not c.JUSTIFICATIVA_AFASTAMENTO


def test_afastamento_continua_exigindo_justificativa_e_nao_tem_data(Sessao):
    adm = cliente(1)
    assert adm.post("/api/colaboradores/afastar", json={"chapa": "40"}).status_code == 400
    assert adm.post("/api/colaboradores/afastar", json={
        "chapa": "40", "justificativa": "LICENÇA", "data_desligamento": "2026-12-15",
    }).status_code == 200
    c = colaborador(Sessao, "40")
    assert c.AFASTADO and c.DATA_DESLIGAMENTO is None


def test_reativar_limpa_o_desligamento_e_aparece_em_fora_de_operacao(Sessao):
    adm = cliente(1)
    adm.post("/api/colaboradores/afastar", json={
        "chapa": "40", "tipo": "desligamento", "data_desligamento": "2026-12-15",
    })
    lista = adm.get("/api/pessoas-afastadas").get_json()
    assert {p["chapa"] for p in lista} == {"40", "50"}
    assert next(p for p in lista if p["chapa"] == "40")["desligado"]
    assert not next(p for p in lista if p["chapa"] == "50")["desligado"]

    assert adm.post("/api/colaboradores/reativar", json={"chapa": "40"}).status_code == 200
    c = colaborador(Sessao, "40")
    assert not c.AFASTADO and c.DATA_DESLIGAMENTO is None


def test_alocar_desligado_volta_a_operar(Sessao):
    adm = cliente(1)
    adm.post("/api/colaboradores/afastar", json={
        "chapa": "40", "tipo": "desligamento", "data_desligamento": "2026-12-15",
    })
    assert adm.post("/api/equipes/alocar", json={"composicao_id": 2, "chapa": "40"}).status_code == 200
    c = colaborador(Sessao, "40")
    assert not c.AFASTADO and c.DATA_DESLIGAMENTO is None


# ------------------------------------------------------------
# Escopo unico: nao ha perfil, o vinculo decide o que a conta ve e altera
# ------------------------------------------------------------

def test_conta_com_vinculo_ve_so_o_proprio_escopo_e_abre_os_indiretos(Sessao):
    equipes = cliente(2).get("/api/equipes").get_json()
    assert {e["base"] for e in equipes} == {"BACABAL"}
    assert cliente(2).get("/api/indiretos").status_code == 200
    assert "perfil" not in cliente(2).get("/api/sessao").get_json()["usuario"]


def test_conta_sem_vinculo_so_abre_os_indiretos(Sessao):
    assert cliente(3).get("/api/indiretos").status_code == 200
    for rota in ("/api/equipes", "/api/resumo", "/api/colaboradores"):
        assert cliente(3).get(rota).status_code == 403, rota


def test_conta_so_com_setor_de_indiretos_nao_opera_equipes(Sessao):
    s = Sessao()
    s.add(VinculoUsuario(usuario_id=3, TIPO="SETOR_INDIRETO", VALOR="ALMOXARIFADO"))
    s.commit()
    s.close()
    c = cliente(3)
    assert c.get("/api/resumo").status_code == 200
    assert c.get("/api/equipes").get_json() == []
    assert c.post("/api/equipes/alocar", json={"composicao_id": 2, "chapa": "40"}).status_code == 403
    assert ocupante(Sessao, 2) is None


def test_indiretos_so_mostram_o_escopo_da_conta(Sessao):
    s = Sessao()
    s.add(Colaborador(CHAPA="61", NOME="FABI INDIRETA", TIPO_FUNÇÃO="INDIRETO", AFASTADO=False))
    s.flush()
    s.add_all([
        AlocacaoIndireto(CHAPA="60", SETOR="ALMOXARIFADO", BASE="BCB", RESPONSAVEL_CHAPA="60"),
        AlocacaoIndireto(CHAPA="61", SETOR="FROTA", BASE="BCB", RESPONSAVEL_CHAPA="61"),
        VinculoUsuario(usuario_id=3, TIPO="SETOR_INDIRETO", VALOR="ALMOXARIFADO"),
    ])
    s.commit()
    s.close()
    pessoas = cliente(3).get("/api/indiretos").get_json()["pessoas"]
    assert {p["chapa"] for p in pessoas if p["alocacao"]} == {"60"}
    todas = cliente(1).get("/api/indiretos").get_json()["pessoas"]
    assert {p["chapa"] for p in todas if p["alocacao"]} == {"60", "61"}


def test_administrador_nao_depende_de_perfil(Sessao):
    dados = cliente(1).get("/api/sessao").get_json()["usuario"]
    assert not dados["le_tudo"] and "alocar" in dados["permissoes"]


# ------------------------------------------------------------
# Exportação do Resumo: afastado/desligado só no arquivo do Administrador
# ------------------------------------------------------------

def cabecalhos_da_exportacao(usuario_id):
    r = cliente(usuario_id).post("/api/exportar-pessoas", json={
        "alocadas": [{"chapa": "10"}],
        "nao_alocadas": [{"chapa": "40"}, {"chapa": "50"}],
    })
    assert r.status_code == 200
    livro = load_workbook(io.BytesIO(r.data))
    return {aba.title: [c.value for c in aba[1]] for aba in livro.worksheets}


COLUNAS_FORA_OPERACAO = ["FORA DE OPERAÇÃO", "JUSTIFICATIVA", "JUSTIFICADO POR", "DATA DA JUSTIFICATIVA"]


def test_exportacao_do_administrador_traz_afastamento_e_desligamento(Sessao):
    abas = cabecalhos_da_exportacao(1)
    for coluna in COLUNAS_FORA_OPERACAO:
        assert coluna in abas["Pessoas não alocadas"]
    assert "AFASTADO" in abas["Colaboradores"] and "DESLIGAMENTO" in abas["Colaboradores"]


def test_exportacao_de_quem_nao_e_administrador_nao_traz_afastamento_nem_desligamento(Sessao):
    abas = cabecalhos_da_exportacao(2)
    for coluna in COLUNAS_FORA_OPERACAO:
        assert coluna not in abas["Pessoas não alocadas"]
    assert "AFASTADO" not in abas["Colaboradores"] and "DESLIGAMENTO" not in abas["Colaboradores"]


# ------------------------------------------------------------
# Indireto aloca e remove só no próprio setor da tela de Indiretos
# ------------------------------------------------------------

def indireto_do_setor(Sessao, setores):
    """Conta 2 (base BACABAL) ganha os setores de indiretos dados."""
    s = Sessao()
    for setor in setores:
        s.add(VinculoUsuario(usuario_id=2, TIPO="SETOR_INDIRETO", VALOR=setor))
    # 60 (indireta do cadastro) e 61 (outra) para alocar
    s.add(Colaborador(CHAPA="61", NOME="FABI INDIRETA", TIPO_FUNÇÃO="INDIRETO", AFASTADO=False))
    s.commit()
    s.close()


def alocar_corpo(chapa, setor, base="BCB", responsavel="60"):
    return {"chapa": chapa, "setor": setor, "base": base, "responsavel_chapa": responsavel}


def alocacao_indireto(Sessao, chapa):
    return ler(Sessao, lambda s: s.query(AlocacaoIndireto).filter_by(CHAPA=chapa).first())


def test_indireto_aloca_e_remove_no_proprio_setor(Sessao):
    indireto_do_setor(Sessao, ["ADMINISTRATIVO"])
    c = cliente(2)
    r = c.post("/api/indiretos/alocar", json=alocar_corpo("60", "administrativo", responsavel="60"))
    assert r.status_code == 200, r.get_json()
    assert alocacao_indireto(Sessao, "60").SETOR == "ADMINISTRATIVO"

    assert c.delete("/api/indiretos/alocacao/60").status_code == 200
    assert alocacao_indireto(Sessao, "60") is None


def test_indireto_nao_aloca_em_outro_setor_pela_api(Sessao):
    indireto_do_setor(Sessao, ["ADMINISTRATIVO"])
    r = cliente(2).post("/api/indiretos/alocar", json=alocar_corpo("60", "FROTA", responsavel="60"))
    assert r.status_code == 403
    assert alocacao_indireto(Sessao, "60") is None


def test_indireto_nao_remove_de_outro_setor(Sessao):
    indireto_do_setor(Sessao, ["ADMINISTRATIVO"])
    r = cliente(1).post("/api/indiretos/alocar", json=alocar_corpo("60", "FROTA", responsavel="60"))
    assert r.status_code == 200
    assert cliente(2).delete("/api/indiretos/alocacao/60").status_code == 403
    assert alocacao_indireto(Sessao, "60") is not None


def test_indireto_com_todos_cobre_todos_os_setores_menos_a_gerencia(Sessao):
    indireto_do_setor(Sessao, ["TODOS"])
    c = cliente(2)
    assert c.post("/api/indiretos/alocar", json=alocar_corpo("60", "FROTA", responsavel="60")).status_code == 200
    r = c.post("/api/indiretos/alocar", json={"chapa": "61", "setor": "GERÊNCIA"})
    assert r.status_code == 403


def test_direto_nao_aloca_indiretos(Sessao):
    r = cliente(2).post("/api/indiretos/alocar", json=alocar_corpo("60", "ADMINISTRATIVO", responsavel="60"))
    assert r.status_code == 403


def test_indireto_sem_setor_nao_aloca_em_lugar_nenhum(Sessao):
    indireto_do_setor(Sessao, [])
    r = cliente(2).post("/api/indiretos/alocar", json=alocar_corpo("60", "ADMINISTRATIVO", responsavel="60"))
    assert r.status_code == 403


def test_indireto_nao_altera_responsavel_organograma_nem_planilha(Sessao):
    indireto_do_setor(Sessao, ["ADMINISTRATIVO"])
    c = cliente(2)
    assert c.post("/api/indiretos/responsavel", json={"chapas": ["60"], "responsavel_chapa": "61"}).status_code == 403
    assert c.post("/api/indiretos/organograma", json={"mudancas": [{"chapa": "60", "responsavel_chapa": "61"}]}).status_code == 403
    assert c.post("/api/indiretos/vagas/definir", json={"setor": "ADMINISTRATIVO", "funcoes": []}).status_code == 403
    assert c.get("/api/indiretos/planilha").status_code == 403


def test_resposta_de_indiretos_diz_onde_a_conta_altera(Sessao):
    indireto_do_setor(Sessao, ["FROTA", "ADMINISTRATIVO"])
    assert cliente(2).get("/api/indiretos").get_json()["pode_alterar"] == {
        "todos": False, "setores": ["ADMINISTRATIVO", "FROTA"],
    }
    assert cliente(1).get("/api/indiretos").get_json()["pode_alterar"]["todos"] is True


# ------------------------------------------------------------
# Motivo de estar fora de operação: só Administrador, Gerente e Coordenador
# ------------------------------------------------------------

CAMPOS_DO_MOTIVO = (
    "justificativa_afastamento", "afastado_por", "afastado_em", "data_desligamento",
)


def conta_com_nivel(Sessao, usuario_id, nivel):
    s = Sessao()
    s.query(Usuario).filter_by(id=usuario_id).update({"NIVEL": nivel})
    s.add(VinculoUsuario(usuario_id=usuario_id, TIPO="BASE", VALOR="TODOS"))
    s.commit()
    s.close()


def afastada_na_lista_de_colaboradores(usuario_id):
    r = cliente(usuario_id).get("/api/colaboradores")
    assert r.status_code == 200
    lista = r.get_json()
    lista = lista.get("colaboradores", lista) if isinstance(lista, dict) else lista
    return next(c for c in lista if c["chapa"] == "50")


def test_supervisor_sabe_que_esta_fora_de_operacao_mas_nao_o_motivo(Sessao):
    pessoa = afastada_na_lista_de_colaboradores(2)
    assert pessoa["afastado"] is True
    assert pessoa["justificativa_afastamento"] == "" and pessoa["afastado_por"] == ""
    assert pessoa["afastado_em"] == "" and pessoa["desligado"] is False
    assert pessoa["data_desligamento"] == ""


@pytest.mark.parametrize("usuario_id, nivel", [(1, "ADMINISTRADOR"), (4, "GERENTE"), (3, "COORDENADOR")])
def test_administrador_gerente_e_coordenador_veem_o_motivo(Sessao, usuario_id, nivel):
    if usuario_id != 1:
        conta_com_nivel(Sessao, usuario_id, nivel)
    pessoa = afastada_na_lista_de_colaboradores(usuario_id)
    assert pessoa["justificativa_afastamento"] == "LICENÇA"
    assert pessoa["afastado_por"] == "alguem"


def test_lista_de_afastados_tambem_esconde_o_motivo_do_supervisor(Sessao):
    lista = cliente(2).get("/api/pessoas-afastadas").get_json()
    linha = next(p for p in lista if p["chapa"] == "50")
    assert linha["justificativa"] == "" and linha["afastado_por"] == ""
    admin = cliente(1).get("/api/pessoas-afastadas").get_json()
    assert next(p for p in admin if p["chapa"] == "50")["justificativa"] == "LICENÇA"


def test_resposta_de_afastar_do_supervisor_nao_devolve_o_motivo(Sessao):
    r = cliente(2).post("/api/colaboradores/afastar", json={"chapa": "10", "justificativa": "ATESTADO"})
    assert r.status_code == 200
    assert r.get_json()["colaborador"]["justificativa_afastamento"] == ""
    # mas o motivo foi gravado: o administrador enxerga
    assert colaborador(Sessao, "10").JUSTIFICATIVA_AFASTAMENTO == "ATESTADO"


def test_sessao_diz_quem_ve_o_motivo(Sessao):
    assert cliente(1).get("/api/sessao").get_json()["usuario"]["ve_motivo"] is True
    assert cliente(2).get("/api/sessao").get_json()["usuario"]["ve_motivo"] is False


def test_exportacao_de_gerente_traz_o_motivo_e_a_de_supervisor_nao(Sessao):
    conta_com_nivel(Sessao, 4, "GERENTE")
    assert "JUSTIFICATIVA" in cabecalhos_da_exportacao(4)["Pessoas não alocadas"]
    assert "JUSTIFICATIVA" not in cabecalhos_da_exportacao(2)["Pessoas não alocadas"]


# ------------------------------------------------------------
# Exportação: alocadas/não alocadas no escopo da conta; cadastro inteiro para todos
# ------------------------------------------------------------

def linhas_da_aba(usuario_id, aba, alocadas, nao_alocadas=()):
    r = cliente(usuario_id).post("/api/exportar-pessoas", json={
        "alocadas": [{"chapa": c} for c in alocadas],
        "nao_alocadas": [{"chapa": c} for c in nao_alocadas],
    })
    assert r.status_code == 200
    planilha = load_workbook(io.BytesIO(r.data))[aba]
    cabecalho = [c.value for c in planilha[1]]
    return [dict(zip(cabecalho, [c.value for c in linha])) for linha in planilha.iter_rows(min_row=2)]


def test_exportacao_do_supervisor_so_leva_alocadas_do_proprio_escopo(Sessao):
    # 10 esta em BACABAL (dele) e 30 em PEDREIRAS (fora do vinculo), mesmo a tela mandando os dois
    chapas = {l["CHAPA"] for l in linhas_da_aba(2, "Pessoas alocadas", ["10", "30"])}
    assert chapas == {"10"}


def test_exportacao_do_administrador_leva_todas_as_alocadas_pedidas(Sessao):
    chapas = {l["CHAPA"] for l in linhas_da_aba(1, "Pessoas alocadas", ["10", "30"])}
    assert chapas == {"10", "30"}


def test_exportacao_nao_entrega_alocado_pedido_como_nao_alocado(Sessao):
    # 10 esta alocado: pedir como "nao alocado" nao o faz aparecer nessa aba
    assert linhas_da_aba(1, "Pessoas não alocadas", [], ["10"]) == []


@pytest.mark.parametrize("usuario_id", [1, 2])
def test_aba_colaboradores_traz_o_cadastro_inteiro_para_qualquer_conta(Sessao, usuario_id):
    chapas = {str(l["CHAPA"]) for l in linhas_da_aba(usuario_id, "Colaboradores", [])}
    assert {"10", "30", "40", "50", "60"} <= chapas


# ------------------------------------------------------------
# Direto com "Setor de indiretos": opera as equipes dele e aloca nos Indiretos do setor
# ------------------------------------------------------------

def direto_com_setor_de_indiretos(Sessao, setores):
    s = Sessao()
    for setor in setores:
        s.add(VinculoUsuario(usuario_id=2, TIPO="SETOR_INDIRETO", VALOR=setor))
    s.commit()
    s.close()


def test_direto_com_setor_de_indiretos_aloca_e_remove_nesse_setor(Sessao):
    direto_com_setor_de_indiretos(Sessao, ["GOMAN"])
    c = cliente(2)
    r = c.post("/api/indiretos/alocar", json=alocar_corpo("60", "goman", base="BCB", responsavel="60"))
    assert r.status_code == 200, r.get_json()
    assert alocacao_indireto(Sessao, "60").SETOR == "GOMAN"
    assert c.delete("/api/indiretos/alocacao/60").status_code == 200


def test_nos_indiretos_setor_e_base_valem_juntos(Sessao):
    # o vinculo de base dele e BACABAL (BCB): outra base do mesmo setor e recusada
    direto_com_setor_de_indiretos(Sessao, ["GOMAN"])
    c = cliente(2)
    r = c.post("/api/indiretos/alocar", json=alocar_corpo("60", "GOMAN", base="BCB", responsavel="60"))
    assert r.status_code == 200, r.get_json()
    for base in ("ITM", "STI"):
        r = c.post("/api/indiretos/alocar", json=alocar_corpo("60", "GOMAN", base=base, responsavel="60"))
        assert r.status_code == 403, base


def test_direto_com_setor_de_indiretos_nao_aloca_em_outro_setor(Sessao):
    direto_com_setor_de_indiretos(Sessao, ["GOMAN"])
    r = cliente(2).post("/api/indiretos/alocar", json=alocar_corpo("60", "FROTA", responsavel="60"))
    assert r.status_code == 403
    assert alocacao_indireto(Sessao, "60") is None


def test_direto_com_setor_de_indiretos_continua_operando_so_a_propria_base(Sessao):
    direto_com_setor_de_indiretos(Sessao, ["GOMAN"])
    c = cliente(2)
    assert {e["base"] for e in c.get("/api/equipes").get_json()} == {"BACABAL"}
    assert c.post("/api/equipes/alocar", json={"composicao_id": 4, "chapa": "40"}).status_code == 403


def test_direto_com_setor_de_indiretos_nao_mexe_no_resto_dos_indiretos(Sessao):
    direto_com_setor_de_indiretos(Sessao, ["GOMAN"])
    c = cliente(2)
    assert c.post("/api/indiretos/responsavel", json={"chapas": ["60"], "responsavel_chapa": "61"}).status_code == 403
    assert c.get("/api/indiretos/planilha").status_code == 403
    assert cliente(2).get("/api/indiretos").get_json()["pode_alterar"]["setores"] == ["GOMAN"]


def test_direto_sem_vinculo_de_operacao_mas_com_setor_de_indiretos_aloca_so_la(Sessao):
    s = Sessao()
    s.add(VinculoUsuario(usuario_id=3, TIPO="SETOR_INDIRETO", VALOR="GOMAN"))
    s.add(Colaborador(CHAPA="61", NOME="FABI INDIRETA", TIPO_FUNÇÃO="INDIRETO", AFASTADO=False))
    s.commit()
    s.close()
    c = cliente(3)
    assert c.get("/api/equipes").get_json() == []
    assert c.post("/api/indiretos/alocar", json=alocar_corpo("60", "GOMAN", responsavel="60")).status_code == 200


def vaga_extra_de_pedreiras(Sessao):
    s = Sessao()
    folguista = Equipe(BASE="PEDREIRAS", PREFIXO="FOLGUISTA-2")
    s.add(folguista)
    s.flush()
    livre = ComposicaoEquipe(equipe_id=folguista.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO", ORIGEM="EXTRA")
    ocupada = ComposicaoEquipe(equipe_id=folguista.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO", ORIGEM="EXTRA")
    s.add_all([livre, ocupada])
    s.flush()
    s.add(MembroEquipe(composicao_id=ocupada.id, CHAPA="40"))
    s.commit()
    ids = livre.id, ocupada.id
    s.close()
    return ids


def test_conta_nao_exclui_vaga_extra_nem_tira_ocupante_de_fora_do_escopo(Sessao):
    livre, ocupada = vaga_extra_de_pedreiras(Sessao)
    c = cliente(2)
    # a vaga extra e de PEDREIRAS, fora do escopo dele
    assert c.delete(f"/api/equipes/vagas/{livre}").status_code == 403
    assert c.post("/api/equipes/remover", json={"composicao_id": ocupada}).status_code == 403
    assert ocupante(Sessao, ocupada) == "40"


def test_direto_continua_excluindo_vaga_extra_do_proprio_escopo(Sessao):
    s = Sessao()
    equipe = s.query(Equipe).filter_by(BASE="BACABAL").first()
    vaga = ComposicaoEquipe(equipe_id=equipe.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO", ORIGEM="EXTRA")
    s.add(vaga)
    s.commit()
    vaga_id = vaga.id
    s.close()
    assert cliente(2).delete(f"/api/equipes/vagas/{vaga_id}").status_code == 200


# ------------------------------------------------------------
# Equipe extra (só realizado) e equipe inativa (colaboradores ficam livres)
# ------------------------------------------------------------

def equipe_bacabal(Sessao):
    return ler(Sessao, lambda s: s.query(Equipe).filter_by(BASE="BACABAL").first().id)


def grupo_do_resumo(usuario_id=1, base="BCB"):
    resumo = cliente(usuario_id).get("/api/resumo").get_json()
    bases = {b["codigo"]: b for b in resumo["bases"]}
    return bases[base]["grupos"][0] if base in bases and bases[base]["grupos"] else None


def totais(grupo):
    return {f["funcao"]: (f["vagas"], f["alocados"]) for f in grupo["funcoes"]}


def test_equipe_comum_conta_vaga_e_alocado(Sessao):
    assert totais(grupo_do_resumo()) == {"ELETRICISTA": (2, 1)}


def test_equipe_extra_conta_so_no_realizado(Sessao):
    eq = equipe_bacabal(Sessao)
    r = cliente(1).put(f"/api/equipes/{eq}", json={"base": "BACABAL", "prefixo": "BCB-01", "extra": True})
    assert r.status_code == 200 and r.get_json()["equipe"]["extra"] is True
    grupo = grupo_do_resumo()
    # vagas 0, alocados 1 (o 10): previsto zero, realizado um
    assert totais(grupo) == {"ELETRICISTA": (0, 1)}
    assert grupo["prefixos_extra"] == ["BCB-01"]
    assert grupo["funcoes"][0]["extra"] == 1 and grupo["funcoes"][0]["diferenca"] == 1


def test_equipes_expoem_extra_e_ativa(Sessao):
    cliente(1).put(f"/api/equipes/{equipe_bacabal(Sessao)}", json={"base": "BACABAL", "prefixo": "BCB-01", "extra": True})
    lista = {e["prefixo"]: e for e in cliente(1).get("/api/equipes").get_json()}
    assert lista["BCB-01"]["extra"] is True and lista["BCB-01"]["ativa"] is True
    assert lista["PED-01"]["extra"] is False


def test_inativar_libera_os_colaboradores_e_some_das_listas(Sessao):
    eq = equipe_bacabal(Sessao)
    r = cliente(1).put(f"/api/equipes/{eq}", json={"base": "BACABAL", "prefixo": "BCB-01", "ativa": False})
    assert r.status_code == 200 and r.get_json()["liberados"] == 1
    assert ocupante(Sessao, 1) is None                      # o 10 ficou livre
    assert colaborador(Sessao, "10") is not None            # a pessoa continua no cadastro
    assert "BCB-01" not in {e["prefixo"] for e in cliente(1).get("/api/equipes").get_json()}
    incluindo = {e["prefixo"]: e for e in cliente(1).get("/api/equipes?incluir_inativas=1").get_json()}
    assert incluindo["BCB-01"]["ativa"] is False
    opcoes = cliente(1).get("/api/opcoes-alocacao").get_json()
    assert "BACABAL" not in opcoes or all(e["prefixo"] != "BCB-01" for e in opcoes["BACABAL"])
    assert grupo_do_resumo(base="BCB") is None              # fora do Resumo


def test_equipe_inativa_nao_recebe_alocacao(Sessao):
    eq = equipe_bacabal(Sessao)
    cliente(1).put(f"/api/equipes/{eq}", json={"base": "BACABAL", "prefixo": "BCB-01", "ativa": False})
    r = cliente(1).post("/api/equipes/alocar", json={"composicao_id": 2, "chapa": "40"})
    assert r.status_code == 400 and "inativa" in r.get_json()["erro"]
    assert ocupante(Sessao, 2) is None


def test_reativar_traz_a_equipe_de_volta_sem_devolver_ninguem(Sessao):
    eq = equipe_bacabal(Sessao)
    cliente(1).put(f"/api/equipes/{eq}", json={"base": "BACABAL", "prefixo": "BCB-01", "ativa": False})
    cliente(1).put(f"/api/equipes/{eq}", json={"base": "BACABAL", "prefixo": "BCB-01", "ativa": True})
    assert "BCB-01" in {e["prefixo"] for e in cliente(1).get("/api/equipes").get_json()}
    assert ocupante(Sessao, 1) is None
    assert cliente(1).post("/api/equipes/alocar", json={"composicao_id": 2, "chapa": "40"}).status_code == 200


def test_so_o_administrador_marca_extra_ou_inativa(Sessao):
    s = Sessao()
    for permissao in (auth.VER_EQUIPES, auth.GERENCIAR_VAGAS):
        s.add(NivelPermissao(NIVEL="SUPERVISOR", PERMISSAO=permissao))
    s.commit()
    s.close()
    eq = equipe_bacabal(Sessao)
    c = cliente(2)
    corpo = {"base": "BACABAL", "prefixo": "BCB-01"}
    assert c.put(f"/api/equipes/{eq}", json={**corpo, "extra": True}).status_code == 403
    assert c.put(f"/api/equipes/{eq}", json={**corpo, "ativa": False}).status_code == 403
    assert ocupante(Sessao, 1) == "10"
    # mandar o mesmo valor que já está não é mudança
    assert c.put(f"/api/equipes/{eq}", json={**corpo, "extra": False, "ativa": True}).status_code == 200


def test_criar_equipe_extra_so_administrador(Sessao):
    assert cliente(1).post("/api/equipes", json={"base": "BACABAL", "prefixo": "EXTRA-1", "extra": True}).status_code == 200
    lista = {e["prefixo"]: e for e in cliente(1).get("/api/equipes").get_json()}
    assert lista["EXTRA-1"]["extra"] is True


# ------------------------------------------------------------
# O setor da operação e o dos Indiretos são o mesmo (GOMAN = GOMAN)
# ------------------------------------------------------------

def vinculo_de_setor(Sessao, usuario_id, *setores):
    s = Sessao()
    for setor in setores:
        s.add(VinculoUsuario(usuario_id=usuario_id, TIPO="SETOR", VALOR=setor))
    s.commit()
    s.close()


def vagas_com_setor(Sessao, *setores):
    s = Sessao()
    equipe = s.query(Equipe).filter_by(BASE="BACABAL").first()
    for setor in setores:
        s.add(ComposicaoEquipe(equipe_id=equipe.id, FUNÇÃO_ER="ELETRICISTA", ESTRUTURA="CONSTRUÇÃO", SETOR=setor))
    s.commit()
    s.close()


def test_setor_da_operacao_vale_nos_indiretos_sem_marcar_setor_de_indiretos(Sessao):
    vinculo_de_setor(Sessao, 2, "GOMAN")
    c = cliente(2)
    r = c.post("/api/indiretos/alocar", json=alocar_corpo("60", "GOMAN", base="BCB", responsavel="60"))
    assert r.status_code == 200, r.get_json()
    assert c.delete("/api/indiretos/alocacao/60").status_code == 200
    # outro setor continua fora
    assert c.post("/api/indiretos/alocar", json=alocar_corpo("60", "FROTA", responsavel="60")).status_code == 403


def test_mescla_ignora_maiusculas_e_espacos_no_nome_do_setor(Sessao):
    vinculo_de_setor(Sessao, 2, " goman ")
    r = cliente(2).post("/api/indiretos/alocar", json=alocar_corpo("60", "Goman", responsavel="60"))
    assert r.status_code == 200, r.get_json()


def test_pode_alterar_lista_os_setores_vindos_da_operacao_e_dos_indiretos(Sessao):
    vinculo_de_setor(Sessao, 2, "GOMAN", "GSTC")
    direto_com_setor_de_indiretos(Sessao, ["ADMINISTRATIVO"])
    assert cliente(2).get("/api/indiretos").get_json()["pode_alterar"]["setores"] == [
        "ADMINISTRATIVO", "GOMAN", "GSTC",
    ]


def test_setor_todos_da_operacao_vale_so_para_setores_que_existem_na_operacao(Sessao):
    vagas_com_setor(Sessao, "GOMAN", "GSTC")
    vinculo_de_setor(Sessao, 2, "TODOS")
    c = cliente(2)
    assert c.get("/api/indiretos").get_json()["pode_alterar"]["setores"] == ["GOMAN", "GSTC"]
    assert c.post("/api/indiretos/alocar", json=alocar_corpo("60", "GSTC", responsavel="60")).status_code == 200
    # setor que so existe nos Indiretos nao entra pelo TODOS da operacao
    assert c.post("/api/indiretos/alocar", json=alocar_corpo("60", "ADMINISTRATIVO", responsavel="60")).status_code == 403
    assert c.post("/api/indiretos/alocar", json=alocar_corpo("60", "GERÊNCIA", responsavel="60")).status_code == 403


def test_sem_vinculo_de_setor_a_conta_continua_so_consultando_os_indiretos(Sessao):
    assert cliente(2).get("/api/indiretos").get_json()["pode_alterar"]["setores"] == []
    assert cliente(2).post("/api/indiretos/alocar", json=alocar_corpo("60", "GOMAN", responsavel="60")).status_code == 403


def test_coordenador_herda_o_setor_dos_supervisores_tambem_nos_indiretos(Sessao):
    s = Sessao()
    s.query(Usuario).filter_by(id=4).update({"NIVEL": "COORDENADOR"})
    s.query(Usuario).filter_by(id=2).update({"RESPONSAVEL_ID": 4})
    s.add(VinculoUsuario(usuario_id=2, TIPO="SETOR", VALOR="GOMAN"))
    s.commit()
    s.close()
    assert cliente(4).get("/api/indiretos").get_json()["pode_alterar"]["setores"] == ["GOMAN"]


# ------------------------------------------------------------
# Integração: base-resumo em JSON para o módulo Horas Extras (só leitura, com chave)
# ------------------------------------------------------------

CHAVE_INTEGRACAO = "chave-de-teste-123"


def chamar_integracao(monkeypatch, chave=CHAVE_INTEGRACAO, configurada=CHAVE_INTEGRACAO):
    if configurada is None:
        monkeypatch.delenv("INTEGRACAO_TOKEN", raising=False)
    else:
        monkeypatch.setenv("INTEGRACAO_TOKEN", configurada)
    cabecalhos = {"Authorization": f"Bearer {chave}"} if chave else {}
    return modulo_app.app.test_client().get("/api/integracao/base-resumo", headers=cabecalhos)


def linhas_da_integracao(monkeypatch):
    r = chamar_integracao(monkeypatch)
    assert r.status_code == 200, r.get_json()
    return {l["chapa"]: l for l in r.get_json()["linhas"]}


def test_integracao_sem_chave_configurada_fica_desligada(Sessao, monkeypatch):
    assert chamar_integracao(monkeypatch, configurada=None).status_code == 503


def test_integracao_recusa_chave_errada_ou_ausente(Sessao, monkeypatch):
    assert chamar_integracao(monkeypatch, chave="outra").status_code == 401
    assert chamar_integracao(monkeypatch, chave="").status_code == 401


def test_integracao_nao_aceita_o_login_de_usuario(Sessao, monkeypatch):
    # administrador logado, mas sem a chave: nao basta
    monkeypatch.setenv("INTEGRACAO_TOKEN", CHAVE_INTEGRACAO)
    assert cliente(1).get("/api/integracao/base-resumo").status_code == 401


def test_integracao_traz_o_grupo_de_cada_chapa(Sessao, monkeypatch):
    linhas = linhas_da_integracao(monkeypatch)
    assert linhas["10"]["grupo"] == "Alocado"
    assert linhas["30"]["grupo"] == "Alocado"
    assert linhas["40"]["grupo"] == "Não alocado"      # direto sem vaga
    assert linhas["60"]["grupo"] == "Sem vínculo"      # indireto fora da tela de Indiretos


def test_integracao_alocado_traz_equipe_vaga_e_responsaveis(Sessao, monkeypatch):
    s = Sessao()
    s.query(ComposicaoEquipe).filter_by(id=1).update(
        {"SETOR": "GOMAN", "SUPERVISOR": "SUP UM", "COORDENADOR": "COORD UM"}
    )
    s.commit()
    s.close()
    ana = linhas_da_integracao(monkeypatch)["10"]
    assert (ana["base"], ana["equipe"], ana["funcao_vaga"], ana["vaga"]) == ("BACABAL", "BCB-01", "ELETRICISTA", "PADRÃO")
    assert (ana["setor"], ana["supervisor"], ana["coordenador"]) == ("GOMAN", "SUP UM", "COORD UM")
    assert ana["tipo_equipe"] == "CONSTRUÇÃO"


def test_integracao_vaga_de_equipe_extra_vai_como_extra(Sessao, monkeypatch):
    cliente(1).put(f"/api/equipes/{equipe_bacabal(Sessao)}", json={"base": "BACABAL", "prefixo": "BCB-01", "extra": True})
    assert linhas_da_integracao(monkeypatch)["10"]["vaga"] == "EXTRA"


def test_integracao_indireto_alocado_traz_setor_responsavel_e_chefe(Sessao, monkeypatch):
    indireto_com_equipe(Sessao)
    s = Sessao()
    s.query(Colaborador).filter_by(CHAPA="70").update({"TIPO_FUNÇÃO": "INDIRETO"})
    s.commit()
    s.close()
    linhas = linhas_da_integracao(monkeypatch)
    assert linhas["71"]["grupo"] == "Indireto"
    assert linhas["71"]["setor"] == "FROTA" and linhas["71"]["chapa_chefe"] == "70"
    assert linhas["71"]["chapa_responsavel"] == "70" and linhas["71"]["responsavel"] == "FABIO CHEFE"


def test_integracao_fora_de_operacao_vai_so_como_marca_sem_motivo(Sessao, monkeypatch):
    s = Sessao()
    s.query(Colaborador).filter_by(CHAPA="50").update({
        "DATA_DESLIGAMENTO": __import__("datetime").date(2026, 12, 1),
    })
    s.commit()
    s.close()
    linhas = linhas_da_integracao(monkeypatch)
    assert linhas["50"]["fora_operacao"] == "FORA DE OPERAÇÃO"
    assert "fora_operacao" not in linhas["10"]
    # nada do motivo sai: nem justificativa, nem data, nem quem registrou, nem o tipo
    # o nome da pessoa de teste ("DITO AFASTADO") não conta como vazamento
    texto = str(linhas["50"]).lower().replace("dito afastado", "")
    for proibido in ("licença", "alguem", "justificativa", "desligamento", "afastado", "2026-12-01", "01/12/2026"):
        assert proibido not in texto, proibido
    for campo in ("justificativa", "justificado_por", "data_justificativa", "desligamento", "afastado"):
        assert campo not in linhas["50"]


def test_integracao_nao_leva_a_observacao_do_colaborador(Sessao, monkeypatch):
    # texto livre do Banco de Dados: costuma trazer o motivo do afastamento (inclusive saude)
    s = Sessao()
    s.query(Colaborador).filter_by(CHAPA="10").update({"OBSERVACAO": "AFASTADO - ATESTADO MEDICO"})
    s.commit()
    s.close()
    ana = linhas_da_integracao(monkeypatch)["10"]
    assert "observacao" not in ana
    assert "atestado" not in str(ana).lower()


def test_integracao_nao_exige_escopo_traz_todas_as_bases(Sessao, monkeypatch):
    linhas = linhas_da_integracao(monkeypatch)
    assert {linhas[c]["base"] for c in ("10", "30")} == {"BACABAL", "PEDREIRAS"}
    assert len(linhas) == 5      # cadastro inteiro: 10, 30, 40, 50, 60


def planilha_de_cadastro(**extra):
    linha = {"CHAPA": "10", "NOME": "ANA DA MINHA EQUIPE", "FUNÇÃO": "AUX", "ADMISSÃO": "", "SEÇÃO": "",
             "SITUAÇÃO": "ATIVO", "TIPO_FUNÇÃO": "DIRETO", **extra}
    arquivo = io.BytesIO()
    # linhas do modelo que só têm o PROCX não contam
    pd.DataFrame([linha, {"TIPO_FUNÇÃO": "VERIFICAR"}]).to_excel(arquivo, index=False)
    arquivo.seek(0)
    return arquivo


def test_planilha_grava_sexo_e_limite_de_ferias_sem_apagar_no_vazio(Sessao):
    from database.importacao.importar_colaboradores import processar_planilha_colaboradores
    def importar(**extra):
        s = Sessao()
        resumo = processar_planilha_colaboradores(planilha_de_cadastro(**extra), s, aplicar=True)
        s.commit()
        pessoa_ = s.query(Colaborador).filter_by(CHAPA="10").one()
        s.close()
        return resumo, (pessoa_.SEXO, pessoa_.DATA_LIMITE_FERIAS)

    resumo, gravado = importar(**{"SEXO": "f", "DATA LIMITE FÉRIAS": "31/03/2027"})
    assert resumo["erros"] == [] and gravado == ("F", date(2027, 3, 31))
    assert importar(**{"SEXO": "", "DATA LIMITE FÉRIAS": ""})[1] == ("F", date(2027, 3, 31))
    assert "SEXO" in importar(**{"SEXO": "X"})[0]["erros"][0]["erro"]
    assert "VERIFICAR" in importar(**{"TIPO_FUNÇÃO": "VERIFICAR"})[0]["erros"][0]["erro"]


def test_modelo_de_cadastro_tem_procx_e_tipo_por_ultimo(Sessao):
    r = cliente(1).get("/api/colaboradores/planilha/modelo")
    livro = load_workbook(io.BytesIO(r.data))
    aba = livro["Colaboradores"]
    cabecalho = [c.value for c in aba[1]]
    assert cabecalho[-3:] == ["SEXO", "DATA LIMITE FÉRIAS", "TIPO_FUNÇÃO"]
    assert [c.value for c in livro["Consulta Colaboradores"][1]] == cabecalho
    formula = aba.cell(3, len(cabecalho)).value
    assert "XLOOKUP" in formula and "VERIFICAR" in formula


def test_cadastro_um_a_um_mostra_e_grava_a_data_limite_de_ferias(Sessao):
    import app as modulo
    campos = {"chapa": "10", "nome": "ANA", "tipo_funcao": "DIRETO", "rateios": [{"rateio": "1.000.01"}]}
    gravados, _, erro = modulo.validar_cadastro_colaborador({**campos, "data_limite_ferias": "2027-03-31"})
    assert erro is None and gravados["DATA_LIMITE_FERIAS"] == date(2027, 3, 31)
    # sem o campo, o que está gravado fica
    assert "DATA_LIMITE_FERIAS" not in modulo.validar_cadastro_colaborador(campos)[0]
    lista = cliente(1).get("/api/colaboradores/cadastro").get_json()
    assert "data_limite_ferias" in lista[0]


# ------------------------------------------------------------
# Planilha de alocações: equipe inativa, a mesma regra da tela
# ------------------------------------------------------------

def _planilha_alocacoes(linhas):
    import io
    import pandas as pd
    from rotas.planilha_alocacoes import COLUNA_ALOC_CHAPA, COLUNA_ALOC_COMPOSICAO_ID
    buffer = io.BytesIO()
    pd.DataFrame({
        COLUNA_ALOC_COMPOSICAO_ID: [v for v, _ in linhas],
        COLUNA_ALOC_CHAPA: [c for _, c in linhas],
    }).to_excel(buffer, index=False)
    return {"arquivo": (io.BytesIO(buffer.getvalue()), "alocacoes.xlsx")}


def _inativar_equipe(Sessao, base):
    s = Sessao()
    s.query(Equipe).filter_by(BASE=base).one().ATIVA = False
    s.commit()
    s.close()


def test_planilha_nao_aloca_em_equipe_inativa(Sessao):
    _inativar_equipe(Sessao, "BACABAL")
    r = cliente(1).post(
        "/api/alocacoes/planilha/aplicar",
        data=_planilha_alocacoes([(2, "40")]),
        content_type="multipart/form-data",
    )
    assert r.status_code == 400
    assert "inativa" in r.get_json()["plano"]["erros"][0]["erro"].lower()
    assert ocupante(Sessao, 2) is None


def test_planilha_ainda_remove_de_equipe_inativa(Sessao):
    _inativar_equipe(Sessao, "BACABAL")
    r = cliente(1).post(
        "/api/alocacoes/planilha/aplicar",
        data=_planilha_alocacoes([(1, "")]),
        content_type="multipart/form-data",
    )
    assert r.status_code == 200, r.get_json()
    assert ocupante(Sessao, 1) is None
