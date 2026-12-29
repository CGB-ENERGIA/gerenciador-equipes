"""Porteiro da API, login, cadastro, sessão e troca da própria senha."""

import os
from datetime import datetime, timedelta, timezone

from flask import jsonify, request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

import auth
from database.database import SessionLocal
from database.models import TentativaLogin, Usuario
from rotas.indiretos import setores_de_indiretos
from nucleo.comum import corpo_json
from nucleo.equipes import SETORES_NEGOCIO
from web import app


# ============================================================
# PORTEIRO DA API
# ============================================================

# Rotas de API que funcionam sem login. Todo o resto de /api exige sessao.
# O SPA em si e servido sempre: e ele que mostra a tela de login.
ROTAS_LIVRES = {
    "entrar",
    "sair",
    "obter_sessao",
    "status",
    "solicitar_cadastro",
    # se autentica sozinha, pela chave da integracao (ver integracoes/integracao.py)
    "integracao.base_resumo",
    # idem, pela chave propria do Pegasus (ver integracoes/integracao_ponto.py)
    "integracao_ponto.ponto_equipe",
    "integracao_ponto.ponto_pessoas",
    "integracao_ponto.equipe_dias",
}


# rotas em POST que só leem (e a troca da própria senha): o Visualizador usa
CONSULTAS_POR_POST = {
    "exportar_pessoas_resumo",
    "trocar_propria_senha",
    "horas_extras.analise",
    "folgas.excel",
    "mudancas_escala.excel",
}


@app.before_request
def exigir_sessao():
    if not request.path.startswith("/api/"):
        return None

    if request.endpoint in ROTAS_LIVRES:
        return None

    usuario = auth.usuario_logado()
    if not usuario:
        return jsonify({"erro": "Faça login para continuar."}), 401

    # com a senha temporária do reset, só dá para cadastrar a nova (ou sair)
    if usuario.get("trocar_senha") and request.endpoint != "trocar_propria_senha":
        return jsonify({"erro": "Cadastre a sua nova senha para continuar.", "trocar_senha": True}), 403

    # Visualizador não altera nada. A regra fica aqui, num lugar só, porque
    # várias gravações pedem apenas permissão de ver as equipes
    if (
        usuario.get("somente_leitura")
        and request.method not in ("GET", "HEAD", "OPTIONS")
        and request.endpoint not in CONSULTAS_POR_POST
    ):
        return jsonify({"erro": "Seu acesso é só de consulta: nada pode ser alterado."}), 403

    return None


# Limite contra forca bruta no login. As falhas ficam no banco (tabela
# tentativas_login, migration 013) e nao em memoria: na Vercel cada requisicao
# pode cair numa instancia diferente, e um contador local nao limitaria nada.
# Dois limites: por login digitado (quem insiste numa conta) e por IP (quem
# testa muitas contas, uma senha de cada vez). O limite por IP barra até quem
# acerta a senha e o escritório sai para a internet com um IP só, então ele
# precisa folga para os erros de todos somados.
JANELA_TENTATIVAS_LOGIN = timedelta(minutes=15)


MAX_FALHAS_POR_USUARIO = 5


MAX_FALHAS_POR_IP = 100


MENSAGEM_MUITAS_TENTATIVAS = (
    "Acesso bloqueado por muitas tentativas com a senha errada. Fale com o "
    "Administrador do sistema para liberar, ou aguarde 15 minutos."
)


def ip_da_requisicao():
    # Na Vercel o IP real chega em X-Real-IP (preenchido pela propria
    # plataforma, nao pelo navegador). Fora dela, vale o endereco da conexao.
    if os.getenv("VERCEL"):
        return request.headers.get("X-Real-IP") or request.remote_addr
    return request.remote_addr


def limite_de_tentativas_atingido(chave_usuario, ip):
    """True se o login ou o IP ja passou do limite de falhas na janela.

    Se a tabela nao existir (migration 013 ainda nao rodada) ou o banco
    falhar aqui, deixa passar: o limite e uma protecao extra, e trava-lo
    impediria todo mundo de entrar.
    """
    session = SessionLocal()
    try:
        desde = datetime.now(timezone.utc) - JANELA_TENTATIVAS_LOGIN
        falhas_usuario = (
            session.query(func.count(TentativaLogin.id))
            .filter(
                TentativaLogin.USUARIO == chave_usuario,
                TentativaLogin.CRIADO_EM >= desde,
            )
            .scalar()
        )
        if falhas_usuario >= MAX_FALHAS_POR_USUARIO:
            return True

        if ip:
            falhas_ip = (
                session.query(func.count(TentativaLogin.id))
                .filter(
                    TentativaLogin.IP == ip,
                    TentativaLogin.CRIADO_EM >= desde,
                )
                .scalar()
            )
            if falhas_ip >= MAX_FALHAS_POR_IP:
                return True

        return False
    except Exception as erro:
        print(f"[AVISO] limite_de_tentativas_atingido: {erro}")
        return False
    finally:
        session.close()


