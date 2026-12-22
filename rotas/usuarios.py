"""Contas de acesso, aprovação e desbloqueio."""

from flask import jsonify
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

import auth
from auth import exige_permissao
from database.database import SessionLocal
from database.models import Colaborador, TentativaLogin, Usuario
from nucleo.comum import corpo_json
from rotas.acesso import chave_troca_senha, chaves_bloqueadas
from web import app


# ============================================================
# API - USUÁRIOS
# ============================================================

def carregar_usuario(session, usuario_id):
    return (
        session.query(Usuario)
        .options(joinedload(Usuario.vinculos))
        .filter(Usuario.id == usuario_id)
        .first()
    )


def dados_do_formulario_usuario(dados):
    """Le e valida os campos comuns a criar e editar."""
    nome_usuario = str(dados.get("usuario", "")).strip()
    nome = str(dados.get("nome", "")).strip()
    nivel = str(dados.get("nivel", "")).strip().upper()

    if not nome_usuario:
        return None, "Informe o usuário."
    if not nome:
        return None, "Informe o nome."
    if nivel not in auth.NIVEIS:
        return None, "Nível de acesso inválido."

    responsavel_bruto = dados.get("responsavel_id")
    try:
        responsavel_id = (
            int(responsavel_bruto) if responsavel_bruto not in (None, "") else None
        )
    except (TypeError, ValueError):
        return None, "Responsável inválido."

    chapa = str(dados.get("chapa") or "").strip()
    if chapa.endswith(".0"):
        chapa = chapa[:-2]

    return {
        "usuario": nome_usuario,
        "nome": nome,
        "nivel": nivel,
        "ativo": bool(dados.get("ativo", True)),
        "vinculos": dados.get("vinculos") or {},
        "responsavel_id": responsavel_id,
        "chapa": chapa or None,
    }, None


def validar_chapa_usuario(session, chapa, usuario_id=None):
    """A chapa da conta (opcional) precisa existir no cadastro e não estar em
    outra conta. Devolve a mensagem de erro, ou None."""
    if not chapa:
        return None
    if not session.query(Colaborador.id).filter(Colaborador.CHAPA == chapa).first():
        return f"A chapa {chapa} não está no cadastro de colaboradores."
    outra = (
        session.query(Usuario)
        .filter(Usuario.CHAPA == chapa, Usuario.id != usuario_id)
        .first()
    )
    if outra:
        return f"A chapa {chapa} já está na conta {outra.USUARIO}."
    return None


def validar_responsavel(session, nivel, responsavel_id, usuario_id=None):
    """Confere o responsavel (superior direto) informado no formulario de
    usuario: Coordenador precisa de um Gerente, Supervisor de um Coordenador
    ou Gerente. Devolve a mensagem de erro, ou None se estiver tudo certo.
    """
    niveis_aceitos = auth.NIVEIS_DO_RESPONSAVEL.get(nivel)

    if not niveis_aceitos:
        if responsavel_id:
            return "Este nível não tem responsável (Administrador e Gerente ficam no topo da hierarquia)."
        return None

    if not responsavel_id:
        return None

    if responsavel_id == usuario_id:
        return "Um usuário não pode ser responsável por si mesmo."

    responsavel = session.query(Usuario).filter(Usuario.id == responsavel_id).first()
    if not responsavel:
        return "Responsável não encontrado."
    if responsavel.NIVEL not in niveis_aceitos:
        rotulo_nivel = auth.NIVEIS[nivel]["rotulo"]
        return (
            f"O responsável de um {rotulo_nivel} precisa ser do nível "
            f"{auth.rotulos_dos_niveis(niveis_aceitos)}."
        )

    return None


