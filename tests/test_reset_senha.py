"""Reset de senha pelo Administrador e troca obrigatória da senha temporária."""

from tests.test_regras_acesso import Sessao, cliente, conta, modulo_app  # noqa: F401


def resetar(quem=1, alvo=2):
    return cliente(quem).post(f"/api/usuarios/{alvo}/resetar-senha")


def entrar(senha, usuario="sup"):
    c = modulo_app.app.test_client()
    return c, c.post("/api/login", json={"usuario": usuario, "senha": senha})


def test_reset_gera_temporaria_e_obriga_a_trocar(Sessao):
    sessao_antiga = cliente(2)
    r = resetar()
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    temporaria = r.get_json()["senha_temporaria"]
    assert len(temporaria) == 10
    assert temporaria not in conta(Sessao, "sup").SENHA_HASH
    assert sessao_antiga.get("/api/usuarios").status_code == 401

    c, r = entrar(temporaria)
    assert r.status_code == 200 and r.get_json()["usuario"]["trocar_senha"] is True

    r = c.get("/api/resumo")
    assert r.status_code == 403 and r.get_json()["trocar_senha"] is True

    assert c.put("/api/minha-senha", json={"senha_nova": temporaria}).status_code == 400
    assert c.put("/api/minha-senha", json={"senha_nova": "123"}).status_code == 400
    assert c.put("/api/minha-senha", json={"senha_nova": "senha-nova-1"}).status_code == 200

    assert c.get("/api/sessao").get_json()["usuario"]["trocar_senha"] is False
    assert entrar(temporaria)[1].status_code == 401
    assert entrar("senha-nova-1")[1].get_json()["usuario"]["trocar_senha"] is False


def test_sem_senha_temporaria_a_atual_continua_obrigatoria(Sessao):
    temporaria = resetar().get_json()["senha_temporaria"]
    c, _ = entrar(temporaria)
    c.put("/api/minha-senha", json={"senha_nova": "senha-nova-1"})
    assert c.put("/api/minha-senha", json={"senha_nova": "outra-senha"}).status_code == 400


def test_so_administrador_reseta_e_nunca_a_propria(Sessao):
    assert resetar(quem=4).status_code == 403
    assert resetar(quem=2, alvo=3).status_code == 403
    assert modulo_app.app.test_client().post("/api/usuarios/2/resetar-senha").status_code == 401
    assert resetar(quem=1, alvo=1).status_code == 400
    assert resetar(alvo=999).status_code == 404
    assert conta(Sessao, "sup").SENHA_HASH == "x"
