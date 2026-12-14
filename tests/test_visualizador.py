"""Nível Visualizador: vê e exporta o que o vínculo cobre, não grava nada e não
recebe observações, justificativas nem desligamentos."""

import io
import re

import pytest
from openpyxl import load_workbook

import app as modulo_app
import auth
from database.models import Colaborador, NivelPermissao, Usuario, VinculoUsuario
from tests.test_regras_acesso import Sessao, cliente  # noqa: F401

VIS = 20


@pytest.fixture
def banco(Sessao):
    s = Sessao()
    s.add_all([
        Usuario(id=VIS, USUARIO="vis", NOME="VIS", SENHA_HASH="x", NIVEL="VISUALIZADOR", ATIVO=True),
        VinculoUsuario(usuario_id=VIS, TIPO="BASE", VALOR="TODOS"),
    ])
    for pessoa in s.query(Colaborador).all():
        pessoa.OBSERVACAO = "SEGREDO DA OBSERVACAO"
        pessoa.OBSERVACAO_POR = "alguem"
    s.commit()
    s.close()
    return Sessao


def gravacoes_do_sistema():
    for regra in modulo_app.app.url_map.iter_rules():
        if not regra.rule.startswith("/api/") or regra.endpoint in modulo_app.ROTAS_LIVRES:
            continue
        if regra.endpoint in modulo_app.CONSULTAS_POR_POST:
            continue
        for metodo in regra.methods - {"GET", "HEAD", "OPTIONS"}:
            yield metodo, re.sub(r"<[^>]+>", "1", regra.rule)


def test_visualizador_nao_grava_em_rota_nenhuma(banco):
    vis = cliente(VIS)
    rotas = list(gravacoes_do_sistema())
    assert len(rotas) > 30
    for metodo, rota in rotas:
        r = vis.open(rota, method=metodo, json={})
        assert r.status_code == 403, (metodo, rota, r.status_code)


def test_nivel_personalizado_nao_libera_gravacao(banco):
    s = banco()
    s.add_all(NivelPermissao(NIVEL="VISUALIZADOR", PERMISSAO=p) for p in auth.TODAS_PERMISSOES)
    s.commit()
    s.close()
    usuario = cliente(VIS).get("/api/sessao").get_json()["usuario"]
    assert usuario["somente_leitura"] is True
    assert set(usuario["permissoes"]) == set(auth.PERMISSOES_DE_CONSULTA)


def test_sem_observacao_justificativa_ou_desligamento(banco):
    vis = cliente(VIS)
    for rota in ("/api/colaboradores", "/api/pessoas-afastadas", "/api/equipes", "/api/resumo", "/api/indiretos"):
        r = vis.get(rota)
        assert r.status_code == 200, rota
        texto = r.get_data(as_text=True)
        assert "SEGREDO" not in texto and "LICEN" not in texto, rota


def test_exporta_sem_os_campos_ocultos(banco):
    r = cliente(VIS).post("/api/exportar-pessoas", json={"alocadas": ["10", "30"], "nao_alocadas": ["40", "50"]})
    assert r.status_code == 200
    livro = load_workbook(io.BytesIO(r.data))
    celulas = " ".join(str(c) for aba in livro for linha in aba.iter_rows(values_only=True) for c in linha if c)
    assert "ANA DA MINHA EQUIPE" in celulas
    assert "SEGREDO" not in celulas and "LICENÇA" not in celulas
    assert "JUSTIFICATIVA" not in [c.value for c in livro["Pessoas não alocadas"][1]]


def test_outros_niveis_continuam_vendo_a_observacao(banco):
    assert "SEGREDO" in cliente(1).get("/api/colaboradores").get_data(as_text=True)


def test_visualizador_sem_vinculo_segue_a_regra_geral(banco):
    s = banco()
    s.query(VinculoUsuario).filter_by(usuario_id=VIS).delete()
    s.commit()
    s.close()
    assert cliente(VIS).get("/api/equipes").status_code == 403