@app.route("/api/usuarios", methods=["GET"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def listar_usuarios():
    session = SessionLocal()
    try:
        usuarios = (
            session.query(Usuario)
            .options(joinedload(Usuario.vinculos))
            .order_by(Usuario.NOME)
            .all()
        )

        bloqueadas = chaves_bloqueadas(session)

        # todos de uma vez: conta por conta eram mais de 80 consultas ao banco
        resposta = auth.descrever_usuarios(session, usuarios)
        for u, dados_usuario in zip(usuarios, resposta):
            dados_usuario["bloqueado"] = (
                u.USUARIO.upper() in bloqueadas
                or chave_troca_senha(u.id) in bloqueadas
            )

        return jsonify(resposta)
    except Exception as erro:
        print(f"[ERRO] listar_usuarios: {erro}")
        return jsonify({"erro": "Não foi possível carregar os usuários."}), 500
    finally:
        session.close()


@app.route("/api/usuarios", methods=["POST"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def criar_usuario():
    dados = corpo_json() or {}
    campos, problema = dados_do_formulario_usuario(dados)

    if problema:
        return jsonify({"erro": problema}), 400

    # so quem ja ignora vinculos (Administrador) pode criar outro
    # Administrador. Sem isso, GERENCIAR_USUARIOS por si so bastaria para
    # um nivel promover alguem (ou a si mesmo, via edicao) ao nivel mais
    # alto do sistema, caso esse nivel um dia ganhe essa permissao pela
    # tela de Niveis de acesso.
    if campos["nivel"] == auth.NIVEL_ADMINISTRADOR:
        eu = auth.usuario_logado()
        if not (eu or {}).get("ignora_vinculos"):
            return jsonify({
                "erro": "Só um Administrador pode criar outro Administrador."
            }), 403

    senha = str(dados.get("senha", ""))
    problema_senha = auth.validar_senha(senha)

    if problema_senha:
        return jsonify({"erro": problema_senha}), 400

    session = SessionLocal()
    try:
        existente = (
            session.query(Usuario)
            .filter(func.upper(Usuario.USUARIO) == campos["usuario"].upper())
            .first()
        )
        if existente:
            return jsonify({"erro": "Já existe um usuário com esse login."}), 400

        problema_responsavel = validar_responsavel(
            session, campos["nivel"], campos["responsavel_id"]
        ) or validar_chapa_usuario(session, campos["chapa"])
        if problema_responsavel:
            return jsonify({"erro": problema_responsavel}), 400

        usuario = Usuario(
            USUARIO=campos["usuario"],
            NOME=campos["nome"],
            NIVEL=campos["nivel"],
            ATIVO=campos["ativo"],
            SENHA_HASH=auth.gerar_hash_senha(senha),
            RESPONSAVEL_ID=campos["responsavel_id"],
            CHAPA=campos["chapa"],
        )
        session.add(usuario)
        session.flush()

        auth.substituir_vinculos(session, usuario, campos["vinculos"])
        session.commit()

        return jsonify({
            "sucesso": True,
            "usuario": auth.descrever_usuario(carregar_usuario(session, usuario.id), session=session),
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe um usuário com esse login."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] criar_usuario: {erro}")
        return jsonify({"erro": "Não foi possível criar o usuário."}), 500
    finally:
        session.close()


@app.route("/api/usuarios/<int:usuario_id>", methods=["PUT"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def atualizar_usuario(usuario_id):
    dados = corpo_json() or {}
    campos, problema = dados_do_formulario_usuario(dados)

    if problema:
        return jsonify({"erro": problema}), 400

    # senha em branco significa "manter a atual"
    senha = str(dados.get("senha", ""))
    if senha:
        problema_senha = auth.validar_senha(senha)
        if problema_senha:
            return jsonify({"erro": problema_senha}), 400

    session = SessionLocal()
    try:
        usuario = carregar_usuario(session, usuario_id)
        if not usuario:
            return jsonify({"erro": "Usuário não encontrado."}), 404

        duplicado = (
            session.query(Usuario)
            .filter(
                func.upper(Usuario.USUARIO) == campos["usuario"].upper(),
                Usuario.id != usuario_id,
            )
            .first()
        )
        if duplicado:
            return jsonify({"erro": "Já existe um usuário com esse login."}), 400

        eu = auth.usuario_logado()

        # conta de Administrador (senha inclusive) só outro Administrador
        # altera: GERENCIAR_USUARIOS sozinho permitiria tomar a conta dele
        if usuario.NIVEL == auth.NIVEL_ADMINISTRADOR and not (eu or {}).get("ignora_vinculos"):
            return jsonify({
                "erro": "Só um Administrador pode alterar outro Administrador."
            }), 403

        # mesma trava de criar_usuario: promover alguem a Administrador so
        # pode quem ja ignora vinculos
        if (
            campos["nivel"] == auth.NIVEL_ADMINISTRADOR
            and usuario.NIVEL != auth.NIVEL_ADMINISTRADOR
            and not (eu or {}).get("ignora_vinculos")
        ):
            return jsonify({
                "erro": "Só um Administrador pode promover alguém a Administrador."
            }), 403

        virando_comum = campos["nivel"] != auth.NIVEL_ADMINISTRADOR or not campos["ativo"]

        # travas para nao sobrar zero administrador ativo — e para ninguem
        # tirar o proprio acesso sem querer
        if usuario.NIVEL == auth.NIVEL_ADMINISTRADOR and virando_comum:
            if usuario.id == eu["id"]:
                return jsonify({
                    "erro": "Você não pode remover o seu próprio acesso de Administrador."
                }), 400

            if contar_administradores_ativos(session, ignorando=usuario_id) == 0:
                return jsonify({
                    "erro": "É preciso manter ao menos um Administrador ativo."
                }), 400

        problema_responsavel = validar_responsavel(
            session, campos["nivel"], campos["responsavel_id"], usuario_id=usuario_id
        ) or validar_chapa_usuario(session, campos["chapa"], usuario_id)
        if problema_responsavel:
            return jsonify({"erro": problema_responsavel}), 400

        usuario.USUARIO = campos["usuario"]
        usuario.NOME = campos["nome"]
        usuario.NIVEL = campos["nivel"]
        usuario.ATIVO = campos["ativo"]
        # ativar uma conta pendente pelo formulario tambem a aprova
        if campos["ativo"]:
            usuario.PENDENTE = False
        usuario.RESPONSAVEL_ID = campos["responsavel_id"]
        usuario.CHAPA = campos["chapa"]

        if senha:
            usuario.SENHA_HASH = auth.gerar_hash_senha(senha)

        auth.substituir_vinculos(session, usuario, campos["vinculos"])
        session.commit()

        # trocar a senha derruba as sessões abertas, menos a de quem trocou a própria
        if senha and usuario.id == eu["id"]:
            auth.registrar_login(usuario)

        return jsonify({
            "sucesso": True,
            "usuario": auth.descrever_usuario(carregar_usuario(session, usuario_id), session=session),
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe um usuário com esse login."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] atualizar_usuario: {erro}")
        return jsonify({"erro": "Não foi possível atualizar o usuário."}), 500
    finally:
        session.close()


def contar_administradores_ativos(session, ignorando=None):
    consulta = session.query(Usuario).filter(
        Usuario.NIVEL == auth.NIVEL_ADMINISTRADOR,
        Usuario.ATIVO.is_(True),
    )

    if ignorando is not None:
        consulta = consulta.filter(Usuario.id != ignorando)

    return consulta.count()


@app.route("/api/usuarios/<int:usuario_id>/aprovar", methods=["POST"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def aprovar_usuario(usuario_id):
    """Aprova um cadastro pendente: a conta passa a poder entrar, com o nivel
    que ela ja tem (o padrao do autocadastro). Vinculos e responsavel o
    administrador ajusta depois em Editar — sem vinculo a conta nao ve dados.
    Aceita um 'nivel' opcional no corpo, para aprovar ja no nivel certo."""
    dados = corpo_json() or {}
    session = SessionLocal()
    try:
        usuario = session.query(Usuario).filter(Usuario.id == usuario_id).first()
        if not usuario:
            return jsonify({"erro": "Usuário não encontrado."}), 404
        if not usuario.PENDENTE:
            return jsonify({"erro": "Este cadastro não está pendente."}), 400

        nivel = str(dados.get("nivel") or usuario.NIVEL).strip().upper()
        if nivel not in auth.NIVEIS:
            return jsonify({"erro": "Nível de acesso inválido."}), 400
        if nivel == auth.NIVEL_ADMINISTRADOR and not auth.usuario_logado().get("ignora_vinculos"):
            return jsonify({
                "erro": "Só um Administrador pode aprovar alguém como Administrador."
            }), 403

        usuario.NIVEL = nivel
        usuario.PENDENTE = False
        usuario.ATIVO = True
        session.commit()

        return jsonify({"sucesso": True, "mensagem": f"Cadastro de {usuario.NOME} aprovado."})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] aprovar_usuario: {erro}")
        return jsonify({"erro": "Não foi possível aprovar o cadastro."}), 500
    finally:
        session.close()


@app.route("/api/usuarios/<int:usuario_id>/desbloquear", methods=["POST"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def desbloquear_usuario(usuario_id):
    """Libera o login travado por excesso de senhas erradas (ver
    limite_de_tentativas_atingido) sem esperar os 15 minutos. Apaga as falhas
    do login e as da troca de senha dessa conta.

    O limite por IP nao e mexido aqui: ele nao pertence a uma conta so, e
    cai sozinho quando a janela passa.
    """
    session = SessionLocal()
    try:
        usuario = session.query(Usuario).filter(Usuario.id == usuario_id).first()
        if not usuario:
            return jsonify({"erro": "Usuário não encontrado."}), 404

        if usuario.NIVEL == auth.NIVEL_ADMINISTRADOR and not auth.usuario_logado().get("ignora_vinculos"):
            return jsonify({
                "erro": "Só um Administrador pode liberar outro Administrador."
            }), 403

        session.query(TentativaLogin).filter(
            TentativaLogin.USUARIO.in_(
                [usuario.USUARIO.upper(), chave_troca_senha(usuario.id)]
            )
        ).delete(synchronize_session=False)
        session.commit()

        return jsonify({"sucesso": True, "mensagem": "Acesso liberado."})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] desbloquear_usuario: {erro}")
        return jsonify({"erro": "Não foi possível liberar o acesso."}), 500
    finally:
        session.close()


@app.route("/api/usuarios/<int:usuario_id>/resetar-senha", methods=["POST"])
@auth.exige_administrador
def resetar_senha(usuario_id):
    """Troca a senha da conta por uma temporária, devolvida uma única vez para o
    Administrador entregar à pessoa. As sessões abertas dela caem, o bloqueio
    por senha errada é liberado e, ao entrar, ela precisa cadastrar uma nova."""
    session = SessionLocal()
    try:
        usuario = session.query(Usuario).filter(Usuario.id == usuario_id).first()
        if not usuario:
            return jsonify({"erro": "Usuário não encontrado."}), 404
        if usuario.id == auth.usuario_logado()["id"]:
            return jsonify({"erro": "Para a sua própria senha, use Alterar senha."}), 400

        senha = auth.gerar_senha_temporaria()
        usuario.SENHA_HASH = auth.PREFIXO_TEMPORARIA + auth.gerar_hash_senha(senha)
        session.query(TentativaLogin).filter(
            TentativaLogin.USUARIO.in_([usuario.USUARIO.upper(), chave_troca_senha(usuario.id)])
        ).delete(synchronize_session=False)
        session.commit()

        resposta = jsonify({"sucesso": True, "usuario": usuario.USUARIO, "senha_temporaria": senha})
        resposta.headers["Cache-Control"] = "no-store"
        return resposta
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] resetar_senha: {erro}")
        return jsonify({"erro": "Não foi possível resetar a senha."}), 500
    finally:
        session.close()


@app.route("/api/usuarios/<int:usuario_id>", methods=["DELETE"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def remover_usuario(usuario_id):
    session = SessionLocal()
    try:
        usuario = carregar_usuario(session, usuario_id)
        if not usuario:
            return jsonify({"erro": "Usuário não encontrado."}), 404

        if usuario.id == auth.usuario_logado()["id"]:
            return jsonify({"erro": "Você não pode excluir o seu próprio usuário."}), 400

        if usuario.NIVEL == auth.NIVEL_ADMINISTRADOR and not auth.usuario_logado().get("ignora_vinculos"):
            return jsonify({
                "erro": "Só um Administrador pode excluir outro Administrador."
            }), 403

        if (
            usuario.NIVEL == auth.NIVEL_ADMINISTRADOR
            and contar_administradores_ativos(session, ignorando=usuario_id) == 0
        ):
            return jsonify({"erro": "É preciso manter ao menos um Administrador ativo."}), 400

        session.delete(usuario)
        session.commit()

        return jsonify({"sucesso": True, "mensagem": "Usuário removido."})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_usuario: {erro}")
        return jsonify({"erro": "Não foi possível remover o usuário."}), 500
    finally:
        session.close()