def registrar_falha_login(chave_usuario, ip):
    session = SessionLocal()
    try:
        session.add(TentativaLogin(USUARIO=chave_usuario, IP=ip))
        # faxina: o que passou de 1 dia nao conta para limite nenhum
        limite_faxina = datetime.now(timezone.utc) - timedelta(days=1)
        session.query(TentativaLogin).filter(
            TentativaLogin.CRIADO_EM < limite_faxina
        ).delete(synchronize_session=False)
        session.commit()
    except Exception as erro:
        session.rollback()
        print(f"[AVISO] registrar_falha_login: {erro}")
    finally:
        session.close()


def chave_troca_senha(usuario_id):
    # falhas da senha atual em /api/minha-senha: contadas a parte das de
    # entrar, para uma nao somar na outra
    return f"#TROCA_SENHA:{usuario_id}"


def chaves_bloqueadas(session):
    """Chaves (login digitado ou troca de senha) que estao travadas agora,
    para a tela de Usuarios mostrar quem esta bloqueado. Sem a tabela
    (migration 013 nao rodada), ninguem aparece bloqueado."""
    try:
        desde = datetime.now(timezone.utc) - JANELA_TENTATIVAS_LOGIN
        linhas = (
            session.query(TentativaLogin.USUARIO)
            .filter(TentativaLogin.CRIADO_EM >= desde)
            .group_by(TentativaLogin.USUARIO)
            .having(func.count(TentativaLogin.id) >= MAX_FALHAS_POR_USUARIO)
            .all()
        )
        return {linha[0] for linha in linhas}
    except Exception as erro:
        session.rollback()
        print(f"[AVISO] chaves_bloqueadas: {erro}")
        return set()


def limpar_falhas_login(chave_usuario):
    session = SessionLocal()
    try:
        session.query(TentativaLogin).filter(
            TentativaLogin.USUARIO == chave_usuario
        ).delete(synchronize_session=False)
        session.commit()
    except Exception as erro:
        session.rollback()
        print(f"[AVISO] limpar_falhas_login: {erro}")
    finally:
        session.close()


@app.route("/api/login", methods=["POST"])
def entrar():
    dados = corpo_json() or {}
    nome_usuario = str(dados.get("usuario", "")).strip()
    senha = str(dados.get("senha", ""))

    if not nome_usuario or not senha:
        return jsonify({"erro": "Informe usuário e senha."}), 400

    chave_usuario = nome_usuario.upper()
    ip = ip_da_requisicao()

    # checa antes de conferir a senha: travado, nem a senha certa entra,
    # senao o limite nao impediria de continuar testando
    if limite_de_tentativas_atingido(chave_usuario, ip):
        return jsonify({"erro": MENSAGEM_MUITAS_TENTATIVAS}), 429

    session = SessionLocal()
    try:
        usuario = (
            session.query(Usuario)
            .filter(func.upper(Usuario.USUARIO) == chave_usuario)
            .first()
        )

        # mesma mensagem para usuario inexistente e senha errada, para nao
        # entregar quais usuarios existem
        if not usuario or not auth.senha_confere(usuario, senha):
            registrar_falha_login(chave_usuario, ip)
            return jsonify({"erro": "Usuário ou senha inválidos."}), 401

        # so chega aqui quem acertou a senha: a mensagem nao entrega a
        # existencia de contas para quem so esta testando logins
        if usuario.PENDENTE:
            return jsonify({
                "erro": "Seu cadastro ainda aguarda a aprovação de um Administrador.",
                "pendente": True,
            }), 403

        if not usuario.ATIVO:
            return jsonify({"erro": "Este usuário está desativado."}), 403

        usuario.ULTIMO_ACESSO = datetime.now(timezone.utc)
        dados_usuario = auth.descrever_sessao(usuario, session)
        session.commit()

        auth.registrar_login(usuario)
        limpar_falhas_login(chave_usuario)

        return jsonify({"sucesso": True, "usuario": dados_usuario})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] entrar: {erro}")
        return jsonify({"erro": "Não foi possível entrar."}), 500
    finally:
        session.close()


