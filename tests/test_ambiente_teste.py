import pytest

from scripts.ambiente_teste import BancoRecusado, url_de_teste


PRODUCAO = "postgresql+psycopg://u:s@ep-producao-123-pooler.us-east-2.aws.neon.tech/banco"
TESTE = "postgresql://u:s@ep-ensaio-456.us-east-2.aws.neon.tech/banco"


def test_branch_de_teste_e_aceito_com_o_driver_certo():
    assert url_de_teste(PRODUCAO, TESTE).startswith("postgresql+psycopg://u:s@ep-ensaio-456")


@pytest.mark.parametrize(
    "teste",
    [
        PRODUCAO,
        PRODUCAO.replace("-pooler", ""),
        PRODUCAO.replace("ep-producao", "EP-PRODUCAO"),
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
