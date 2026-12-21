import pytest

from scripts.ambiente_teste import BancoRecusado, url_de_teste


PRODUCAO = "postgresql+psycopg://postgres.producao:s@aws-0-us-east-1.pooler.supabase.com:6543/postgres"
TESTE = "postgresql://postgres.ensaio:s@aws-0-us-east-1.pooler.supabase.com:5432/postgres"


def test_projeto_de_teste_e_aceito_com_o_driver_certo():
    assert url_de_teste(PRODUCAO, TESTE).startswith("postgresql+psycopg://postgres.ensaio:s@")


@pytest.mark.parametrize(
    "teste",
    [
        PRODUCAO,
        PRODUCAO.replace(":6543", ":5432"),
        "postgresql://postgres:s@db.producao.supabase.co:5432/postgres",
        PRODUCAO.replace("postgres.producao", "postgres.PRODUCAO"),
        "postgresql://postgres:s@aws-0-us-east-1.pooler.supabase.com:5432/postgres",
        "",
        None,
        "nao e uma url",
    ],
)
def test_producao_ou_endereco_invalido_e_recusado(teste):
    with pytest.raises(BancoRecusado):
        url_de_teste(PRODUCAO, teste)


def test_sem_saber_qual_e_a_producao_nada_sobe():
    with pytest.raises(BancoRecusado):
        url_de_teste(None, TESTE)