# Autocadastro: a pessoa pede a propria conta na tela de login e um
# administrador aprova na tela de Usuarios. A conta nasce desativada, com o
# nivel mais baixo e sem nenhum vinculo — nao entra e, mesmo depois de
# aprovada, nao ve dado de equipe ate o administrador definir nivel e vinculos.
# A rota e publica, entao tem limite por IP (mesma tabela das falhas de login)
# para ninguem encher a fila de pendencias.
MAX_CADASTROS_POR_IP = 5


NIVEL_PADRAO_CADASTRO = auth.NIVEL_SUPERVISOR


def chave_cadastro(ip):
    return f"#CADASTRO:{ip or '?'}"


@app.route("/api/cadastro", methods=["POST"])
def solicitar_cadastro():
    dados = corpo_json() or {}
    nome_usuario = str(dados.get("usuario", "")).strip()
    nome = str(dados.get("nome", "")).strip()
    senha = str(dados.get("senha", ""))
    chapa = str(dados.get("chapa") or "").strip()
    if chapa.endswith(".0"):
        chapa = chapa[:-2]

    if not nome_usuario:
        return jsonify({"erro": "Informe o usuário."}), 400
    if not chapa:
        return jsonify({"erro": "Informe a matrícula."}), 400
    if len(nome_usuario) > 60 or len(nome) > 120 or len(chapa) > 20:
        return jsonify({"erro": "Usuário ou nome grande demais."}), 400
    if not nome:
        return jsonify({"erro": "Informe o nome completo."}), 400

    problema_senha = auth.validar_senha(senha)
    if problema_senha:
        return jsonify({"erro": problema_senha}), 400

    ip = ip_da_requisicao()
    chave = chave_cadastro(ip)

    session = SessionLocal()
    try:
        desde = datetime.now(timezone.utc) - JANELA_TENTATIVAS_LOGIN
        recentes = (
            session.query(func.count(TentativaLogin.id))
            .filter(
                TentativaLogin.USUARIO == chave,
                TentativaLogin.CRIADO_EM >= desde,
            )
            .scalar()
        )
        if recentes >= MAX_CADASTROS_POR_IP:
            return jsonify({
                "erro": "Muitas solicitações de cadastro. Aguarde alguns minutos e tente de novo."
            }), 429

        existente = (
            session.query(Usuario)
            .filter(func.upper(Usuario.USUARIO) == nome_usuario.upper())
            .first()
        )
        if existente:
            return jsonify({"erro": "Já existe um usuário com esse login."}), 400

        # a matrícula liga a conta ao cadastro de colaboradores e aos vínculos dela
        from rotas.usuarios import validar_chapa_usuario  # tardio: usuarios importa este módulo

        problema_chapa = validar_chapa_usuario(session, chapa)
        if problema_chapa:
            return jsonify({"erro": problema_chapa}), 400

        session.add(Usuario(
            USUARIO=nome_usuario,
            NOME=nome,
            CHAPA=chapa,
            NIVEL=NIVEL_PADRAO_CADASTRO,
            ATIVO=False,
            PENDENTE=True,
            SENHA_HASH=auth.gerar_hash_senha(senha),
        ))
        session.add(TentativaLogin(USUARIO=chave, IP=ip))
        session.commit()

        return jsonify({
            "sucesso": True,
            "mensagem": "Cadastro enviado. Você poderá entrar assim que um Administrador aprovar.",
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe um usuário com esse login."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] solicitar_cadastro: {erro}")
        return jsonify({"erro": "Não foi possível enviar o cadastro."}), 500
    finally:
        session.close()


@app.route("/api/logout", methods=["POST"])
def sair():
    auth.encerrar_sessao()
    return jsonify({"sucesso": True})


@app.route("/api/sessao", methods=["GET"])
def obter_sessao():
    """Quem está logado. Responde 200 com autenticado=false quando ninguém
    está, para a tela decidir se mostra o login sem tratar isso como erro."""
    usuario = auth.usuario_logado()

    session = SessionLocal()
    try:
        niveis = niveis_para_tela(session)
        setores_indiretos = setores_de_indiretos(session) if usuario else []
    finally:
        session.close()

    return jsonify({
        "autenticado": bool(usuario),
        "usuario": usuario,
        "niveis": niveis,
        "tipos_vinculo": auth.TIPOS_VINCULO,
        "setores_negocio": list(SETORES_NEGOCIO),
        "setores_indiretos": setores_indiretos,
    })


def niveis_para_tela(session=None):
    permissoes = auth.permissoes_de_todos_os_niveis(session)
    return [
        {
            "valor": nome,
            "rotulo": dados["rotulo"],
            "descricao": dados["descricao"],
            "permissoes": sorted(permissoes[nome]),
            "ignora_vinculos": bool(dados.get("ignora_vinculos", False)),
            "personalizavel": nome not in auth.NIVEIS_PERMISSOES_FIXAS,
            "niveis_do_responsavel": list(auth.NIVEIS_DO_RESPONSAVEL.get(nome, ())),
            # Gerente/Coordenador: o alcance soma o vinculo da propria conta
            # com o de todo Supervisor (ou Coordenador) que responde a ela —
            # ver auth.escopo_efetivo. A tela usa isto pra avisar sobre essa
            # soma em vez de deixar parecer que so o vinculo proprio conta.
            "soma_vinculo_de_subordinados": nome in auth.NIVEIS_HIERARQUICOS,
        }
        for nome, dados in auth.NIVEIS.items()
    ]


@app.route("/api/niveis/<nivel>/permissoes", methods=["PUT"])
@auth.exige_administrador
def atualizar_permissoes_nivel(nivel):
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    permissoes = dados.get("permissoes")
    if not isinstance(permissoes, list):
        return jsonify({"erro": "Lista de permissões inválida."}), 400

    session = SessionLocal()
    try:
        auth.substituir_permissoes_nivel(session, nivel.upper(), permissoes)
        session.commit()

        return jsonify({"sucesso": True, "niveis": niveis_para_tela(session)})
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] atualizar_permissoes_nivel: {erro}")
        return jsonify({"erro": "Não foi possível atualizar as permissões."}), 500
    finally:
        session.close()


@app.route("/api/minha-senha", methods=["PUT"])
@auth.exige_login
def trocar_propria_senha():
    """Qualquer pessoa logada pode trocar a propria senha, informando a atual
    (dispensada quando a senha é a temporária do reset).

    Usa exige_login, e nao exige_permissao, porque nao depende de nivel:
    todo usuario logado pode trocar a propria senha.
    """
    dados = corpo_json() or {}
    senha_atual = str(dados.get("senha_atual", ""))
    senha_nova = str(dados.get("senha_nova", ""))

    problema = auth.validar_senha(senha_nova)
    if problema:
        return jsonify({"erro": problema}), 400

    id_usuario = auth.usuario_logado()["id"]

    # a senha atual tambem e alvo de forca bruta (sessao esquecida aberta num
    # computador compartilhado): mesmo limite do login, com chave propria
    # para nao misturar com as falhas de entrar
    chave_senha = chave_troca_senha(id_usuario)
    if limite_de_tentativas_atingido(chave_senha, None):
        return jsonify({"erro": MENSAGEM_MUITAS_TENTATIVAS}), 429

    session = SessionLocal()
    try:
        usuario = (
            session.query(Usuario)
            .filter(Usuario.id == id_usuario)
            .first()
        )

        # com senha temporária a pessoa acabou de entrar com ela: não pede de novo,
        # mas a nova precisa ser diferente
        temporaria = bool(usuario) and auth.senha_e_temporaria(usuario)
        if temporaria and auth.senha_confere(usuario, senha_nova):
            return jsonify({"erro": "A nova senha precisa ser diferente da temporária."}), 400

        if not usuario or not (temporaria or auth.senha_confere(usuario, senha_atual)):
            registrar_falha_login(chave_senha, None)
            return jsonify({"erro": "Senha atual incorreta."}), 400

        usuario.SENHA_HASH = auth.gerar_hash_senha(senha_nova)
        session.commit()
        limpar_falhas_login(chave_senha)

        # as outras sessões desta conta caem; esta continua aberta
        auth.registrar_login(usuario)

        return jsonify({"sucesso": True, "mensagem": "Senha alterada."})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] trocar_propria_senha: {erro}")
        return jsonify({"erro": "Não foi possível alterar a senha."}), 500
    finally:
        session.close()
