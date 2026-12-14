import io
import os
import re
import secrets
import unicodedata
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import pandas as pd
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from flask import (
    Flask,
    jsonify,
    request,
    send_file,
)
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

import auth
import planilhas_estilo
from auth import exige_permissao
from database.database import SessionLocal
from database.depara import DE_PARA_SECAO, secao_tratada, tipos_ccusto_dos_rateios
from database.importacao.importar_colaboradores import (
    COLUNAS_OBRIGATORIAS as COLUNAS_OBRIGATORIAS_COLABORADORES,
    TIPOS_FUNCAO_VALIDOS as TIPOS_FUNCAO_PLANILHA,
    codigo_grupo_ccusto,
    processar_planilha_colaboradores,
)
from database.models import (
    Colaborador,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
    AlocacaoIndireto,
    Rateio,
    SetorGerencia,
    TentativaLogin,
    Usuario,
)

app = Flask(__name__, static_folder=None, template_folder=None)

# liga supervisor/coordenador das vagas às contas a cada gravação
import database.responsaveis_vaga  # noqa: E402,F401

# rotas da página Indiretos (alocação nominal do pessoal indireto)
from indiretos import bp as bp_indiretos, setores_de_indiretos, subsetor_efetivo, topo_do_setor  # noqa: E402

app.register_blueprint(bp_indiretos)

# integração de leitura com outros sistemas (chave própria, sem login de usuário)
from integracao import bp as bp_integracao  # noqa: E402

app.register_blueprint(bp_integracao)

# Controle de Jornada (rotas que a tela jornada.html chama)
from jornada_he import bp as bp_jornada_he  # noqa: E402
from horas_extras import bp as bp_horas_extras  # noqa: E402
from folgas import bp as bp_folgas  # noqa: E402
from cadastros import bp as bp_cadastros  # noqa: E402

app.register_blueprint(bp_jornada_he)
app.register_blueprint(bp_horas_extras)
app.register_blueprint(bp_folgas)
app.register_blueprint(bp_cadastros)

# Assina o cookie de sessao. Sem um valor fixo no .env, todo reinicio do
# servidor derruba quem estava logado — por isso o aviso em vez do silencio.
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_hex(32)
    print(
        "[AVISO] SECRET_KEY não está no .env: as sessões vão cair a cada "
        "reinício do servidor."
    )

app.secret_key = SECRET_KEY
app.permanent_session_lifetime = timedelta(hours=12)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.getenv("VERCEL")),
    # Teto do corpo da requisicao (uploads de planilha). A maior planilha
    # real hoje (cadastro bruto, ~1.200 linhas) tem ~280 KB: 4 MB da folga de
    # sobra e fica abaixo do limite da propria Vercel (4,5 MB), para quem
    # passar dele receber a mensagem abaixo e nao o erro generico da Vercel.
    MAX_CONTENT_LENGTH=4 * 1024 * 1024,
)


@app.errorhandler(413)
def arquivo_grande_demais(_erro):
    # sem isto o Werkzeug responde uma pagina HTML, fora do formato
    # {"erro": ...} que as telas leem
    return jsonify({
        "erro": "Arquivo grande demais. O limite é 4 MB — confira se a "
        "planilha não tem abas ou linhas sobrando."
    }), 413

# O Flask NÃO serve os arquivos do frontend. Na Vercel, `frontend/dist/spa` é
# publicado como site estático pelo CDN deles (ver vercel.json na raiz) —
# este processo Python só responde `/api/*`. O redirecionamento de `/resumo`
# é uma regra de redirect no vercel.json.


# ============================================================
# DE/PARA DAS BASES E SEÇÕES
# ============================================================

DE_PARA_BASES = {
    "BACABAL": "BCB",
    "ITAPECURU": "ITM",
    "ITAPECURU MIRIM": "ITM",
    "SANTA INES": "STI",
    "SPOT STI": "SPOT STI",
    "PEDREIRAS": "PDS",
    "PRES DUTRA": "PDT",
    "PRESIDENTE DUTRA": "PDT",
    "BARRA DO CORDA": "BDC",
}

# DE_PARA_SECOES vinha hardcoded aqui; agora vem de database/depara.py, que
# le o de-para importado uma unica vez da planilha do Igor (ver o modulo
# pra origem e data). E a MESMA traducao usada tanto pra agrupar "nao
# alocados" por base (base_da_secao, logo abaixo) quanto pra coluna "Secao
# tratada" da tela de Colaboradores (ver ComposicaoEquipe... na verdade
# Colaborador.SEÇÃO_TRATADA, calculada em importar_colaboradores.py).
DE_PARA_SECOES = DE_PARA_SECAO

ORDEM_FUNCOES = {
    "ENCARREGADO": 1,
    "ELETRICISTA": 2,
    "MOTORISTA": 3,
    "AUXILIAR DE ELETRICISTA": 4,
    "PODADOR": 5,
}


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

@lru_cache(maxsize=4096)
def _normalizar_texto(texto):
    texto = texto.strip().upper()
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def normalizar(texto):
    """Caixa alta e sem acento, para comparar nomes vindos de fontes diferentes.

    O resultado so depende do texto, entao fica em cache: uma unica carga do
    resumo chama esta funcao alguns milhares de vezes sobre um punhado de
    valores repetidos (bases, prefixos, funcoes).
    """
    if texto is None:
        return ""
    return _normalizar_texto(str(texto))


def padronizar_funcao(funcao):
    """Reduz as variacoes de nome de funcao as categorias do sistema.

    O cadastro traz nomes detalhados ("MOTORISTA OP DE GUINCHO",
    "ENCARREGADO DE PODA", "ELETRICISTA MONTADOR"), entao a regra e por
    palavra contida, nao por nome exato.
    """
    funcao_norm = normalizar(funcao)
    if not funcao_norm:
        return ""

    if "ENCARREGADO" in funcao_norm:
        return "ENCARREGADO"

    if "MOTORISTA" in funcao_norm:
        return "MOTORISTA"

    # precisa das duas palavras: existem AUXILIAR ADMINISTRATIVO, AUXILIAR DE
    # ALMOXARIFADO e outros que nao tem nada a ver com eletricista
    if "AUXILIAR" in funcao_norm and "ELETRICISTA" in funcao_norm:
        return "AUXILIAR DE ELETRICISTA"

    if "ELETRICISTA" in funcao_norm:
        return "ELETRICISTA"

    # "ENCARREGADO DE PODA" nao cai aqui: encarregado e testado antes
    if "PODADOR" in funcao_norm:
        return "PODADOR"

    # funcoes administrativas e afins: exibe em caixa alta, igual as outras
    return str(funcao).strip().upper()


# Nomes de funcao de VAGA que sao a mesma funcao na operacao, e nao so a
# mesma palavra em outra caixa (decisao do usuario — ver migrations/016).
APELIDOS_FUNCAO_VAGA = {
    "MUNQUEIRO/MOTORISTA": "MOTORISTA",
}


def funcao_da_vaga(texto):
    """Nome canonico da funcao de uma vaga (ComposicaoEquipe.FUNÇÃO_ER):
    maiusculas, sem espaco sobrando, com os apelidos acima resolvidos.

    Sem isto, "Eletricista" e "ELETRICISTA" viravam duas colunas na planilha
    de equipes e duas funcoes diferentes na edicao de vagas. Todo ponto que
    GRAVA ou COMPARA FUNÇÃO_ER passa por aqui.
    """
    funcao = " ".join(str(texto or "").split()).upper()
    return APELIDOS_FUNCAO_VAGA.get(funcao, funcao)


def ordem_funcao(funcao):
    funcao_padrao = padronizar_funcao(funcao)
    return ORDEM_FUNCOES.get(funcao_padrao, 99)


def ordem_folguista(prefixo):
    """Chave de ordenacao: a equipe Folguista aparece depois das demais."""
    return 1 if normalizar(prefixo) == "FOLGUISTA" else 0


def chapas_alocadas_do_banco(session):
    """CHAPAs que ja ocupam alguma vaga."""
    return {
        str(registro.CHAPA).strip()
        for registro in session.query(MembroEquipe.CHAPA)
        .filter(MembroEquipe.CHAPA.isnot(None))
        .all()
    }


def base_da_secao(secao):
    base = DE_PARA_SECOES.get(
        normalizar(secao),
        str(secao).strip() if secao is not None else ""
    )
    return {
        "nome": base,
        "codigo": DE_PARA_BASES.get(normalizar(base), base),
    }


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
    # se autentica sozinha, pela chave da integracao (ver integracao.py)
    "integracao.base_resumo",
}

# rotas em POST que só leem (e a troca da própria senha): o Visualizador usa
CONSULTAS_POR_POST = {
    "exportar_pessoas_resumo",
    "trocar_propria_senha",
    "horas_extras.analise",
    "folgas.excel",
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

    # Visualizador não altera nada. A regra fica aqui, num lugar só, porque
    # várias gravações pedem apenas permissão de ver as equipes
    if (
        usuario.get("somente_leitura")
        and request.method not in ("GET", "HEAD", "OPTIONS")
        and request.endpoint not in CONSULTAS_POR_POST
    ):
        return jsonify({"erro": "Seu acesso é só de consulta: nada pode ser alterado."}), 403

    return None


# ============================================================
# API - SESSÃO
# ============================================================

def corpo_json():
    """Corpo da requisicao como dicionario, ou None.

    request.get_json() puro, com corpo invalido ou sem Content-Type JSON,
    responde um 400/415 em HTML do Werkzeug, fora do formato {"erro": ...}
    que a tela espera. E um JSON valido que nao e objeto (uma lista, um
    numero) quebraria no dados.get(...) e viraria 500. Aqui os dois casos
    viram None, e cada rota ja responde "Dados não enviados." com 400.
    """
    dados = request.get_json(silent=True)
    return dados if isinstance(dados, dict) else None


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

    if not nome_usuario:
        return jsonify({"erro": "Informe o usuário."}), 400
    if len(nome_usuario) > 60 or len(nome) > 120:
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

        session.add(Usuario(
            USUARIO=nome_usuario,
            NOME=nome,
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
    return [
        {
            "valor": nome,
            "rotulo": dados["rotulo"],
            "descricao": dados["descricao"],
            "permissoes": sorted(auth.permissoes_do_nivel(nome, session)),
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


# ============================================================
# GERENTE DA VAGA (derivado, nada gravado na vaga)
# ============================================================

def mapa_hierarquia_usuarios(session):
    """{id: (nome, nivel, responsavel_id)} de todas as contas, para achar o
    gerente de uma vaga sem uma consulta por vaga."""
    return {
        u.id: (u.NOME or "", u.NIVEL, u.RESPONSAVEL_ID)
        for u in session.query(Usuario.id, Usuario.NOME, Usuario.NIVEL, Usuario.RESPONSAVEL_ID).all()
    }


def gerente_da_vaga(composicao, hierarquia):
    """Gerente da vaga: o que foi gravado nela (tela ou planilha) e, sem isso,
    o que vem da hierarquia. Pela hierarquia, sobe de contas a partir do coordenador
    (ou, sem conta de coordenador, do supervisor) até uma conta de nível
    Gerente. Se o próprio coordenador é Gerente, ele é o gerente. Vazio quando
    o responsável da vaga não tem conta ou não há Gerente acima."""
    if (composicao.GERENTE or "").strip():
        return composicao.GERENTE.strip()
    for conta_id in (composicao.COORDENADOR_ID, composicao.SUPERVISOR_ID):
        vistos = set()
        while conta_id and conta_id in hierarquia and conta_id not in vistos:
            vistos.add(conta_id)
            nome, nivel, superior = hierarquia[conta_id]
            if nivel == auth.NIVEL_GERENTE:
                return nome
            conta_id = superior
    return ""


# ============================================================
# API - RESUMO
# ============================================================

@app.route("/api/resumo", methods=["GET"])
@exige_permissao(auth.VER_RESUMO)
def obter_resumo():
    session = SessionLocal()
    try:
        usuario = auth.usuario_logado()

        filtro_base = request.args.get("base", "").strip()
        # cada filtro aceita multiplos valores agora (?tipo=A&tipo=B): a vaga
        # bate se corresponder a QUALQUER um dos valores escolhidos naquela
        # dimensao (OR dentro do filtro, AND entre filtros diferentes)
        filtro_tipos = [t.strip() for t in request.args.getlist("tipo") if t.strip()]
        filtro_setores = [s.strip() for s in request.args.getlist("setor") if s.strip()]
        filtro_coordenadores = [c.strip() for c in request.args.getlist("coordenador") if c.strip()]
        filtro_supervisores = [s.strip() for s in request.args.getlist("supervisor") if s.strip()]
        filtro_gerentes = [g.strip() for g in request.args.getlist("gerente") if g.strip()]
        hierarquia = mapa_hierarquia_usuarios(session)

        # bases escolhidas na tela: a Resumo filtra as bases do lado da tela (a
        # resposta traz todas), mas as OPCOES dos outros filtros so mostram o que
        # existe nessas bases (filtros em cascata)
        bases_das_opcoes = {
            normalizar(b) for b in request.args.getlist("opcoes_base") if b.strip()
        }

        tipos_normalizados = {normalizar(t) for t in filtro_tipos}
        setores_normalizados = {normalizar(s) for s in filtro_setores}
        coordenadores_normalizados = {normalizar(c) for c in filtro_coordenadores}
        supervisores_normalizados = {normalizar(s) for s in filtro_supervisores}
        gerentes_normalizados = {normalizar(g) for g in filtro_gerentes}

        filtrando_folguista = "FOLGUISTA" in tipos_normalizados
        tipos_normalizados_sem_folguista = tipos_normalizados - {"FOLGUISTA"}

        def tipo_bate(tipo, folguista):
            if not tipos_normalizados:
                return True
            if folguista and filtrando_folguista:
                return True
            return bool(tipos_normalizados_sem_folguista) and normalizar(tipo) in tipos_normalizados_sem_folguista

        def campo_bate(valor, normalizados):
            if not normalizados:
                return True
            return normalizar(valor or "") in normalizados

        def vaga_bate_outros_filtros(composicao, tipo, folguista, ignorar):
            """Confere se a vaga bate com os filtros ativos, exceto a
            dimensao 'ignorar' — usado para montar as opcoes de CADA filtro
            considerando os demais ja selecionados (filtros em cascata),
            sem que um filtro restrinja a si mesmo."""
            if ignorar != "tipo" and not tipo_bate(tipo, folguista):
                return False

            if ignorar != "setor" and not campo_bate(composicao.SETOR, setores_normalizados):
                return False

            if ignorar != "coordenador" and not campo_bate(composicao.COORDENADOR, coordenadores_normalizados):
                return False

            if ignorar != "supervisor" and not campo_bate(composicao.SUPERVISOR, supervisores_normalizados):
                return False

            if ignorar != "gerente" and not campo_bate(gerente_da_vaga(composicao, hierarquia), gerentes_normalizados):
                return False

            return True

        equipes = (
            session.query(Equipe)
            .options(
                joinedload(Equipe.composicoes)
                .joinedload(ComposicaoEquipe.membro)
                .joinedload(MembroEquipe.colaborador)
            )
            .order_by(Equipe.BASE, Equipe.PREFIXO)
            .all()
        )

        resumo_bases = {}
        pessoas_disponiveis = {}
        tipos_existentes = set()
        setores_existentes = set()
        coordenadores_existentes = set()
        supervisores_existentes = set()
        gerentes_existentes = set()

        for equipe in equipes:
            # equipe inativa não existe para o Resumo
            if not equipe.ATIVA:
                continue

            if not auth.equipe_visivel(
                usuario, equipe.BASE, tipos_e_setores_da_equipe(equipe), equipe_id=equipe.id,
            ):
                continue

            base = str(equipe.BASE).strip() if equipe.BASE is not None else ""
            if not base:
                continue

            codigo_base = DE_PARA_BASES.get(normalizar(base), base)
            prefixo = str(equipe.PREFIXO).strip() if equipe.PREFIXO is not None else ""
            folguista = eh_folguista(prefixo)

            # so as vagas que batem com o vinculo do usuario -- equipe_visivel
            # libera a equipe INTEIRA quando so uma vaga bate (pensado pro
            # Folguista, que mistura setores), mas isso nao pode vazar pro
            # resumo as vagas de outro setor/disciplina dentro dela (ver
            # vaga_no_escopo).
            composicoes_visiveis = [
                c for c in (equipe.composicoes or []) if vaga_no_escopo(usuario, equipe, c)
            ]

            # o tipo, o setor, o coordenador e o supervisor alimentam o filtro
            # considerando as bases escolhidas na tela (opcoes_base); cada um
            # considera os demais filtros ja selecionados (filtros em cascata),
            # exceto a si mesmo, para nao esconder a propria opcao marcada
            base_nas_opcoes = not bases_das_opcoes or normalizar(base) in bases_das_opcoes

            for composicao in composicoes_visiveis:
                if not base_nas_opcoes:
                    break

                tipo = tipo_equipe_da_vaga(composicao)

                if vaga_bate_outros_filtros(composicao, tipo, folguista, ignorar="tipo"):
                    tipos_existentes.add(tipo)
                    if folguista:
                        tipos_existentes.add("FOLGUISTA")

                if composicao.SETOR and composicao.SETOR.strip():
                    if vaga_bate_outros_filtros(composicao, tipo, folguista, ignorar="setor"):
                        setores_existentes.add(composicao.SETOR.strip())

                if composicao.COORDENADOR and composicao.COORDENADOR.strip():
                    if vaga_bate_outros_filtros(composicao, tipo, folguista, ignorar="coordenador"):
                        coordenadores_existentes.add(composicao.COORDENADOR.strip())

                if composicao.SUPERVISOR and composicao.SUPERVISOR.strip():
                    if vaga_bate_outros_filtros(composicao, tipo, folguista, ignorar="supervisor"):
                        supervisores_existentes.add(composicao.SUPERVISOR.strip())

                gerente_vaga = gerente_da_vaga(composicao, hierarquia)
                if gerente_vaga and vaga_bate_outros_filtros(composicao, tipo, folguista, ignorar="gerente"):
                    gerentes_existentes.add(gerente_vaga)

            if filtro_base:
                filtro_norm = normalizar(filtro_base)
                if filtro_norm not in (normalizar(base), normalizar(codigo_base)):
                    continue

            if base not in resumo_bases:
                resumo_bases[base] = {
                    "base": base,
                    "codigo": codigo_base,
                    "grupos": {},
                }

            if codigo_base not in pessoas_disponiveis:
                pessoas_disponiveis[codigo_base] = {
                    "base": base,
                    "codigo": codigo_base,
                    "funcoes": {},
                    "detalhes": {},
                }

            for composicao in composicoes_visiveis:
                tipo = tipo_equipe_da_vaga(composicao)

                if not tipo_bate(tipo, folguista):
                    continue

                if not campo_bate(composicao.SETOR, setores_normalizados):
                    continue

                if not campo_bate(composicao.COORDENADOR, coordenadores_normalizados):
                    continue

                if not campo_bate(composicao.SUPERVISOR, supervisores_normalizados):
                    continue

                if not campo_bate(gerente_da_vaga(composicao, hierarquia), gerentes_normalizados):
                    continue

                funcao_exibicao = padronizar_funcao(composicao.FUNÇÃO_ER)
                if not funcao_exibicao:
                    continue

                chave = "FOLGUISTA" if folguista else tipo
                grupo = resumo_bases[base]["grupos"].setdefault(chave, {
                    "tipo": chave,
                    "folguista": folguista,
                    "prefixos": set(),
                    "prefixos_extra": set(),
                    "funcoes": {},
                })
                grupo["prefixos"].add(prefixo)
                if equipe.EXTRA:
                    grupo["prefixos_extra"].add(prefixo)

                registro = grupo["funcoes"].setdefault(
                    funcao_exibicao, {"vagas": 0, "alocados": 0, "extra": 0}
                )
                # vaga de Folguista Extra ou de uma equipe extra: conta como
                # alocado (realizado), não como vaga prevista
                vaga_extra = eh_extra(composicao) or bool(equipe.EXTRA)
                if not vaga_extra:
                    registro["vagas"] += 1

                if composicao.membro and composicao.membro.colaborador:
                    colaborador = composicao.membro.colaborador
                    registro["alocados"] += 1
                    if vaga_extra:
                        registro["extra"] += 1

                    # Indexado pela funcao da VAGA (funcao_exibicao), a mesma chave
                    # usada para contar "alocados" acima. Antes isso era indexado pela
                    # funcao cadastrada no colaborador (Colaborador.FUNÇÃO), que pode
                    # divergir da funcao da vaga que ele ocupa — a lista de detalhes
                    # ficava vazia mesmo com "alocados" > 0 quando as duas nao batiam
                    # (ou quando a funcao do colaborador caia fora de ORDEM_FUNCOES).
                    pessoas_disponiveis[codigo_base]["funcoes"][funcao_exibicao] = (
                        pessoas_disponiveis[codigo_base]["funcoes"].get(funcao_exibicao, 0) + 1
                    )
                    pessoas_disponiveis[codigo_base]["detalhes"].setdefault(funcao_exibicao, []).append({
                        "base": base,
                        "codigo_base": codigo_base,
                        "equipe": prefixo,
                        "tipo": tipo,
                        # disciplina como aparece na tela (FOLGUISTA para equipes
                        # folguista) e se a vaga e Folguista Extra -- usados pelo
                        # detalhe da Diferenca na tela inicial
                        "grupo": chave,
                        "extra": vaga_extra,
                        "chapa": str(colaborador.CHAPA).strip(),
                        "nome": str(colaborador.NOME).strip(),
                        "funcao": funcao_exibicao,
                        "funcao_sistema": str(colaborador.FUNÇÃO).strip() if colaborador.FUNÇÃO else "",
                        "secao_sistema": str(colaborador.SEÇÃO_TRATADA).strip()
                        if colaborador.SEÇÃO_TRATADA
                        else base_da_secao(colaborador.SEÇÃO)["nome"],
                        "secao": str(colaborador.SEÇÃO).strip() if colaborador.SEÇÃO else "",
                        "tipo_ccusto": str(colaborador.TIPO_CCUSTO).strip() if colaborador.TIPO_CCUSTO else "",
                        "vaga": str(composicao.FUNÇÃO_ER).strip() if composicao.FUNÇÃO_ER else "",
                        # quem esta alocado numa vaga nunca esta afastado (marcar
                        # afastado libera a vaga -- ver /api/colaboradores/afastar),
                        # mas o campo entra aqui tambem pra tabela ter a mesma
                        # coluna dos nao alocados.
                        "afastado": False,
                        "justificativa": "",
                        "afastado_por": "",
                        "afastado_em": "",
                    })

        resultado = []
        for base, dados_base in resumo_bases.items():
            grupos = []

            for chave, dados_grupo in sorted(
                dados_base["grupos"].items(),
                key=lambda item: (item[1]["folguista"], item[0]),
            ):
                funcoes = [
                    {
                        "funcao": funcao,
                        "vagas": dados["vagas"],
                        "alocados": dados["alocados"],
                        "extra": dados.get("extra", 0),
                        "diferenca": dados["alocados"] - dados["vagas"],
                    }
                    for funcao, dados in sorted(
                        dados_grupo["funcoes"].items(),
                        key=lambda item: ordem_funcao(item[0]),
                    )
                ]

                vagas = sum(f["vagas"] for f in funcoes)
                alocados = sum(f["alocados"] for f in funcoes)
                extra = sum(f["extra"] for f in funcoes)

                grupos.append({
                    "tipo": chave,
                    "folguista": dados_grupo["folguista"],
                    "rotulo": chave,
                    "equipes": len(dados_grupo["prefixos"]),
                    # prefixos das equipes que compoem a contagem, para a lista
                    # aberta ao clicar no numero de equipes
                    "prefixos": sorted(dados_grupo["prefixos"]),
                    "prefixos_extra": sorted(dados_grupo["prefixos_extra"]),
                    "funcoes": funcoes,
                    "vagas": vagas,
                    "alocados": alocados,
                    "extra": extra,
                    "diferenca": alocados - vagas,
                })

            # com filtro de tipo, a base so aparece se tiver aquele tipo:
            # sem isso sobrariam cards de base vazios na tela
            if not grupos:
                continue

            resultado.append({
                "base": base,
                "codigo": dados_base["codigo"],
                "grupos": grupos,
                "equipes": sum(g["equipes"] for g in grupos),
                "vagas": sum(g["vagas"] for g in grupos),
                "alocados": sum(g["alocados"] for g in grupos),
                "extra": sum(g["extra"] for g in grupos),
            })

        resultado.sort(key=lambda item: item["base"])

        total_vagas = sum(item["vagas"] for item in resultado)
        total_alocados = sum(item["alocados"] for item in resultado)

        # totais por disciplina, para os chips do topo
        totais_por_grupo = {}
        for item in resultado:
            for grupo in item["grupos"]:
                chave = (grupo["tipo"], grupo["folguista"])
                acumulado = totais_por_grupo.setdefault(chave, {
                    "tipo": grupo["tipo"],
                    "folguista": grupo["folguista"],
                    "rotulo": grupo["rotulo"],
                    "equipes": 0,
                    "vagas": 0,
                    "alocados": 0,
                    "extra": 0,
                })
                acumulado["equipes"] += grupo["equipes"]
                acumulado["vagas"] += grupo["vagas"]
                acumulado["alocados"] += grupo["alocados"]
                acumulado["extra"] += grupo["extra"]

        grupos_totais = [
            {**dados, "diferenca": dados["alocados"] - dados["vagas"]}
            for dados in sorted(
                totais_por_grupo.values(),
                key=lambda d: (d["tipo"], d["folguista"]),
            )
        ]

        total_extra = sum(item["extra"] for item in resultado)

        total = {
            "base": "TOTAL",
            "grupos": grupos_totais,
            "equipes": sum(g["equipes"] for g in grupos_totais),
            "vagas": total_vagas,
            "alocados": total_alocados,
            "extra": total_extra,
            "diferenca": total_alocados - total_vagas,
        }

        lista_disponiveis = [
            {
                "base": dados["base"],
                "codigo": codigo,
                "funcoes": dados["funcoes"],
                "detalhes": dados["detalhes"],
            }
            for codigo, dados in pessoas_disponiveis.items()
        ]

        chapas_alocadas = chapas_alocadas_do_banco(session)

        # So as contagens por base e funcao. Os nomes ficam de fora de proposito:
        # eram 175 KB dos 185 KB da resposta, e a tela mostra apenas o numero ate
        # alguem abrir uma celula. Os nomes vem por /api/pessoas-nao-alocadas.
        # So busca as 3 colunas usadas aqui (nao o objeto Colaborador inteiro):
        # mais barato de montar quando a tabela tem alguns milhares de linhas.
        nao_alocados = {}
        colaboradores_cols = (
            session.query(Colaborador.CHAPA, Colaborador.SEÇÃO, Colaborador.FUNÇÃO)
            .filter(Colaborador.TIPO_FUNÇÃO == "DIRETO")
            .all()
        )
        for chapa, secao, funcao_bruta in colaboradores_cols:
            if str(chapa).strip() in chapas_alocadas:
                continue

            funcao = padronizar_funcao(funcao_bruta)
            if funcao not in ORDEM_FUNCOES:
                continue

            dados_base = base_da_secao(secao)
            registro = nao_alocados.setdefault(dados_base["codigo"], {
                "base": dados_base["nome"],
                "codigo": dados_base["codigo"],
                "funcoes": {},
            })
            registro["funcoes"][funcao] = registro["funcoes"].get(funcao, 0) + 1

        bases_filtro = [{"base": item["base"], "codigo": item["codigo"]} for item in resultado]

        total_afastados = (
            session.query(Colaborador).filter(Colaborador.AFASTADO.is_(True)).count()
        )

        return jsonify({
            "bases": resultado,
            "total": total,
            "bases_filtro": bases_filtro,
            "base_selecionada": filtro_base,
            "tipos_filtro": sorted(tipos_existentes),
            "tipos_selecionados": filtro_tipos,
            "setores_filtro": sorted(setores_existentes),
            "setores_selecionados": filtro_setores,
            "coordenadores_filtro": sorted(coordenadores_existentes),
            "coordenadores_selecionados": filtro_coordenadores,
            "supervisores_filtro": sorted(supervisores_existentes),
            "supervisores_selecionados": filtro_supervisores,
            "gerentes_filtro": sorted(gerentes_existentes),
            "gerentes_selecionados": filtro_gerentes,
            "pessoas_disponiveis": lista_disponiveis,
            "nao_alocados_por_base": list(nao_alocados.values()),
            "afastados_total": total_afastados,
        })
    except Exception as erro:
        print(f"[ERRO] obter_resumo: {erro}")
        return jsonify({"erro": "Não foi possível carregar o resumo."}), 500
    finally:
        session.close()


@app.route("/api/pessoas-nao-alocadas", methods=["GET"])
@exige_permissao(auth.VER_RESUMO)
def obter_pessoas_nao_alocadas():
    """Nomes de quem esta sem vaga, de uma funcao e das bases pedidas.

    Separado do resumo porque a lista inteira passa de mil nomes: o resumo so
    precisa das contagens e busca os nomes quando alguem abre uma celula.
    Aceita 'base' repetido (?base=BCB&base=STI) para acompanhar o filtro da tela.
    """
    filtro_funcao = request.args.get("funcao", "").strip()
    filtro_bases = {b.strip() for b in request.args.getlist("base") if b.strip()}

    session = SessionLocal()
    try:
        chapas_alocadas = chapas_alocadas_do_banco(session)

        # so "DIRETO" entra no conjunto disponivel pra alocacao (ver
        # obter_colaboradores, mesmo criterio)
        colaboradores_diretos = (
            session.query(Colaborador)
            .filter(Colaborador.TIPO_FUNÇÃO == "DIRETO")
            .order_by(Colaborador.NOME)
            .all()
        )

        resultado = []
        for colab in colaboradores_diretos:
            chapa = str(colab.CHAPA).strip()
            if chapa in chapas_alocadas:
                continue

            if filtro_funcao and padronizar_funcao(colab.FUNÇÃO) != filtro_funcao:
                continue

            secao = str(colab.SEÇÃO).strip() if colab.SEÇÃO else ""
            dados_base = base_da_secao(secao)
            if filtro_bases and dados_base["codigo"] not in filtro_bases:
                continue

            resultado.append({
                "chapa": chapa,
                "nome": str(colab.NOME).strip() if colab.NOME else "",
                "funcao": str(colab.FUNÇÃO).strip() if colab.FUNÇÃO else "",
                "secao": secao,
                "tipo_ccusto": str(colab.TIPO_CCUSTO).strip() if colab.TIPO_CCUSTO else "",
                "base": dados_base["nome"],
                "codigo": dados_base["codigo"],
                "afastado": bool(colab.AFASTADO),
                "justificativa": justificativa_visivel(colab),
                **dados_afastamento(colab),
            })

        return jsonify(resultado)
    except Exception as erro:
        print(f"[ERRO] obter_pessoas_nao_alocadas: {erro}")
        return jsonify({"erro": "Não foi possível carregar os não alocados."}), 500
    finally:
        session.close()


@app.route("/api/exportar-pessoas", methods=["POST"])
@exige_permissao(auth.VER_RESUMO)
def exportar_pessoas_resumo():
    """Base completa do Resumo, num xlsx com 4 abas — o MESMO arquivo nos dois
    botões da tela (ícone do Excel em "Pessoas alocadas" e "Exportar Base"
    da Composição):

    - Pessoas alocadas / Pessoas não alocadas: as pessoas que a tela está
      mostrando (já com os filtros). A tela manda só QUEM; o resto (vaga,
      equipe, responsáveis, cadastro, rateio, quem justificou o afastamento
      e quando) vem do banco, para o arquivo ter tudo.
    - Indiretos: quem está alocado na página Indiretos (setor, base,
      responsável).
    - Colaboradores: o cadastro inteiro.
    """
    dados = corpo_json() or {}

    def chapas_da_lista(chave):
        chapas = []
        for linha in dados.get(chave) or []:
            if isinstance(linha, dict):
                chapa = str(linha.get("chapa") or "").strip()
                if chapa and chapa not in chapas:
                    chapas.append(chapa)
        return chapas

    chapas_alocadas = chapas_da_lista("alocadas")
    chapas_nao_alocadas = chapas_da_lista("nao_alocadas")

    # afastamento e desligamento (marcação, justificativa, data e quem
    # registrou) só saem no arquivo de Administrador, Gerente e Coordenador
    eh_administrador = auth.pode_ver_motivo_fora_de_operacao(auth.usuario_logado())
    ve_observacao = auth.pode_ver_observacao(auth.usuario_logado())

    session = SessionLocal()
    try:
        colaboradores = session.query(Colaborador).order_by(Colaborador.NOME).all()
        por_chapa = {c.CHAPA: c for c in colaboradores}

        rateios = {}
        for chapa, rateio, grupo in session.query(
            Rateio.CHAPA, Rateio.RATEIO_FUNCIONARIO, Rateio.GRPCCUSTO
        ).all():
            item = rateios.setdefault(chapa, {"rateios": [], "grupos": []})
            if rateio and rateio not in item["rateios"]:
                item["rateios"].append(rateio)
            if grupo and grupo not in item["grupos"]:
                item["grupos"].append(grupo)

        def rateio_de(chapa, campo):
            return " / ".join(rateios.get(chapa, {}).get(campo, []))

        # CHAPA -> vaga que ocupa (com a equipe)
        vagas = {
            membro.CHAPA: membro.composicao
            for membro in session.query(MembroEquipe)
            .options(joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe))
            .all()
        }

        # A tela diz QUEM (para respeitar os filtros dela), mas o servidor só
        # entrega o que o escopo da conta alcança: quem altera a lista na
        # requisição não ganha acesso a pessoas de outras equipes e bases.
        usuario = auth.usuario_logado()
        bases_do_escopo = bases_visiveis_do_usuario(session, usuario)

        def alocada_no_escopo(vaga):
            return vaga_no_escopo(usuario, vaga.equipe, vaga)

        chapas_alocadas = [
            c for c in chapas_alocadas
            if c in vagas and alocada_no_escopo(vagas[c])
        ]
        chapas_nao_alocadas = [
            c for c in chapas_nao_alocadas
            if c not in vagas
            and (por_chapa.get(c) is not None)
            and (por_chapa[c].TIPO_FUNÇÃO or "").upper() == "DIRETO"
            and (
                bases_do_escopo is None
                or base_da_secao(por_chapa[c].SEÇÃO)["codigo"] in bases_do_escopo
            )
        ]

        def cadastro(colaborador):
            return {
                "FUNÇÃO NO CADASTRO": colaborador.FUNÇÃO or "",
                "SEÇÃO": colaborador.SEÇÃO_TRATADA or colaborador.SEÇÃO or "",
                "TIPO CCUSTO": colaborador.TIPO_CCUSTO or "",
                "RATEIO_FUNCIONARIO": rateio_de(colaborador.CHAPA, "rateios"),
                "GRPCCUSTO": rateio_de(colaborador.CHAPA, "grupos"),
                "SITUAÇÃO": colaborador.SITUAÇÃO or "",
                "ADMISSÃO": data_br(colaborador.ADMISSÃO),
                "OBSERVAÇÃO": (colaborador.OBSERVACAO or "") if ve_observacao else "",
            }

        # ---------- Pessoas alocadas
        hierarquia_export = mapa_hierarquia_usuarios(session)
        alocadas = []
        for chapa in chapas_alocadas:
            colaborador = por_chapa.get(chapa)
            vaga = vagas.get(chapa)
            if not colaborador or not vaga:
                continue
            equipe = vaga.equipe
            alocadas.append({
                "BASE": equipe.BASE if equipe else "",
                "EQUIPE": equipe.PREFIXO if equipe else "",
                "TIPO EQUIPE": tipo_equipe_da_vaga(vaga),
                "FUNÇÃO DA VAGA": vaga.FUNÇÃO_ER or "",
                "VAGA": "EXTRA" if (eh_extra(vaga) or (equipe and equipe.EXTRA)) else "PADRÃO",
                "SETOR": vaga.SETOR or "",
                "SUPERVISOR": vaga.SUPERVISOR or "",
                "COORDENADOR": vaga.COORDENADOR or "",
                "GERENTE": gerente_da_vaga(vaga, hierarquia_export),
                "CHAPA": chapa,
                "COLABORADOR": colaborador.NOME or "",
                **cadastro(colaborador),
            })

        # ---------- Pessoas não alocadas
        nao_alocadas = []
        for chapa in chapas_nao_alocadas:
            colaborador = por_chapa.get(chapa)
            if not colaborador:
                continue
            nao_alocadas.append({
                "CHAPA": chapa,
                "COLABORADOR": colaborador.NOME or "",
                "BASE (CADASTRO)": base_da_secao(colaborador.SEÇÃO)["codigo"],
                **cadastro(colaborador),
                "FORA DE OPERAÇÃO": (
                    "DESLIGAMENTO" if colaborador.DATA_DESLIGAMENTO
                    else "AFASTADO" if colaborador.AFASTADO
                    else ""
                ),
                # desligamento não tem justificativa: a data ocupa a mesma coluna
                "JUSTIFICATIVA": (
                    data_br(colaborador.DATA_DESLIGAMENTO)
                    if colaborador.DATA_DESLIGAMENTO
                    else colaborador.JUSTIFICATIVA_AFASTAMENTO or ""
                ),
                "JUSTIFICADO POR": colaborador.AFASTADO_POR or "",
                "DATA DA JUSTIFICATIVA": data_br(colaborador.AFASTADO_EM),
            })

        # ---------- Indiretos (página Indiretos)
        indiretos = []
        try:
            alocacoes_indiretos = (
                session.query(AlocacaoIndireto)
                .order_by(AlocacaoIndireto.SETOR, AlocacaoIndireto.BASE)
                .all()
            )
        except Exception as erro:
            # tabela ainda não criada (migrations/018): o Resumo continua
            # exportando, só a aba Indiretos sai vazia
            session.rollback()
            print(f"[AVISO] exportar_pessoas_resumo sem indiretos: {erro}")
            alocacoes_indiretos = []
        # subsetor herdado do chefe quando a pessoa não tem um próprio
        alocacoes_por_chapa = {a.CHAPA: a for a in alocacoes_indiretos}
        for alocacao in alocacoes_indiretos:
            colaborador = por_chapa.get(alocacao.CHAPA)
            # RESPONSÁVEL é o topo do setor; o chefe imediato vai em coluna própria
            chapa_topo = topo_do_setor(alocacoes_por_chapa, alocacao.CHAPA)
            responsavel = por_chapa.get(chapa_topo)
            imediato = por_chapa.get(alocacao.RESPONSAVEL_CHAPA)
            indiretos.append({
                "SETOR": alocacao.SETOR,
                "SUBSETOR": subsetor_efetivo(alocacoes_por_chapa, alocacao.CHAPA) or "GERAL",
                "BASE": alocacao.BASE,
                "CHAPA": alocacao.CHAPA,
                "COLABORADOR": colaborador.NOME if colaborador else "",
                "FUNÇÃO NO CADASTRO": (colaborador.FUNÇÃO or "") if colaborador else "",
                # a escolhida na página Indiretos, se houver (migrations/020)
                "FUNÇÃO NO SETOR": alocacao.FUNCAO
                or ((colaborador.FUNÇÃO or "") if colaborador else ""),
                "CHAPA RESPONSÁVEL": chapa_topo,
                "RESPONSÁVEL": responsavel.NOME if responsavel else "",
                "CHAPA CHEFE IMEDIATO": alocacao.RESPONSAVEL_CHAPA or "",
                "CHEFE IMEDIATO": imediato.NOME if imediato else "",
                "OBSERVAÇÃO": (alocacao.OBSERVACAO or "") if ve_observacao else "",
                "ALOCADO POR": alocacao.ALOCADO_POR or "",
                "ALOCADO EM": data_br(alocacao.ALOCADO_EM),
            })
        indiretos.sort(key=lambda l: (l["SETOR"], l["BASE"], l["COLABORADOR"]))

        # ---------- Colaboradores (cadastro inteiro)
        df_colaboradores = montar_consulta_colaboradores(session, colaboradores)
        if eh_administrador:
            df_colaboradores["AFASTADO"] = [
                "SIM" if c.AFASTADO and not c.DATA_DESLIGAMENTO else "" for c in colaboradores
            ]
            df_colaboradores["DESLIGAMENTO"] = [data_br(c.DATA_DESLIGAMENTO) for c in colaboradores]
        df_colaboradores["ADMISSÃO"] = [data_br(c.ADMISSÃO) for c in colaboradores]
        df_colaboradores["OBSERVAÇÃO"] = [
            (c.OBSERVACAO or "") if ve_observacao else "" for c in colaboradores
        ]

        colunas_cadastro = [
            "FUNÇÃO NO CADASTRO", "SEÇÃO", "TIPO CCUSTO", "RATEIO_FUNCIONARIO",
            "GRPCCUSTO", "SITUAÇÃO", "ADMISSÃO", "OBSERVAÇÃO",
        ]
        colunas_fora_operacao = (
            [
                "FORA DE OPERAÇÃO", "JUSTIFICATIVA",
                "JUSTIFICADO POR", "DATA DA JUSTIFICATIVA",
            ]
            if eh_administrador
            else []
        )
        abas = [
            ("Pessoas alocadas", pd.DataFrame(alocadas, columns=[
                "BASE", "EQUIPE", "TIPO EQUIPE", "FUNÇÃO DA VAGA", "VAGA", "SETOR",
                "SUPERVISOR", "COORDENADOR", "GERENTE", "CHAPA", "COLABORADOR", *colunas_cadastro,
            ])),
            ("Pessoas não alocadas", pd.DataFrame(nao_alocadas, columns=[
                "CHAPA", "COLABORADOR", "BASE (CADASTRO)", *colunas_cadastro,
                *colunas_fora_operacao,
            ])),
            ("Indiretos", pd.DataFrame(indiretos, columns=[
                "SETOR", "SUBSETOR", "BASE", "CHAPA", "COLABORADOR", "FUNÇÃO NO CADASTRO",
                "FUNÇÃO NO SETOR", "CHAPA RESPONSÁVEL", "RESPONSÁVEL",
                "CHAPA CHEFE IMEDIATO", "CHEFE IMEDIATO", "OBSERVAÇÃO", "ALOCADO POR", "ALOCADO EM",
            ])),
            ("Colaboradores", df_colaboradores),
        ]

        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            for nome_aba, df in abas:
                df.to_excel(writer, index=False, sheet_name=nome_aba)
                planilhas_estilo.estilizar_aba(writer.sheets[nome_aba], consulta=True)
                planilhas_estilo.destacar_valor(writer.sheets[nome_aba], "AFASTADO", "SIM")
                planilhas_estilo.destacar_valor(writer.sheets[nome_aba], "FORA DE OPERAÇÃO", "AFASTADO")
                planilhas_estilo.destacar_valor(writer.sheets[nome_aba], "FORA DE OPERAÇÃO", "DESLIGAMENTO")

            planilhas_estilo.adicionar_instrucoes(
                writer.book,
                "Base do Resumo",
                [
                    ("O que é", "Exportação do Resumo. É só consulta: o sistema não lê este arquivo de volta."),
                    ("Pessoas alocadas", "Quem ocupa uma vaga, entre as pessoas que a tela mostrava com os filtros do momento: equipe, disciplina, vaga, setor, supervisor, coordenador, gerente e os dados do cadastro."),
                    (
                        "Pessoas não alocadas",
                        "Quem está no quadro e não ocupa vaga (com os mesmos filtros)"
                        + (
                            ", com o motivo de estar fora de operação: afastamento (justificativa, quem justificou e a data) ou desligamento (data do desligamento)."
                            if eh_administrador
                            else "."
                        ),
                    ),
                    ("Indiretos", "Todos os indiretos alocados na página Indiretos: setor, base, responsável (o topo do setor) e chefe imediato."),
                    ("Colaboradores", "O cadastro inteiro, sem filtro."),
                    ("OBSERVAÇÃO", "Nas abas de pessoas e Colaboradores, a observação do colaborador escrita no Banco de Dados (ex.: férias). Na aba Indiretos, a observação da alocação no setor."),
                    *(
                        [("AFASTADO", "Linhas com SIM aparecem destacadas em amarelo.")]
                        if eh_administrador
                        else []
                    ),
                ],
                legenda=False,
            )

        buffer.seek(0)
        return send_file(
            buffer,
            mimetype=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
            as_attachment=True,
            download_name="base-resumo.xlsx",
        )
    except Exception as erro:
        print(f"[ERRO] exportar_pessoas_resumo: {erro}")
        return jsonify({"erro": "Não foi possível gerar a planilha."}), 500
    finally:
        session.close()


# horário de Brasília (o Maranhão não tem horário de verão): datas gravadas
# em UTC aparecem na planilha no horário local
FUSO_LOCAL = timezone(timedelta(hours=-3))


def data_br(valor):
    """Data (ou data e hora) no formato dd/mm/aaaa para as planilhas."""
    if not valor:
        return ""
    if isinstance(valor, datetime):
        if valor.tzinfo:
            valor = valor.astimezone(FUSO_LOCAL)
        return valor.strftime("%d/%m/%Y %H:%M")
    return valor.strftime("%d/%m/%Y")


@app.route("/api/pessoas-afastadas", methods=["GET"])
@exige_permissao(auth.VER_RESUMO)
def obter_pessoas_afastadas():
    """Chapa, nome, função e seção (do sistema) de quem está marcado como
    afastado -- separado do resumo pelo mesmo motivo de /api/pessoas-nao-alocadas:
    o card so precisa da contagem, os nomes vem sob demanda ao abrir a tabela."""
    session = SessionLocal()
    try:
        resultado = []
        colaboradores = (
            session.query(Colaborador)
            .filter(Colaborador.AFASTADO.is_(True))
            .order_by(Colaborador.NOME)
            .all()
        )
        for colaborador in colaboradores:
            resultado.append({
                "chapa": str(colaborador.CHAPA).strip(),
                "nome": str(colaborador.NOME).strip() if colaborador.NOME else "",
                "funcao_sistema": str(colaborador.FUNÇÃO).strip() if colaborador.FUNÇÃO else "",
                "secao_sistema": str(colaborador.SEÇÃO_TRATADA).strip()
                if colaborador.SEÇÃO_TRATADA
                else base_da_secao(colaborador.SEÇÃO)["nome"],
                "justificativa": justificativa_visivel(colaborador),
                **dados_afastamento(colaborador),
            })

        return jsonify(resultado)
    except Exception as erro:
        print(f"[ERRO] obter_pessoas_afastadas: {erro}")
        return jsonify({"erro": "Não foi possível carregar os afastados."}), 500
    finally:
        session.close()


# ============================================================
# API - EQUIPES
# ============================================================

@app.route("/api/equipes", methods=["GET"])
@exige_permissao(auth.VER_EQUIPES)
def obter_equipes():
    session = SessionLocal()
    try:
        usuario = auth.usuario_logado()

        equipes = (
            session.query(Equipe)
            .options(
                joinedload(Equipe.composicoes)
                .joinedload(ComposicaoEquipe.membro)
                .joinedload(MembroEquipe.colaborador)
            )
            .order_by(Equipe.PREFIXO)
            .all()
        )

        # equipe inativa só aparece onde se cadastra (?incluir_inativas=1)
        incluir_inativas = request.args.get("incluir_inativas") == "1"

        hierarquia_vagas = mapa_hierarquia_usuarios(session)

        resultado = []
        for equipe in equipes:
            if not equipe.ATIVA and not incluir_inativas:
                continue
            if not auth.equipe_visivel(
                usuario, equipe.BASE, tipos_e_setores_da_equipe(equipe), equipe_id=equipe.id,
            ):
                continue
            composicoes = sorted(
                (c for c in equipe.composicoes if vaga_no_escopo(usuario, equipe, c)),
                key=lambda item: (ordem_funcao(item.FUNÇÃO_ER), item.id),
            )

            vagas = []
            for composicao in composicoes:
                colaborador = None
                if composicao.membro and composicao.membro.colaborador:
                    colaborador = composicao.membro.colaborador

                vagas.append({
                    "id": composicao.id,
                    "funcao_er": composicao.FUNÇÃO_ER or "",
                    "tipo": tipo_equipe_da_vaga(composicao),
                    "setor": composicao.SETOR or "",
                    "supervisor": composicao.SUPERVISOR or "",
                    "coordenador": composicao.COORDENADOR or "",
                    "supervisor_id": composicao.SUPERVISOR_ID,
                    "coordenador_id": composicao.COORDENADOR_ID,
                    "gerente": gerente_da_vaga(composicao, hierarquia_vagas),
                    "gerente_definido": composicao.GERENTE or "",
                    "eh_extra": eh_extra(composicao),
                    "ocupada": colaborador is not None,
                    "colaborador": {
                        "chapa": str(colaborador.CHAPA),
                        "nome": colaborador.NOME or "",
                        "funcao": colaborador.FUNÇÃO or "",
                        **dados_observacao(colaborador),
                    } if colaborador else None,
                })

            base_equipe = equipe.BASE or ""
            resultado.append({
                "id": equipe.id,
                "prefixo": equipe.PREFIXO or "",
                "base": base_equipe,
                # a sigla vem pronta do servidor para a tela nao precisar manter
                # uma copia propria do de/para das bases
                "codigo_base": DE_PARA_BASES.get(normalizar(base_equipe), base_equipe),
                "tipos": tipos_da_equipe(equipe),
                "setores": setores_da_equipe(equipe),
                "folguista": eh_folguista(equipe.PREFIXO),
                "extra": bool(equipe.EXTRA),
                "ativa": bool(equipe.ATIVA),
                "vagas": vagas,
            })

        resultado.sort(
            key=lambda equipe: (
                ordem_folguista(equipe["prefixo"]),
                equipe["prefixo"],
            )
        )

        return jsonify(resultado)
    except Exception as erro:
        print(f"[ERRO] obter_equipes: {erro}")
        return jsonify({"erro": "Não foi possível carregar as equipes."}), 500
    finally:
        session.close()


# ============================================================
# API - CADASTRO DE EQUIPES E VAGAS
# ============================================================

@app.route("/api/responsaveis-vaga", methods=["GET"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def listar_responsaveis_vaga():
    """Contas que podem ser escolhidas como supervisor ou coordenador de uma
    vaga, na tela de Cadastro de Vagas (ver database/responsaveis_vaga.py)."""
    session = SessionLocal()
    try:
        contas = (
            session.query(Usuario)
            .filter(Usuario.NIVEL.in_([auth.NIVEL_SUPERVISOR, auth.NIVEL_COORDENADOR, auth.NIVEL_GERENTE]))
            .order_by(Usuario.NOME)
            .all()
        )
        return jsonify([
            {
                "id": conta.id,
                "nome": conta.NOME,
                "usuario": conta.USUARIO,
                "nivel": conta.NIVEL,
                "ativo": bool(conta.ATIVO),
            }
            for conta in contas
        ])
    finally:
        session.close()


@app.route("/api/equipes", methods=["POST"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def criar_equipe():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    base = str(dados.get("base", "")).strip().upper()
    prefixo = str(dados.get("prefixo", "")).strip()

    if not base:
        return jsonify({"erro": "Base não informada."}), 400
    if not prefixo:
        return jsonify({"erro": "Prefixo não informado."}), 400

    session = SessionLocal()
    try:
        existente = (
            session.query(Equipe)
            .filter(Equipe.BASE == base, Equipe.PREFIXO == prefixo)
            .first()
        )
        if existente:
            return jsonify({"erro": "Já existe uma equipe com essa base e prefixo."}), 400

        equipe = Equipe(BASE=base, PREFIXO=prefixo)
        if "extra" in dados:
            if not (auth.usuario_logado() or {}).get("ignora_vinculos"):
                return jsonify({"erro": "Só o Administrador marca uma equipe como extra."}), 403
            equipe.EXTRA = bool(dados.get("extra"))
        session.add(equipe)
        session.commit()

        return jsonify({
            "sucesso": True,
            "equipe": {"id": equipe.id, "base": equipe.BASE, "prefixo": equipe.PREFIXO},
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe uma equipe com essa base e prefixo."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] criar_equipe: {erro}")
        return jsonify({"erro": "Não foi possível criar a equipe."}), 500
    finally:
        session.close()


def responsaveis_por_tipo(vagas, padrao):
    """Setor, supervisor, coordenador e gerente de cada disciplina, para a planilha
    virtual de criar_equipe/atualizar_equipe e da edição em massa.

    São por equipe + disciplina: uma vaga do corpo que traz qualquer um dos
    três define os da disciplina dela; sem eles, vale 'padrao' (os campos da
    equipe inteira, que é como a edição em massa manda)."""
    por_tipo = {}
    for vaga in vagas or []:
        if not any(chave in vaga for chave in ("setor", "supervisor", "coordenador", "gerente")):
            continue
        tipo = str(vaga.get("tipo", "")).strip().upper() or TIPO_EQUIPE_PADRAO
        por_tipo.setdefault(tipo, tuple(
            str(vaga.get(chave) or "").strip()
            for chave in ("setor", "supervisor", "coordenador", "gerente")
        ))
    return lambda tipo: por_tipo.get(tipo, padrao)


@app.route("/api/equipes/<int:equipe_id>", methods=["PUT"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def atualizar_equipe(equipe_id):
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    base = str(dados.get("base", "")).strip().upper()
    prefixo = str(dados.get("prefixo", "")).strip()

    if not base:
        return jsonify({"erro": "Base não informada."}), 400
    if not prefixo:
        return jsonify({"erro": "Prefixo não informado."}), 400

    session = SessionLocal()
    try:
        equipe = (
            session.query(Equipe)
            .options(joinedload(Equipe.composicoes).joinedload(ComposicaoEquipe.membro))
            .filter(Equipe.id == equipe_id)
            .first()
        )
        if not equipe:
            return jsonify({"erro": "Equipe não encontrada."}), 404

        duplicada = (
            session.query(Equipe)
            .filter(
                Equipe.BASE == base,
                Equipe.PREFIXO == prefixo,
                Equipe.id != equipe_id,
            )
            .first()
        )
        if duplicada:
            return jsonify({"erro": "Já existe uma equipe com essa base e prefixo."}), 400

        equipe.BASE = base
        equipe.PREFIXO = prefixo

        # Equipe extra e equipe inativa: só o Administrador muda. Inativar
        # deixa os colaboradores livres (sem vaga) e a equipe sai das listas.
        liberados = 0
        for campo, atual in (("extra", bool(equipe.EXTRA)), ("ativa", bool(equipe.ATIVA))):
            if campo in dados and bool(dados.get(campo)) != atual:
                if not (auth.usuario_logado() or {}).get("ignora_vinculos"):
                    return jsonify({
                        "erro": "Só o Administrador altera se a equipe é extra ou está ativa."
                    }), 403
        if "extra" in dados:
            equipe.EXTRA = bool(dados.get("extra"))
        if "ativa" in dados:
            nova_ativa = bool(dados.get("ativa"))
            if equipe.ATIVA and not nova_ativa:
                for composicao in equipe.composicoes:
                    if composicao.membro:
                        session.delete(composicao.membro)
                        liberados += 1
                if liberados:
                    session.flush()
                    session.refresh(equipe)
            equipe.ATIVA = nova_ativa

        # edicao completa (opcional): setor/supervisor/coordenador propagados
        # para TODAS as vagas padrao da equipe, e quantidade de vagas por
        # (tipo, funcao) reaproveitando o mesmo motor de diff da planilha.
        if "vagas" in dados:
            confirmar_remocoes = dados.get("confirmar_remocoes") or []
            for composicao_id in confirmar_remocoes:
                composicao = next(
                    (c for c in equipe.composicoes if c.id == composicao_id), None
                )
                if composicao and composicao.membro:
                    session.delete(composicao.membro)
            if confirmar_remocoes:
                session.flush()
                session.refresh(equipe)

            setor = str(dados.get("setor", "")).strip() or None
            supervisor = str(dados.get("supervisor", "")).strip() or None
            coordenador = str(dados.get("coordenador", "")).strip() or None
            gerente = str(dados.get("gerente", "")).strip() or None

            por_tipo = {}
            for vaga in dados.get("vagas") or []:
                tipo = str(vaga.get("tipo", "")).strip().upper() or TIPO_EQUIPE_PADRAO
                funcao = str(vaga.get("funcao", "")).strip()
                quantidade = quantidade_do_formulario(vaga.get("quantidade"), funcao)
                if not funcao or quantidade < 0:
                    continue
                por_tipo.setdefault(tipo, {})[funcao] = quantidade

            funcoes = sorted({f for vagas in por_tipo.values() for f in vagas})
            if not por_tipo or not funcoes:
                return jsonify({"erro": "Informe ao menos uma vaga."}), 400

            responsaveis = responsaveis_por_tipo(
                dados.get("vagas"), (setor or "", supervisor or "", coordenador or "", gerente or "")
            )
            linhas = []
            for tipo, vagas_tipo in por_tipo.items():
                setor_tipo, supervisor_tipo, coordenador_tipo, gerente_tipo = responsaveis(tipo)
                linha = {
                    "BASE": equipe.BASE,
                    "PREFIXO": equipe.PREFIXO,
                    COLUNA_TIPO_EQUIPE: tipo,
                    COLUNA_SETOR: setor_tipo,
                    COLUNA_SUPERVISOR: supervisor_tipo,
                    COLUNA_COORDENADOR: coordenador_tipo,
                    COLUNA_GERENTE: gerente_tipo,
                    "AÇÃO": "editar",
                }
                for funcao in funcoes:
                    linha[funcao] = vagas_tipo.get(funcao, 0)
                linhas.append(linha)

            df = pd.DataFrame(linhas, columns=list(COLUNAS_FIXAS_PLANILHA) + funcoes)
            buffer = io.BytesIO()
            df.to_excel(buffer, index=False)
            buffer.seek(0)

            plano = analisar_planilha_equipes(buffer, session, da_tela=True)
            if plano["erros"]:
                return jsonify({
                    "erro": "Não foi possível aplicar as mudanças.",
                    "erros": plano["erros"],
                }), 400

            for item in plano["editar"]:
                if item["equipe_id"] == equipe.id:
                    aplicar_mudancas_equipe(session, equipe.id, item["mudancas"])

        session.commit()

        return jsonify({
            "sucesso": True,
            "liberados": liberados,
            "equipe": {
                "id": equipe.id, "base": equipe.BASE, "prefixo": equipe.PREFIXO,
                "extra": bool(equipe.EXTRA), "ativa": bool(equipe.ATIVA),
            },
        })
    except EntradaInvalida as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe uma equipe com essa base e prefixo."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] atualizar_equipe: {erro}")
        return jsonify({"erro": "Não foi possível atualizar a equipe."}), 500
    finally:
        session.close()


@app.route("/api/equipes/edicao-massa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def editar_equipes_em_massa():
    """Edita varias equipes existentes de uma vez, sem passar por planilha.

    Reaproveita o MESMO motor de diff da planilha de equipes
    (analisar_planilha_equipes + aplicar_mudancas_equipe): monta uma
    "planilha virtual" em memoria com uma linha por (equipe, tipo) de todas
    as equipes enviadas, e deixa o motor calcular o que precisa mudar —
    exatamente o que atualizar_equipe ja faz para uma equipe soh, aqui
    estendido para varias na mesma chamada/transacao.
    """
    dados = corpo_json()
    itens = (dados or {}).get("equipes") or []
    if not itens:
        return jsonify({"erro": "Nenhuma equipe informada."}), 400

    session = SessionLocal()
    try:
        equipes_ids = [item.get("equipe_id") for item in itens if item.get("equipe_id")]
        equipes_por_id = {
            equipe.id: equipe
            for equipe in session.query(Equipe)
            .options(joinedload(Equipe.composicoes).joinedload(ComposicaoEquipe.membro))
            .filter(Equipe.id.in_(equipes_ids))
            .all()
        }

        erros_previos = []
        linhas = []
        funcoes = set()

        for item in itens:
            equipe_id = item.get("equipe_id")
            equipe = equipes_por_id.get(equipe_id)
            rotulo_item = f"{item.get('prefixo', '')} / {item.get('base', '')}".strip(" /")

            if not equipe:
                erros_previos.append({
                    "linha": None,
                    "equipe": rotulo_item or f"equipe #{equipe_id}",
                    "erro": "Equipe não encontrada.",
                })
                continue

            base = str(item.get("base", "")).strip().upper()
            prefixo = str(item.get("prefixo", "")).strip()
            if not base or not prefixo:
                erros_previos.append({
                    "linha": None,
                    "equipe": rotulo_item or equipe.PREFIXO,
                    "erro": "Base e prefixo são obrigatórios.",
                })
                continue

            # libera as vagas confirmadas ANTES de montar a planilha virtual,
            # igual ao fluxo de edicao individual (atualizar_equipe) — assim o
            # motor de diff nunca precisa apagar uma vaga ocupada sem
            # confirmacao explicita do usuario.
            confirmar_remocoes = item.get("confirmar_remocoes") or []
            if confirmar_remocoes:
                for composicao_id in confirmar_remocoes:
                    composicao = next(
                        (c for c in equipe.composicoes if c.id == composicao_id), None
                    )
                    if composicao and composicao.membro:
                        session.delete(composicao.membro)
                session.flush()
                session.refresh(equipe)

            setor = str(item.get("setor", "")).strip()
            supervisor = str(item.get("supervisor", "")).strip()
            coordenador = str(item.get("coordenador", "")).strip()
            gerente = str(item.get("gerente", "")).strip()

            por_tipo = {}
            for vaga in item.get("vagas") or []:
                tipo = str(vaga.get("tipo", "")).strip().upper() or TIPO_EQUIPE_PADRAO
                funcao = str(vaga.get("funcao", "")).strip()
                try:
                    quantidade = quantidade_do_formulario(vaga.get("quantidade"), funcao)
                except EntradaInvalida as erro:
                    # diz em qual das equipes da grade esta o valor errado
                    raise EntradaInvalida(
                        f"{rotulo_item or equipe.PREFIXO}: {erro}"
                    ) from None
                if not funcao or quantidade < 0:
                    continue
                por_tipo.setdefault(tipo, {})[funcao] = quantidade
                funcoes.add(funcao)

            if not por_tipo:
                erros_previos.append({
                    "linha": None,
                    "equipe": rotulo_item or equipe.PREFIXO,
                    "erro": "Informe ao menos uma vaga.",
                })
                continue

            equipe.BASE = base
            equipe.PREFIXO = prefixo

            responsaveis = responsaveis_por_tipo(item.get("vagas"), (setor, supervisor, coordenador, gerente))
            for tipo, vagas_tipo in por_tipo.items():
                setor_tipo, supervisor_tipo, coordenador_tipo, gerente_tipo = responsaveis(tipo)
                linha = {
                    "BASE": base,
                    "PREFIXO": prefixo,
                    COLUNA_TIPO_EQUIPE: tipo,
                    COLUNA_SETOR: setor_tipo,
                    COLUNA_SUPERVISOR: supervisor_tipo,
                    COLUNA_COORDENADOR: coordenador_tipo,
                    COLUNA_GERENTE: gerente_tipo,
                    "AÇÃO": "editar",
                }
                for funcao, quantidade in vagas_tipo.items():
                    linha[funcao] = quantidade
                linhas.append(linha)

        if erros_previos:
            return jsonify({
                "erro": "Corrija os problemas antes de aplicar.",
                "erros": erros_previos,
            }), 400

        if not linhas:
            return jsonify({"erro": "Nenhuma alteração válida foi enviada."}), 400

        funcoes_ordenadas = sorted(funcoes, key=lambda f: (ordem_funcao(f), f))
        df = pd.DataFrame(linhas, columns=list(COLUNAS_FIXAS_PLANILHA) + funcoes_ordenadas)
        for funcao in funcoes_ordenadas:
            df[funcao] = df[funcao].fillna(0)

        buffer = io.BytesIO()
        df.to_excel(buffer, index=False)
        buffer.seek(0)

        plano = analisar_planilha_equipes(buffer, session, da_tela=True)
        if plano["erros"]:
            return jsonify({
                "erro": "Não foi possível aplicar as mudanças.",
                "erros": plano["erros"],
            }), 400

        for item_plano in plano["editar"]:
            aplicar_mudancas_equipe(session, item_plano["equipe_id"], item_plano["mudancas"])

        session.commit()

        return jsonify({
            "sucesso": True,
            "equipes_editadas": len(plano["editar"]),
        })
    except EntradaInvalida as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe uma equipe com essa base e prefixo."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] editar_equipes_em_massa: {erro}")
        return jsonify({"erro": "Não foi possível aplicar as edições em massa."}), 500
    finally:
        session.close()


@app.route("/api/membros", methods=["DELETE"])
@exige_permissao(auth.ALOCAR)
def remover_todas_alocacoes():
    """Libera todas as vagas do sistema de uma vez. As vagas continuam
    cadastradas: some so o vinculo com o colaborador.

    So o nivel que ignora vinculos (ADMINISTRADOR) pode: e uma acao sem escopo
    de base/tipo, entao um supervisor restrito nao pode disparar por aqui."""
    if not (auth.usuario_logado() or {}).get("ignora_vinculos"):
        return jsonify({
            "erro": "Apenas o Administrador pode remover todas as alocações de uma vez."
        }), 403

    session = SessionLocal()
    try:
        total = session.query(MembroEquipe).delete()
        session.commit()

        return jsonify({
            "sucesso": True,
            "removidos": total,
            "mensagem": f"{total} alocação(ões) removida(s).",
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_todas_alocacoes: {erro}")
        return jsonify({"erro": "Não foi possível remover as alocações."}), 500
    finally:
        session.close()


@app.route("/api/equipes/<int:equipe_id>/membros", methods=["DELETE"])
@exige_permissao(auth.REMOVER_ALOCACAO)
def remover_membros_equipe(equipe_id):
    session = SessionLocal()
    try:
        equipe = session.query(Equipe).filter(Equipe.id == equipe_id).first()
        if not equipe:
            return jsonify({"erro": "Equipe não encontrada."}), 404

        usuario = auth.usuario_logado()
        membros = [
            composicao.membro
            for composicao in equipe.composicoes
            if composicao.membro
            and auth.pode_realizar_operacao(
                usuario, auth.OPERACAO_REMOVER, equipe.BASE,
                tipo_equipe_da_vaga(composicao),
                equipe_id=equipe.id, setor=composicao.SETOR,
            )
        ]

        if not membros and any(composicao.membro for composicao in equipe.composicoes):
            return jsonify({"erro": "Seu acesso não cobre esta equipe."}), 403

        for membro in membros:
            session.delete(membro)

        session.commit()

        return jsonify({
            "sucesso": True,
            "removidos": len(membros),
            "mensagem": f"{len(membros)} colaborador(es) removido(s) da equipe.",
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_membros_equipe: {erro}")
        return jsonify({"erro": "Não foi possível remover os colaboradores da equipe."}), 500
    finally:
        session.close()


@app.route("/api/equipes/<int:equipe_id>", methods=["DELETE"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def remover_equipe(equipe_id):
    session = SessionLocal()
    try:
        equipe = session.query(Equipe).filter(Equipe.id == equipe_id).first()
        if not equipe:
            return jsonify({"erro": "Equipe não encontrada."}), 404

        if any(composicao.membro for composicao in equipe.composicoes):
            return jsonify({"erro": "Não é possível excluir uma equipe com colaboradores alocados."}), 400

        session.delete(equipe)
        session.commit()

        return jsonify({"sucesso": True, "mensagem": "Equipe removida com sucesso."})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_equipe: {erro}")
        return jsonify({"erro": "Não foi possível remover a equipe."}), 500
    finally:
        session.close()



# ============================================================
# API - PLANILHA DE EQUIPES (EXPORTAR / IMPORTAR)
# ============================================================

COLUNA_TIPO_EQUIPE = "TIPO EQUIPE"
COLUNA_SETOR = "SETOR"
COLUNA_SUPERVISOR = "SUPERVISOR"
COLUNA_COORDENADOR = "COORDENADOR"
COLUNA_GERENTE = "GERENTE"
COLUNAS_FIXAS_PLANILHA = (
    "BASE",
    "PREFIXO",
    COLUNA_TIPO_EQUIPE,
    COLUNA_SETOR,
    COLUNA_SUPERVISOR,
    COLUNA_COORDENADOR,
    COLUNA_GERENTE,
    "AÇÃO",
)
COLUNAS_OBRIGATORIAS_PLANILHA = ("BASE", "PREFIXO", "AÇÃO")
ACOES_PLANILHA = ("criar", "editar", "excluir")

TIPO_EQUIPE_PADRAO = auth.TIPO_EQUIPE_PADRAO
tipo_equipe_da_vaga = auth.tipo_equipe_da_vaga

# Origem de uma vaga (ComposicaoEquipe.ORIGEM). PADRAO/None e a maioria das
# vagas, geridas pela planilha de equipes. EXTRA e o Folguista Extra: uma
# vaga criada a parte, que nao entra na contagem de vagas padrao da equipe.
ORIGEM_PADRAO = "PADRAO"
ORIGEM_EXTRA = "EXTRA"

# Setores de negocio disponiveis para filtro/cadastro (item novo, reaproveita
# ComposicaoEquipe.SETOR, mas com valores fixos em vez de texto livre).
SETORES_NEGOCIO = ("GSTC", "GOMAN")


def eh_folguista(prefixo):
    """Folguista continua sendo indicado pelo prefixo, nao pelo tipo."""
    return normalizar(prefixo) == "FOLGUISTA"


def eh_extra(composicao):
    """Vaga de Folguista Extra: nao conta como vaga padrao da equipe."""
    return normalizar(getattr(composicao, "ORIGEM", None) or "") == ORIGEM_EXTRA


def tipos_da_equipe(equipe):
    tipos = {tipo_equipe_da_vaga(c) for c in (equipe.composicoes or [])}
    return sorted(tipos) if tipos else [TIPO_EQUIPE_PADRAO]


def tipos_e_setores_da_equipe(equipe):
    """Pares (tipo, setor) de cada vaga, para auth.equipe_visivel: o SETOR e
    por vaga, entao nao da pra checar so com a lista de tipos_da_equipe."""
    composicoes = equipe.composicoes or []
    if not composicoes:
        return [(TIPO_EQUIPE_PADRAO, None)]
    return [
        (tipo_equipe_da_vaga(c), (c.SETOR or "").strip() or None)
        for c in composicoes
    ]


def vaga_no_escopo(usuario, equipe, composicao):
    """Diz se ESTA vaga (nao a equipe inteira) bate com o vinculo do usuario.

    auth.equipe_visivel libera a equipe INTEIRA quando PELO MENOS UMA vaga
    bate — pensado pro Folguista, que mistura disciplinas e setores numa
    unica equipe (ver o docstring de equipe_visivel). Mas isso nao filtra
    o que aparece DENTRO da equipe: sem esta funcao, um usuario vinculado
    so a SETOR=GSTC que enxerga o Folguista por causa de uma vaga GSTC
    tambem via as vagas GOMAN da mesma equipe Folguista — confirmado com
    dado real (toda equipe Folguista hoje mistura GOMAN e GSTC).

    Use isto para filtrar quais vagas de uma equipe JA visivel entram numa
    listagem/resumo/exportacao — nao para decidir se a equipe aparece
    (isso continua com auth.equipe_visivel).
    """
    if (usuario or {}).get("le_tudo"):
        return True

    return auth.pode_atuar_na_base_e_tipo(
        usuario,
        equipe.BASE,
        tipo_equipe_da_vaga(composicao),
        setor=composicao.SETOR,
        equipe_id=equipe.id,
    )


def vaga_extra_no_escopo_de_escrita(usuario, equipe, composicao):
    """Escopo para ALTERAR (excluir a vaga extra ou tirar o ocupante dela) —
    diferente de vaga_no_escopo, que é para LER. O perfil Indireto lê tudo,
    mas nunca altera a operação."""
    if (usuario or {}).get("le_tudo"):
        return False
    return auth.pode_atuar_na_base_e_tipo(
        usuario,
        equipe.BASE,
        tipo_equipe_da_vaga(composicao),
        setor=composicao.SETOR,
        equipe_id=equipe.id,
    )


def setores_da_equipe(equipe):
    """Setores presentes nas vagas. Como o setor e por disciplina, uma equipe
    com vagas de construcao e de poda pode responder a dois setores."""
    setores = {
        str(c.SETOR).strip()
        for c in (equipe.composicoes or [])
        if c.SETOR and str(c.SETOR).strip()
    }
    return sorted(setores)


def montar_planilha_equipes(session):
    equipes = (
        session.query(Equipe)
        .options(joinedload(Equipe.composicoes))
        .order_by(Equipe.BASE, Equipe.PREFIXO)
        .all()
    )

    funcoes = sorted(
        {
            funcao_da_vaga(c.FUNÇÃO_ER)
            for e in equipes
            for c in (e.composicoes or [])
            if c.FUNÇÃO_ER
        },
        key=lambda f: (ordem_funcao(f), f),
    )

    linhas = []
    hierarquia_planilha = mapa_hierarquia_usuarios(session)
    for equipe in equipes:
        # uma linha por disciplina: a equipe Folguista pode ter vagas de
        # construcao e de poda ao mesmo tempo, e cada uma vira uma linha.
        # SETOR/SUPERVISOR/COORDENADOR sao por disciplina tambem, entao
        # basta pegar de uma vaga qualquer do grupo (sao gravados iguais
        # em todas as vagas daquela disciplina).
        por_tipo = {}
        metadados_por_tipo = {}
        for composicao in (equipe.composicoes or []):
            if eh_extra(composicao):
                continue
            tipo = tipo_equipe_da_vaga(composicao)
            funcao = funcao_da_vaga(composicao.FUNÇÃO_ER)
            por_tipo.setdefault(tipo, {})
            por_tipo[tipo][funcao] = por_tipo[tipo].get(funcao, 0) + 1
            metadados_por_tipo.setdefault(tipo, {
                "setor": composicao.SETOR or "",
                "supervisor": composicao.SUPERVISOR or "",
                "coordenador": composicao.COORDENADOR or "",
                "gerente": gerente_da_vaga(composicao, hierarquia_planilha),
            })

        for tipo in sorted(por_tipo):
            metadados = metadados_por_tipo.get(tipo, {})
            linha = {
                "BASE": equipe.BASE,
                "PREFIXO": equipe.PREFIXO,
                COLUNA_TIPO_EQUIPE: tipo,
                COLUNA_SETOR: metadados.get("setor", ""),
                COLUNA_SUPERVISOR: metadados.get("supervisor", ""),
                COLUNA_COORDENADOR: metadados.get("coordenador", ""),
                COLUNA_GERENTE: metadados.get("gerente", ""),
                "AÇÃO": "editar",
            }
            for funcao in funcoes:
                linha[funcao] = por_tipo[tipo].get(funcao, 0)
            linhas.append(linha)

    return pd.DataFrame(linhas, columns=list(COLUNAS_FIXAS_PLANILHA) + funcoes)


def bases_visiveis_do_usuario(session, usuario):
    """Códigos das bases das equipes que a conta enxerga, ou None quando ela
    enxerga todas (Administrador e perfil Indireto). É o escopo dos "não
    alocados" no Resumo: quem está sem vaga é visto pela base do cadastro."""
    if not usuario or usuario.get("ignora_vinculos") or usuario.get("le_tudo"):
        return None
    codigos = set()
    for equipe in (
        session.query(Equipe)
        .options(joinedload(Equipe.composicoes))
        .all()
    ):
        if auth.equipe_visivel(
            usuario, equipe.BASE, tipos_e_setores_da_equipe(equipe), equipe_id=equipe.id
        ):
            codigos.add(DE_PARA_BASES.get(normalizar(equipe.BASE or ""), equipe.BASE))
    return codigos


def justificativa_visivel(colaborador):
    """A justificativa do afastamento, só para quem pode ver o motivo."""
    if not auth.pode_ver_motivo_fora_de_operacao(auth.usuario_logado()):
        return ""
    return colaborador.JUSTIFICATIVA_AFASTAMENTO or ""


def dados_afastamento(colaborador):
    """Quem marcou o afastamento e quando, no formato das tabelas. Quem não
    pode ver o motivo (ver auth.pode_ver_motivo_fora_de_operacao) recebe só os
    campos vazios: sabe que a pessoa está fora de operação (o campo
    "afastado"), sem justificativa, data, tipo nem quem registrou."""
    if not auth.pode_ver_motivo_fora_de_operacao(auth.usuario_logado()):
        return {
            "afastado_por": "",
            "afastado_em": "",
            "desligado": False,
            "data_desligamento": "",
        }
    return {
        "afastado_por": colaborador.AFASTADO_POR or "",
        "afastado_em": (
            colaborador.AFASTADO_EM.isoformat() if colaborador.AFASTADO_EM else ""
        ),
        # fora de operacao por desligamento (AFASTADO tambem fica True)
        "desligado": colaborador.DATA_DESLIGAMENTO is not None,
        "data_desligamento": (
            colaborador.DATA_DESLIGAMENTO.isoformat() if colaborador.DATA_DESLIGAMENTO else ""
        ),
    }


def dados_observacao(colaborador):
    """Observação livre do colaborador, quem escreveu e quando."""
    if not auth.pode_ver_observacao(auth.usuario_logado()):
        return {"observacao": "", "observacao_por": "", "observacao_em": ""}
    return {
        "observacao": colaborador.OBSERVACAO or "",
        "observacao_por": colaborador.OBSERVACAO_POR or "",
        "observacao_em": (
            colaborador.OBSERVACAO_EM.isoformat() if colaborador.OBSERVACAO_EM else ""
        ),
    }


def dados_tipo_funcao(colaborador):
    """Quem trocou DIRETO/INDIRETO na tela e quando, no formato das tabelas."""
    return {
        "tipo_funcao_alterado_por": colaborador.TIPO_FUNÇÃO_ALTERADO_POR or "",
        "tipo_funcao_alterado_em": (
            colaborador.TIPO_FUNÇÃO_ALTERADO_EM.isoformat()
            if colaborador.TIPO_FUNÇÃO_ALTERADO_EM else ""
        ),
    }


class EntradaInvalida(ValueError):
    """Valor digitado/enviado que nao da para usar. A mensagem vai para a
    tela como esta (400), apontando o campo — em vez de cair no except
    generico da rota e virar um 500 "Não foi possível..."."""


def quantidade_da_celula(valor):
    """Quantidade de vagas vinda da planilha ou da tela. Vazio conta como 0.

    Recusa o que nao for inteiro (ValueError): antes, int(float("2.5"))
    virava 2 em silencio. Aceita virgula decimal ("2,0") porque e assim que
    o Excel em portugues escreve.
    """
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return 0
    if isinstance(valor, bool):
        raise ValueError("booleano não é quantidade")
    texto = str(valor).strip().replace(",", ".")
    if not texto or texto.lower() == "nan":
        return 0
    numero = float(texto)
    if not numero.is_integer():
        raise ValueError(f"{valor} não é inteiro")
    return int(numero)


def quantidade_do_formulario(valor, funcao):
    """quantidade_da_celula para o corpo JSON das telas: erro vira
    EntradaInvalida com o nome da funcao, para a mensagem dizer qual campo."""
    try:
        return quantidade_da_celula(valor)
    except (TypeError, ValueError):
        raise EntradaInvalida(
            f"Quantidade inválida para {funcao or 'a vaga'}: '{valor}'. "
            "Use um número inteiro (0, 1, 2...)."
        ) from None


def texto_da_celula(valor):
    texto = str(valor or "").strip()
    return "" if texto.lower() == "nan" else texto


def texto_ou_none(valor):
    texto = texto_da_celula(valor)
    return texto or None


def chapa_da_celula(valor):
    """Igual a texto_da_celula, mas tira o ".0" que o Excel/pandas acrescenta
    quando a coluna e lida como numero em vez de texto (mesma regra usada em
    normalizar_linha_colaborador, database/importacao/importar_colaboradores.py)."""
    chapa = texto_da_celula(valor)
    if chapa.endswith(".0"):
        chapa = chapa[:-2]
    return chapa


def aplicar_mudancas_equipe(session, equipe_id, mudancas):
    """Aplica a lista de 'mudancas' que analisar_planilha_equipes calcula para
    uma equipe (plano['editar'][i]['mudancas']). Reaproveitada tanto pela
    aplicacao da planilha quanto pela edicao individual de equipe."""
    for mudanca in mudancas:
        if "adicionar" in mudanca:
            for _ in range(mudanca["adicionar"]):
                session.add(ComposicaoEquipe(
                    equipe_id=equipe_id,
                    FUNÇÃO_ER=funcao_da_vaga(mudanca["funcao"]),
                    ESTRUTURA=mudanca["tipo"],
                    SETOR=mudanca.get("setor"),
                    SUPERVISOR=mudanca.get("supervisor"),
                    COORDENADOR=mudanca.get("coordenador"),
                    GERENTE=mudanca.get("gerente"),
                ))
            continue

        for composicao_id in mudanca["ids"]:
            composicao = (
                session.query(ComposicaoEquipe)
                .filter(ComposicaoEquipe.id == composicao_id)
                .first()
            )
            if not composicao:
                continue

            if "retipar" in mudanca:
                # troca so a disciplina da vaga: id e colaborador ficam,
                # entao retipar uma vaga ocupada e seguro
                composicao.ESTRUTURA = mudanca["para"]
                composicao.SETOR = mudanca.get("setor")
                composicao.SUPERVISOR = mudanca.get("supervisor")
                composicao.COORDENADOR = mudanca.get("coordenador")
                composicao.GERENTE = mudanca.get("gerente")
            elif "atualizar_metadados" in mudanca:
                composicao.SETOR = mudanca.get("setor")
                composicao.SUPERVISOR = mudanca.get("supervisor")
                composicao.COORDENADOR = mudanca.get("coordenador")
                if "gerente" in mudanca:
                    composicao.GERENTE = mudanca["gerente"]
            elif not composicao.membro:
                session.delete(composicao)


def analisar_planilha_equipes(arquivo, session, da_tela=False):
    """Le a planilha e devolve o plano de mudancas, sem gravar nada.

    A unidade de analise e a EQUIPE inteira, nao a linha: todas as linhas de um
    mesmo BASE+PREFIXO descrevem juntas como aquela equipe deve ficar. E o que
    permite trocar o TIPO EQUIPE de uma equipe existente e o sistema entender
    como reclassificacao, em vez de acrescentar uma disciplina nova e deixar as
    vagas antigas orfas.
    """
    hierarquia = None
    try:
        df = pd.read_excel(arquivo)
    except Exception as erro:
        raise ValueError(f"Não foi possível ler a planilha: {erro}")

    colunas = {str(c).strip(): c for c in df.columns}
    faltando = [c for c in COLUNAS_OBRIGATORIAS_PLANILHA if c not in colunas]
    if faltando:
        raise ValueError(f"A planilha precisa das colunas {', '.join(faltando)}.")

    # cada coluna de funcao vira o nome canonico (funcao_da_vaga): uma planilha
    # antiga com "Eletricista" cai na mesma funcao que "ELETRICISTA". Duas
    # colunas que viram a mesma funcao sao erro — somar sem avisar esconderia
    # quantidade digitada em dobro.
    colunas_funcao = []
    coluna_original_da_funcao = {}
    for nome in colunas:
        if nome in COLUNAS_FIXAS_PLANILHA:
            continue
        funcao = funcao_da_vaga(nome)
        if funcao in coluna_original_da_funcao:
            raise ValueError(
                f"As colunas '{coluna_original_da_funcao[funcao]}' e '{nome}' são "
                f"a mesma função ({funcao}). Junte as quantidades numa coluna só."
            )
        coluna_original_da_funcao[funcao] = nome
        colunas_funcao.append(funcao)
    if not colunas_funcao:
        raise ValueError("A planilha precisa de ao menos uma coluna de função.")

    equipes_existentes = {
        (normalizar(e.BASE), normalizar(e.PREFIXO)): e
        for e in session.query(Equipe)
        .options(joinedload(Equipe.composicoes).joinedload(ComposicaoEquipe.membro))
        .all()
    }

    plano = {"criar": [], "editar": [], "excluir": [], "erros": [], "ignoradas": 0}

    def registrar_erro(numero, rotulo, mensagem):
        plano["erros"].append({"linha": numero, "equipe": rotulo, "erro": mensagem})

    # ---------- 1. le as linhas e agrupa por equipe ----------

    equipes_do_arquivo = {}
    vistas = set()

    for indice, linha in df.iterrows():
        numero = int(indice) + 2  # +1 do cabecalho, +1 porque o Excel comeca em 1

        base = texto_da_celula(linha[colunas["BASE"]]).upper()
        prefixo = texto_da_celula(linha[colunas["PREFIXO"]])
        acao = texto_da_celula(linha[colunas["AÇÃO"]]).lower()
        tipo = (
            texto_da_celula(linha[colunas[COLUNA_TIPO_EQUIPE]]).upper()
            if COLUNA_TIPO_EQUIPE in colunas
            else ""
        ) or TIPO_EQUIPE_PADRAO
        setor = texto_ou_none(linha[colunas[COLUNA_SETOR]]) if COLUNA_SETOR in colunas else None
        supervisor = (
            texto_ou_none(linha[colunas[COLUNA_SUPERVISOR]]) if COLUNA_SUPERVISOR in colunas else None
        )
        coordenador = (
            texto_ou_none(linha[colunas[COLUNA_COORDENADOR]]) if COLUNA_COORDENADOR in colunas else None
        )
        gerente = (
            texto_ou_none(linha[colunas[COLUNA_GERENTE]]) if COLUNA_GERENTE in colunas else None
        )

        if not base and not prefixo and not acao:
            continue

        rotulo = f"{prefixo or '(sem prefixo)'} / {base or '(sem base)'} · {tipo}"

        if not acao:
            plano["ignoradas"] += 1
            continue

        if acao not in ACOES_PLANILHA:
            registrar_erro(numero, rotulo, f"Ação '{acao}' não existe. Use criar, editar ou excluir.")
            continue
        if not base:
            registrar_erro(numero, rotulo, "Base não informada.")
            continue
        if not prefixo:
            registrar_erro(numero, rotulo, "Prefixo não informado.")
            continue

        chave_linha = (normalizar(base), normalizar(prefixo), normalizar(tipo))
        if chave_linha in vistas:
            registrar_erro(numero, rotulo, f"A equipe já aparece na planilha com o tipo {tipo}.")
            continue
        vistas.add(chave_linha)

        alvos = {}
        celula_invalida = None
        for nome in colunas_funcao:
            coluna = coluna_original_da_funcao[nome]
            bruto = linha[colunas[coluna]]
            try:
                alvos[nome] = quantidade_da_celula(bruto)
            except (TypeError, ValueError):
                # a mensagem cita a coluna como esta no arquivo
                celula_invalida = (coluna, bruto)
                break
        if celula_invalida:
            nome, bruto = celula_invalida
            registrar_erro(
                numero,
                rotulo,
                f"Quantidade inválida na coluna {nome}: '{bruto}'. "
                "Use um número inteiro (0, 1, 2...).",
            )
            continue

        if any(q < 0 for q in alvos.values()):
            registrar_erro(numero, rotulo, "As quantidades não podem ser negativas.")
            continue

        chave_equipe = (normalizar(base), normalizar(prefixo))
        grupo = equipes_do_arquivo.setdefault(chave_equipe, {
            "base": base,
            "prefixo": prefixo,
            "equipe": equipes_existentes.get(chave_equipe),
            "linhas": [],
        })
        grupo["linhas"].append({
            "numero": numero,
            "rotulo": rotulo,
            "tipo": tipo,
            "acao": acao,
            "alvos": {f: q for f, q in alvos.items()},
            "setor": setor,
            "supervisor": supervisor,
            "coordenador": coordenador,
            "gerente": gerente,
            # planilha antiga, sem a coluna GERENTE: o gerente gravado fica
            "tem_gerente": COLUNA_GERENTE in colunas,
        })

    # ---------- 2. resolve equipe por equipe ----------

    for dados in equipes_do_arquivo.values():
        equipe = dados["equipe"]
        linhas = dados["linhas"]
        primeira = linhas[0]

        exclusoes = [l for l in linhas if l["acao"] == "excluir"]
        mantidas = [l for l in linhas if l["acao"] != "excluir"]

        # --- exclusoes: apagam as vagas daquela disciplina ---
        for l in exclusoes:
            if not equipe:
                registrar_erro(l["numero"], l["rotulo"], "Equipe não encontrada.")
                continue
            alvo = [
                c for c in equipe.composicoes
                if tipo_equipe_da_vaga(c) == l["tipo"] and not eh_extra(c)
            ]
            if not alvo:
                registrar_erro(l["numero"], l["rotulo"], f"A equipe não tem vagas de {l['tipo']}.")
                continue
            ocupadas = sum(1 for c in alvo if c.membro)
            if ocupadas:
                registrar_erro(
                    l["numero"], l["rotulo"],
                    f"Há {ocupadas} colaborador(es) alocado(s) nas vagas de {l['tipo']}. "
                    "Remova antes de excluir."
                )
                continue
            restantes = [
                c for c in equipe.composicoes
                if tipo_equipe_da_vaga(c) != l["tipo"]
            ]
            plano["excluir"].append({
                "linha": l["numero"],
                "equipe": l["rotulo"],
                "equipe_id": equipe.id,
                "tipo": l["tipo"],
                "vagas": len(alvo),
                "apaga_equipe": not restantes and not mantidas,
            })

        if not mantidas:
            continue

        # --- composicao desejada, somando todas as linhas da equipe ---
        desejado = {}
        for l in mantidas:
            for funcao, qtd in l["alvos"].items():
                if qtd:
                    desejado[(l["tipo"], funcao)] = desejado.get((l["tipo"], funcao), 0) + qtd

        # equipe nova: tudo e criacao, sem nada para comparar
        if not equipe:
            if not desejado:
                registrar_erro(primeira["numero"], primeira["rotulo"], "Informe ao menos uma vaga.")
                continue
            for l in mantidas:
                vagas = {f: q for f, q in l["alvos"].items() if q}
                if not vagas:
                    continue
                plano["criar"].append({
                    "linha": l["numero"],
                    "base": dados["base"],
                    "prefixo": dados["prefixo"],
                    "tipo": l["tipo"],
                    "equipe": l["rotulo"],
                    "equipe_id": None,
                    "vagas": vagas,
                    "total": sum(vagas.values()),
                    "era_edicao": l["acao"] == "editar",
                    "equipe_nova": True,
                    "setor": l["setor"],
                    "supervisor": l["supervisor"],
                    "coordenador": l["coordenador"],
                    "gerente": l["gerente"],
                })
            continue

        # --- composicao atual da equipe, por (disciplina, funcao) ---
        # vagas EXTRA (Folguista Extra) ficam fora: nao sao geridas pela planilha.
        atual = {}
        for composicao in equipe.composicoes:
            if eh_extra(composicao):
                continue
            chave = (tipo_equipe_da_vaga(composicao), funcao_da_vaga(composicao.FUNÇÃO_ER))
            atual.setdefault(chave, []).append(composicao)

        # disciplinas que sumiram do arquivo viram alvo 0: e assim que trocar o
        # TIPO EQUIPE de uma equipe reclassifica, em vez de duplicar as vagas.
        tipos_no_arquivo = {l["tipo"] for l in mantidas}
        tipos_excluidos = {l["tipo"] for l in exclusoes}
        for (tipo_atual, funcao) in atual:
            if tipo_atual in tipos_no_arquivo or tipo_atual in tipos_excluidos:
                continue
            desejado.setdefault((tipo_atual, funcao), 0)

        # funcoes que a planilha nao trouxe como coluna ficam de fora do calculo
        funcoes_do_arquivo = set(colunas_funcao)

        # SETOR/SUPERVISOR/COORDENADOR desejados por disciplina, para anexar
        # nas vagas criadas/retipadas e para detectar troca de responsavel
        # sem mudanca de quantidade
        def gerente_gravado(tipo):
            for (tipo_atual, _funcao), vagas_atuais in atual.items():
                if tipo_atual == tipo:
                    for vaga_atual in vagas_atuais:
                        if (vaga_atual.GERENTE or "").strip():
                            return vaga_atual.GERENTE
            return None

        # A planilha baixada traz o gerente que a tela mostra, inclusive o que
        # vem só da hierarquia. Célula igual a ele não foi editada: cada vaga
        # fica como está (gravar o nome o congelaria na vaga).
        gerente_intocado = set()
        for l in mantidas:
            if not l.get("tem_gerente"):
                gerente_intocado.add(l["tipo"])
                continue
            if da_tela:
                continue
            vaga = next(
                (c for c in equipe.composicoes
                 if not eh_extra(c) and tipo_equipe_da_vaga(c) == l["tipo"]),
                None,
            )
            if vaga is None:
                continue
            if hierarquia is None:
                hierarquia = mapa_hierarquia_usuarios(session)
            if (l["gerente"] or "") == gerente_da_vaga(vaga, hierarquia):
                gerente_intocado.add(l["tipo"])

        metadados_por_tipo = {
            l["tipo"]: {
                "setor": l["setor"], "supervisor": l["supervisor"], "coordenador": l["coordenador"],
                "gerente": gerente_gravado(l["tipo"]) if l["tipo"] in gerente_intocado else l["gerente"],
            }
            for l in mantidas
        }

        faltam = {}     # (tipo, funcao) -> quantidade a acrescentar
        sobram = {}     # (tipo, funcao) -> [composicoes livres a remover]
        atualizacoes_metadado = []  # vagas que ficam e trocaram de responsavel

        for chave in sorted(set(list(desejado.keys()) + list(atual.keys()))):
            tipo_chave, funcao = chave
            if funcao not in funcoes_do_arquivo:
                continue

            alvo = desejado.get(chave, 0)
            existentes = atual.get(chave, [])
            diferenca = alvo - len(existentes)

            if diferenca > 0:
                faltam[chave] = diferenca
            elif diferenca < 0:
                # ocupadas primeiro: retipar uma vaga ocupada e inofensivo (ela
                # mantem id e colaborador, so muda de disciplina), entao elas sao
                # as primeiras candidatas a reclassificacao. O que sobrar depois
                # e o que sera apagado de fato, e ai as livres vem antes.
                sobram[chave] = sorted(
                    existentes,
                    key=lambda c: (c.membro is None, -c.id),
                )[: -diferenca]

            # O responsavel vale para toda vaga que CONTINUA nesta disciplina,
            # tenha a quantidade mudado ou nao. Antes isso so era avaliado quando
            # a quantidade ficava igual, entao mudar responsavel e quantidade na
            # mesma linha deixava as vagas antigas com o responsavel velho.
            # As que saem ficam de fora: ou serao apagadas, ou serao retipadas e
            # recebem o responsavel da disciplina de destino.
            saindo = {c.id for c in sobram.get(chave, [])}
            permanecem = [c for c in existentes if c.id not in saindo]

            if permanecem and tipo_chave in metadados_por_tipo:
                desejados = dict(metadados_por_tipo[tipo_chave])
                if tipo_chave in gerente_intocado:
                    del desejados["gerente"]
                precisa = any(
                    (c.SETOR or None) != desejados["setor"]
                    or (c.SUPERVISOR or None) != desejados["supervisor"]
                    or (c.COORDENADOR or None) != desejados["coordenador"]
                    or ("gerente" in desejados and (c.GERENTE or None) != desejados["gerente"])
                    for c in permanecem
                )
                if precisa:
                    atualizacoes_metadado.append({
                        "funcao": funcao,
                        "atualizar_metadados": len(permanecem),
                        "tipo": tipo_chave,
                        "ids": [c.id for c in permanecem],
                        **desejados,
                    })

        # --- casa sobra com falta na MESMA funcao: isso e trocar o tipo da vaga ---
        mudancas = []
        for (tipo_falta, funcao), quantidade in list(faltam.items()):
            for (tipo_sobra, funcao_sobra), livres in list(sobram.items()):
                if funcao_sobra != funcao or not livres or not quantidade:
                    continue
                movidas = min(quantidade, len(livres))
                ids = [c.id for c in livres[:movidas]]
                mudancas.append({
                    "funcao": funcao,
                    "retipar": movidas,
                    "de": tipo_sobra,
                    "para": tipo_falta,
                    "ids": ids,
                    **metadados_por_tipo.get(
                        tipo_falta, {"setor": None, "supervisor": None, "coordenador": None, "gerente": None}
                    ),
                })
                del livres[:movidas]
                quantidade -= movidas
                if not livres:
                    del sobram[(tipo_sobra, funcao_sobra)]
            if quantidade:
                faltam[(tipo_falta, funcao)] = quantidade
            else:
                del faltam[(tipo_falta, funcao)]

        for (tipo_chave, funcao), quantidade in faltam.items():
            mudancas.append({
                "funcao": funcao,
                "adicionar": quantidade,
                "tipo": tipo_chave,
                **metadados_por_tipo.get(
                    tipo_chave, {"setor": None, "supervisor": None, "coordenador": None, "gerente": None}
                ),
            })

        ocupadas_a_apagar = [
            (tipo_chave, funcao, c)
            for (tipo_chave, funcao), restantes in sobram.items()
            for c in restantes
            if c.membro
        ]
        if ocupadas_a_apagar:
            tipo_chave, funcao, _ = ocupadas_a_apagar[0]
            registrar_erro(
                primeira["numero"], primeira["rotulo"],
                f"Sobra {len(ocupadas_a_apagar)} vaga(s) ocupada(s) de {funcao} "
                f"em {tipo_chave} para apagar. Remova os colaboradores antes."
            )
            continue

        for (tipo_chave, funcao), restantes in sobram.items():
            if restantes:
                mudancas.append({
                    "funcao": funcao,
                    "remover": len(restantes),
                    "tipo": tipo_chave,
                    "ids": [c.id for c in restantes],
                })

        mudancas.extend(atualizacoes_metadado)

        if not mudancas:
            plano["ignoradas"] += len(mantidas)
            continue

        def descrever(m):
            if "retipar" in m:
                return f"{m['retipar']} {m['funcao']}: {m['de']} → {m['para']}"
            if "adicionar" in m:
                return f"+{m['adicionar']} {m['funcao']} ({m['tipo']})"
            if "atualizar_metadados" in m:
                return f"atualiza responsável de {m['funcao']} ({m['tipo']})"
            return f"-{m['remover']} {m['funcao']} ({m['tipo']})"

        plano["editar"].append({
            "linha": primeira["numero"],
            "equipe": f"{dados['prefixo']} / {dados['base']}",
            "equipe_id": equipe.id,
            "mudancas": mudancas,
            "resumo": ", ".join(descrever(m) for m in mudancas),
        })

    return plano


@app.route("/api/equipes/planilha", methods=["GET"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def baixar_planilha_equipes():
    session = SessionLocal()
    try:
        df = montar_planilha_equipes(session)

        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Equipes")
            planilhas_estilo.estilizar_aba(
                writer.sheets["Equipes"],
                editaveis=list(df.columns),
                validacoes={"AÇÃO": list(ACOES_PLANILHA)},
                largura_minima=10,
            )
            planilhas_estilo.adicionar_instrucoes(
                writer.book,
                "Planilha de equipes e vagas",
                [
                    ("Para que serve", "Criar, editar ou excluir equipes e a quantidade de vagas de cada função, de uma vez. Uma linha por equipe e disciplina (TIPO EQUIPE)."),
                    ("AÇÃO", "criar = equipe nova · editar = muda uma equipe que já existe · excluir = apaga a equipe. As linhas já vêm com \"editar\": se nada mudar nelas, são ignoradas. Linha com AÇÃO em branco também é ignorada."),
                    ("BASE e PREFIXO", "Identificam a equipe. Para editar ou excluir, mantenha exatamente como vieram no arquivo."),
                    ("TIPO EQUIPE", "A disciplina da linha (CONSTRUÇÃO, PODA...). A mesma equipe pode ter várias linhas, uma por disciplina; cada linha só pode aparecer uma vez."),
                    ("SETOR, SUPERVISOR, COORDENADOR, GERENTE", "Responsáveis daquela disciplina na equipe. Valem para todas as vagas dela. GERENTE: nome do gerente (conta de nível Gerente); em branco, vale o gerente da hierarquia do coordenador."),
                    ("Colunas de função", "Cada coluna depois de AÇÃO é uma função (ELETRICISTA, ENCARREGADO...) com a QUANTIDADE de vagas, em número inteiro. Para uma função nova, acrescente uma coluna com o nome dela em maiúsculas."),
                    ("Vagas ocupadas", "Diminuir a quantidade nunca apaga uma vaga que tem alguém alocado: a prévia avisa e pede para liberar antes."),
                    ("Antes de aplicar", "Envie o arquivo na tela de Vagas: o sistema mostra uma prévia do que muda e só grava quando você confirmar."),
                ],
            )

        buffer.seek(0)
        return send_file(
            buffer,
            mimetype=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
            as_attachment=True,
            download_name="equipes.xlsx",
        )
    except Exception as erro:
        print(f"[ERRO] baixar_planilha_equipes: {erro}")
        return jsonify({"erro": "Não foi possível gerar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/equipes/planilha/previa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def prever_planilha_equipes():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        return jsonify(analisar_planilha_equipes(arquivo, session))
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        print(f"[ERRO] prever_planilha_equipes: {erro}")
        return jsonify({"erro": "Não foi possível analisar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/equipes/planilha/aplicar", methods=["POST"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def aplicar_planilha_equipes():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        plano = analisar_planilha_equipes(arquivo, session)

        if plano["erros"]:
            return jsonify({
                "erro": "A planilha tem linhas com problema. Corrija antes de aplicar.",
                "plano": plano,
            }), 400

        criadas = set()

        for item in plano["criar"]:
            equipe_id = item["equipe_id"]
            if equipe_id is None:
                equipe = Equipe(BASE=item["base"], PREFIXO=item["prefixo"])
                session.add(equipe)
                session.flush()
                equipe_id = equipe.id
                criadas.add(equipe_id)
                # outras linhas da mesma equipe (outra disciplina) reaproveitam o id
                for outro in plano["criar"]:
                    if (
                        outro["equipe_id"] is None
                        and normalizar(outro["base"]) == normalizar(item["base"])
                        and normalizar(outro["prefixo"]) == normalizar(item["prefixo"])
                    ):
                        outro["equipe_id"] = equipe_id

            for funcao, quantidade in item["vagas"].items():
                for _ in range(quantidade):
                    session.add(ComposicaoEquipe(
                        equipe_id=equipe_id,
                        FUNÇÃO_ER=funcao_da_vaga(funcao),
                        ESTRUTURA=item["tipo"],
                        SETOR=item.get("setor"),
                        SUPERVISOR=item.get("supervisor"),
                        COORDENADOR=item.get("coordenador"),
                        GERENTE=item.get("gerente"),
                    ))

        for item in plano["editar"]:
            aplicar_mudancas_equipe(session, item["equipe_id"], item["mudancas"])

        for item in plano["excluir"]:
            equipe = (
                session.query(Equipe)
                .filter(Equipe.id == item["equipe_id"])
                .first()
            )
            if not equipe:
                continue

            for composicao in list(equipe.composicoes):
                if (
                    tipo_equipe_da_vaga(composicao) == item["tipo"]
                    and not composicao.membro
                    and not eh_extra(composicao)
                ):
                    session.delete(composicao)

            if item["apaga_equipe"]:
                session.delete(equipe)

        session.commit()

        return jsonify({
            "sucesso": True,
            "criadas": len(plano["criar"]),
            "editadas": len(plano["editar"]),
            "excluidas": len(plano["excluir"]),
            "ignoradas": plano["ignoradas"],
        })
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] aplicar_planilha_equipes: {erro}")
        return jsonify({"erro": "Não foi possível aplicar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/equipes/vagas", methods=["POST"])
@exige_permissao(auth.GERENCIAR_VAGAS)
def criar_vaga():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    equipe_id = dados.get("equipe_id")
    funcao_er = funcao_da_vaga(dados.get("funcao_er", ""))
    estrutura = str(dados.get("estrutura", "")).strip()
    setor = str(dados.get("setor", "")).strip() or None
    supervisor = str(dados.get("supervisor", "")).strip() or None
    coordenador = str(dados.get("coordenador", "")).strip() or None
    gerente = str(dados.get("gerente", "")).strip() or None

    if not equipe_id:
        return jsonify({"erro": "Equipe não informada."}), 400
    if not funcao_er:
        return jsonify({"erro": "Função da vaga não informada."}), 400
    if not estrutura:
        return jsonify({"erro": "Estrutura não informada."}), 400

    session = SessionLocal()
    try:
        equipe = (
            session.query(Equipe)
            .options(joinedload(Equipe.composicoes))
            .filter(Equipe.id == equipe_id)
            .first()
        )
        if not equipe:
            return jsonify({"erro": "Equipe não encontrada."}), 404

        # setor/supervisor/coordenador sao por (equipe + disciplina), nunca
        # por vaga: se a equipe ja tem vaga dessa disciplina, o responsavel
        # dela vale, ignorando o que veio no formulario, para nao permitir
        # a mesma disciplina com responsaveis diferentes.
        tipo = TIPO_EQUIPE_PADRAO if normalizar(estrutura) == "FOLGUISTA" else estrutura.upper()
        vaga_mesma_disciplina = next(
            (
                c for c in (equipe.composicoes or [])
                if not eh_extra(c) and tipo_equipe_da_vaga(c) == tipo
            ),
            None,
        )
        if vaga_mesma_disciplina:
            setor = vaga_mesma_disciplina.SETOR
            supervisor = vaga_mesma_disciplina.SUPERVISOR
            coordenador = vaga_mesma_disciplina.COORDENADOR
            gerente = vaga_mesma_disciplina.GERENTE

        vaga = ComposicaoEquipe(
            equipe_id=equipe_id,
            FUNÇÃO_ER=funcao_er,
            ESTRUTURA=estrutura,
            SETOR=setor,
            SUPERVISOR=supervisor,
            COORDENADOR=coordenador,
            GERENTE=gerente,
        )
        session.add(vaga)
        session.commit()

        return jsonify({
            "sucesso": True,
            "vaga": {
                "id": vaga.id,
                "funcao_er": vaga.FUNÇÃO_ER,
                "estrutura": vaga.ESTRUTURA,
                "setor": vaga.SETOR or "",
                "supervisor": vaga.SUPERVISOR or "",
                "coordenador": vaga.COORDENADOR or "",
            },
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] criar_vaga: {erro}")
        return jsonify({"erro": "Não foi possível criar a vaga."}), 500
    finally:
        session.close()


@app.route("/api/equipes/vagas/<int:vaga_id>", methods=["DELETE"])
@exige_permissao(auth.VER_EQUIPES)
def remover_vaga(vaga_id):
    session = SessionLocal()
    try:
        vaga = session.query(ComposicaoEquipe).filter(ComposicaoEquipe.id == vaga_id).first()
        if not vaga:
            return jsonify({"erro": "Vaga não encontrada."}), 404

        # Folguista Extra e a unica vaga que quem nao tem GERENCIAR_VAGAS
        # pode excluir (e a unica que ele tambem pode criar).
        usuario = auth.usuario_logado()
        if auth.GERENCIAR_VAGAS not in (usuario.get("permissoes") or ()) and not eh_extra(vaga):
            return jsonify({"erro": "Seu nível de acesso não permite esta ação."}), 403

        if not vaga_extra_no_escopo_de_escrita(usuario, vaga.equipe, vaga):
            return jsonify({"erro": "Seu acesso não cobre a base ou o tipo de equipe desta vaga."}), 403

        if vaga.membro:
            return jsonify({"erro": "Não é possível excluir uma vaga ocupada. Remova o colaborador antes."}), 400

        session.delete(vaga)
        session.commit()

        return jsonify({"sucesso": True, "mensagem": "Vaga removida com sucesso."})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_vaga: {erro}")
        return jsonify({"erro": "Não foi possível remover a vaga."}), 500
    finally:
        session.close()


# ============================================================
# API - PLANILHA DE ALOCAÇÕES (ALOCAR/REMOVER EM MASSA)
# ============================================================
#
# Reaproveita o mesmo padrao previa -> erros -> aplicar da planilha de
# equipes (montar_planilha_equipes/analisar_planilha_equipes), mas cada
# linha aqui e uma VAGA (ComposicaoEquipe) existente, nao uma quantidade
# agregada — porque alocar e remover atuam sobre vagas ja cadastradas, sem
# criar ou apagar nenhuma.

COLUNA_ALOC_COMPOSICAO_ID = "COMPOSICAO_ID"
COLUNA_ALOC_CHAPA = "CHAPA"
COLUNAS_FIXAS_PLANILHA_ALOCACOES = (
    COLUNA_ALOC_COMPOSICAO_ID,
    "BASE",
    "PREFIXO",
    "TIPO EQUIPE",
    "FUNÇÃO",
    "SETOR",
    "NOME_ATUAL",
    COLUNA_ALOC_CHAPA,
)

COLUNAS_PLANILHA_ATIVOS = (
    "CHAPA",
    "NOME",
    "FUNÇÃO",
    "SEÇÃO",
    "SITUAÇÃO",
    "ADMISSÃO",
    "RATEIO",
    "GRPCCUSTO",
    "TIPO_CCUSTO",
)

OPERACAO_POR_ACAO_ALOCACAO = {
    "alocar": auth.OPERACAO_ALOCAR,
    "remover": auth.OPERACAO_REMOVER,
    "editar": auth.OPERACAO_EDITAR,
}


def montar_planilha_alocacoes(session, usuario=None):
    """1 linha por vaga (ComposicaoEquipe), com quem ocupa hoje (se alguem) e
    a coluna CHAPA para o usuario preencher quem deve ocupar a vaga (em
    branco = vaga deve ficar livre).

    Nao ha coluna de AÇÃO nem uma segunda coluna de CHAPA "atual": a propria
    diferenca entre o que esta no banco (recalculado no momento da analise,
    nao o que foi exportado) e o que veio na planilha decide o que fazer —
    ver analisar_planilha_alocacoes.

    So traz as equipes dentro do escopo do usuario (ver auth.equipe_visivel)
    — um Supervisor/Coordenador/Gerente nao baixa vagas fora do que ele
    enxerga nas telas.
    """
    equipes = (
        session.query(Equipe)
        .options(
            joinedload(Equipe.composicoes)
            .joinedload(ComposicaoEquipe.membro)
            .joinedload(MembroEquipe.colaborador)
        )
        .order_by(Equipe.BASE, Equipe.PREFIXO)
        .all()
    )

    linhas = []
    for equipe in equipes:
        if usuario and not auth.equipe_visivel(
                usuario, equipe.BASE, tipos_e_setores_da_equipe(equipe), equipe_id=equipe.id,
            ):
            continue
        composicoes = equipe.composicoes or []
        if usuario:
            composicoes = [c for c in composicoes if vaga_no_escopo(usuario, equipe, c)]
        for composicao in sorted(composicoes, key=lambda c: c.id):
            colaborador = composicao.membro.colaborador if composicao.membro else None
            linhas.append({
                COLUNA_ALOC_COMPOSICAO_ID: composicao.id,
                "BASE": equipe.BASE,
                "PREFIXO": equipe.PREFIXO,
                "TIPO EQUIPE": tipo_equipe_da_vaga(composicao),
                "FUNÇÃO": composicao.FUNÇÃO_ER,
                "SETOR": composicao.SETOR or "",
                "NOME_ATUAL": colaborador.NOME if colaborador else "",
                COLUNA_ALOC_CHAPA: colaborador.CHAPA if colaborador else "",
            })

    return pd.DataFrame(linhas, columns=list(COLUNAS_FIXAS_PLANILHA_ALOCACOES))


# Situações que contam como "na empresa" para a aba de consulta. FÉRIAS entra
# porque quem está de férias continua no quadro e é alocado normalmente no
# planejamento — deixar de fora só escondia a CHAPA de quem o Igor precisava
# procurar. A coluna SITUAÇÃO vai na planilha, então dá pra ver quem está em
# quê antes de usar a chapa.
SITUACOES_PLANILHA_ATIVOS = ("ATIVO", "FÉRIAS")


def montar_planilha_ativos(session):
    """Aba de consulta com os colaboradores que estão no quadro (ver
    SITUACOES_PLANILHA_ATIVOS) — facilita preencher a coluna CHAPA da aba
    Alocações, mas nao e lida pela analise (a aba de alocacoes sozinha e quem
    manda)."""
    colaboradores = (
        session.query(Colaborador)
        .filter(
            func.upper(func.trim(Colaborador.SITUAÇÃO)).in_(SITUACOES_PLANILHA_ATIVOS)
        )
        .order_by(Colaborador.NOME)
        .all()
    )

    # Rateio fica em tabela propria, com 1 linha por rateio — quem e rateado
    # entre centros de custo tem 2 ou 3. Aqui tudo vira UMA linha por pessoa
    # (com os codigos juntos na mesma celula) pra aba continuar servindo de
    # consulta por CHAPA, sem a mesma pessoa aparecer repetida. Uma consulta
    # so, nao uma por colaborador (o Postgres e remoto — ver a memoria do
    # projeto sobre o banco da Neon).
    rateios_por_chapa = {}
    for chapa, rateio, grupo in session.query(
        Rateio.CHAPA, Rateio.RATEIO_FUNCIONARIO, Rateio.GRPCCUSTO
    ).all():
        dados = rateios_por_chapa.setdefault(chapa, {"rateios": [], "grupos": []})
        if rateio and rateio not in dados["rateios"]:
            dados["rateios"].append(rateio)
        if grupo and grupo not in dados["grupos"]:
            dados["grupos"].append(grupo)

    linhas = []
    for colaborador in colaboradores:
        rateio = rateios_por_chapa.get(colaborador.CHAPA, {})
        linhas.append({
            "CHAPA": colaborador.CHAPA,
            "NOME": colaborador.NOME,
            "FUNÇÃO": colaborador.FUNÇÃO or "",
            # texto tratado (ver database/depara.py), no lugar do texto cru
            # que vinha antes — cai pro texto cru so se a SEÇÃO nao tiver
            # tradução cadastrada
            "SEÇÃO": colaborador.SEÇÃO_TRATADA or colaborador.SEÇÃO or "",
            "SITUAÇÃO": colaborador.SITUAÇÃO or "",
            "ADMISSÃO": colaborador.ADMISSÃO,
            "RATEIO": " / ".join(rateio.get("rateios", [])),
            "GRPCCUSTO": " / ".join(rateio.get("grupos", [])),
            "TIPO_CCUSTO": colaborador.TIPO_CCUSTO or "",
        })

    return pd.DataFrame(linhas, columns=list(COLUNAS_PLANILHA_ATIVOS))


def analisar_planilha_alocacoes(arquivo, session):
    """Le a aba "Alocações" da planilha e devolve o plano, sem gravar nada.

    Cada linha vale por si (nao ha agrupamento por equipe, ao contrario da
    planilha de vagas): a unidade e a vaga (COMPOSICAO_ID), que e uma chave
    estavel — a comparacao nunca depende da posicao fisica da linha.

    A acao (alocar/remover/editar) nao vem de uma coluna: e deduzida
    comparando a CHAPA da planilha com quem ocupa a vaga NO BANCO agora
    (nao com o que foi exportado antes, que pode estar desatualizado):
      - CHAPA em branco e vaga ocupada -> remover
      - CHAPA preenchida e vaga livre -> alocar
      - CHAPA preenchida e diferente de quem ja ocupa -> editar (troca)
      - CHAPA igual a quem ja ocupa (ou ambas em branco) -> sem mudanca
    """
    try:
        df = pd.read_excel(arquivo, sheet_name="Alocações")
    except Exception:
        try:
            arquivo.seek(0)
        except Exception:
            pass
        try:
            df = pd.read_excel(arquivo)
        except Exception as erro:
            raise ValueError(f"Não foi possível ler a planilha: {erro}")

    colunas = {str(c).strip(): c for c in df.columns}
    faltando = [
        c for c in (COLUNA_ALOC_COMPOSICAO_ID, COLUNA_ALOC_CHAPA) if c not in colunas
    ]
    if faltando:
        raise ValueError(f"A planilha precisa das colunas {', '.join(faltando)}.")

    usuario = auth.usuario_logado()
    plano = {"alocar": [], "remover": [], "erros": [], "ignoradas": 0}

    def registrar_erro(numero, rotulo, mensagem):
        plano["erros"].append({"linha": numero, "equipe": rotulo, "erro": mensagem})

    chapas_ja_planejadas = set()

    for indice, linha in df.iterrows():
        numero = int(indice) + 2

        composicao_id_bruto = linha[colunas[COLUNA_ALOC_COMPOSICAO_ID]]
        chapa_planilha = chapa_da_celula(linha[colunas[COLUNA_ALOC_CHAPA]])

        if pd.isna(composicao_id_bruto):
            continue

        try:
            composicao_id = int(composicao_id_bruto)
        except (TypeError, ValueError):
            registrar_erro(numero, "(linha inválida)", "COMPOSICAO_ID inválido.")
            continue

        rotulo = f"vaga #{composicao_id}"

        composicao = (
            session.query(ComposicaoEquipe)
            .options(
                joinedload(ComposicaoEquipe.equipe),
                joinedload(ComposicaoEquipe.membro).joinedload(MembroEquipe.colaborador),
            )
            .filter(ComposicaoEquipe.id == composicao_id)
            .first()
        )
        if not composicao:
            registrar_erro(numero, rotulo, "Vaga não encontrada.")
            continue

        equipe = composicao.equipe
        tipo = tipo_equipe_da_vaga(composicao)
        rotulo = f"{equipe.PREFIXO if equipe else '?'} / {composicao.FUNÇÃO_ER}"

        chapa_atual = str(composicao.membro.CHAPA).strip() if composicao.membro else ""

        if chapa_planilha == chapa_atual:
            plano["ignoradas"] += 1
            continue

        acao = "remover" if not chapa_planilha else ("editar" if chapa_atual else "alocar")

        if not auth.pode_realizar_operacao(
            usuario,
            OPERACAO_POR_ACAO_ALOCACAO[acao],
            equipe.BASE if equipe else None,
            tipo,
            equipe_id=equipe.id if equipe else None,
            setor=composicao.SETOR,
        ):
            registrar_erro(numero, rotulo, "Seu acesso não cobre esta vaga.")
            continue

        if acao == "remover":
            plano["remover"].append({
                "linha": numero,
                "equipe": rotulo,
                "composicao_id": composicao.id,
                "chapa": chapa_atual,
            })
            continue

        # acao in ("alocar", "editar")
        colaborador = (
            session.query(Colaborador).filter(Colaborador.CHAPA == chapa_planilha).first()
        )
        if not colaborador:
            registrar_erro(numero, rotulo, f"Colaborador de CHAPA {chapa_planilha} não encontrado.")
            continue

        if (colaborador.TIPO_FUNÇÃO or "").strip().upper() != "DIRETO":
            registrar_erro(numero, rotulo, f"A CHAPA {chapa_planilha} está marcada como indireto e não pode ser alocada.")
            continue

        if chapa_planilha in chapas_ja_planejadas:
            registrar_erro(numero, rotulo, f"A CHAPA {chapa_planilha} já aparece em outra linha de alocação.")
            continue
        chapas_ja_planejadas.add(chapa_planilha)

        alocacao_existente = (
            session.query(MembroEquipe)
            .options(joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe))
            .filter(MembroEquipe.CHAPA == chapa_planilha)
            .first()
        )
        item = {
            "linha": numero,
            "equipe": rotulo,
            "composicao_id": composicao.id,
            "chapa": chapa_planilha,
            "nome": colaborador.NOME or "",
            "conflito": False,
            "chapa_antiga": chapa_atual or None,
            "afastado": bool(colaborador.AFASTADO),
        }
        if alocacao_existente:
            comp_atual = alocacao_existente.composicao
            equipe_atual = comp_atual.equipe if comp_atual else None
            item["conflito"] = True
            item["alocacao_atual"] = {
                "composicao_id": comp_atual.id if comp_atual else None,
                "equipe": equipe_atual.PREFIXO if equipe_atual else "",
                "base": equipe_atual.BASE if equipe_atual else "",
                "tipo_equipe": tipo_equipe_da_vaga(comp_atual) if comp_atual else "",
                "funcao_er": comp_atual.FUNÇÃO_ER if comp_atual else "",
            }
        plano["alocar"].append(item)

    return plano


def marcar_duplicados_alocacoes(planilha, df_alocacoes):
    """Pinta de vermelho, na aba Alocações, o NOME_ATUAL e a CHAPA que
    aparecerem em mais de uma linha.

    CHAPA repetida é justamente o que a análise recusa ("a CHAPA já aparece em
    outra linha de alocação"), então o Excel avisa antes do upload; NOME_ATUAL
    repetido mostra quem já ocupa duas vagas hoje.

    A regra é por FÓRMULA e não pelo "duplicateValues" nativo do Excel porque
    aquele marcaria também as várias linhas de vaga vazia como duplicadas
    entre si — aqui o teste de célula não-vazia vem junto.
    """
    ultima_linha = len(df_alocacoes) + 1  # +1 do cabeçalho
    if ultima_linha < 2:
        return

    vermelho = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    fonte_vermelha = Font(name="Arial", size=10, color="9C0006", bold=True)

    colunas = list(df_alocacoes.columns)
    for nome_coluna in ("NOME_ATUAL", COLUNA_ALOC_CHAPA):
        letra = get_column_letter(colunas.index(nome_coluna) + 1)
        intervalo = f"{letra}2:{letra}{ultima_linha}"
        planilha.conditional_formatting.add(
            intervalo,
            FormulaRule(
                formula=[
                    f'AND({letra}2<>"",'
                    f"COUNTIF(${letra}$2:${letra}${ultima_linha},{letra}2)>1)"
                ],
                fill=vermelho,
                font=fonte_vermelha,
                stopIfTrue=False,
            ),
        )


@app.route("/api/alocacoes/planilha", methods=["GET"])
@exige_permissao(auth.VER_EQUIPES)
def baixar_planilha_alocacoes():
    session = SessionLocal()
    try:
        usuario = auth.usuario_logado()
        df_alocacoes = montar_planilha_alocacoes(session, usuario)
        df_ativos = montar_planilha_ativos(session)

        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            for nome_aba, df in (("Alocações", df_alocacoes), ("Ativos", df_ativos)):
                df.to_excel(writer, index=False, sheet_name=nome_aba)
                planilha = writer.sheets[nome_aba]

                if nome_aba == "Alocações":
                    # a marcação de duplicados entra ANTES do estilo: a
                    # formatação condicional adicionada primeiro tem
                    # prioridade sobre o amarelo das linhas extras
                    marcar_duplicados_alocacoes(planilha, df_alocacoes)
                    planilhas_estilo.estilizar_aba(planilha, editaveis=[COLUNA_ALOC_CHAPA])
                else:
                    planilhas_estilo.estilizar_aba(planilha, consulta=True)

            planilhas_estilo.adicionar_instrucoes(
                writer.book,
                "Planilha de alocações",
                [
                    ("Para que serve", "Alocar, trocar ou tirar colaboradores das vagas de uma vez. Uma linha por vaga."),
                    ("O que editar", "Só a coluna CHAPA (amarela). As demais identificam a vaga e servem de referência."),
                    ("Como funciona", "CHAPA preenchida em vaga livre = alocar · CHAPA diferente de quem ocupa = trocar · CHAPA em branco em vaga ocupada = tirar a pessoa · igual ao que já está = nada muda."),
                    ("Não mexa", "Na coluna COMPOSICAO_ID: é o código da vaga, e o sistema usa ele para saber qual vaga é cada linha. Também não acrescente linhas: vaga nova é criada na tela de Vagas."),
                    ("Repetidos", "Uma chapa em duas linhas aparece em vermelho, porque a mesma pessoa não pode ocupar duas vagas. NOME_ATUAL em vermelho mostra quem já ocupa duas vagas hoje."),
                    ("Aba Ativos", "Lista de quem está no quadro (ativo ou de férias), para achar a chapa. Não é lida pelo sistema."),
                    ("Antes de aplicar", "Envie o arquivo no Banco de Dados: o sistema mostra uma prévia e pede confirmação nas transferências."),
                ],
            )

        buffer.seek(0)
        return send_file(
            buffer,
            mimetype=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
            as_attachment=True,
            download_name="alocacoes.xlsx",
        )
    except Exception as erro:
        print(f"[ERRO] baixar_planilha_alocacoes: {erro}")
        return jsonify({"erro": "Não foi possível gerar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/alocacoes/planilha/previa", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def prever_planilha_alocacoes():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        return jsonify(analisar_planilha_alocacoes(arquivo, session))
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        print(f"[ERRO] prever_planilha_alocacoes: {erro}")
        return jsonify({"erro": "Não foi possível analisar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/alocacoes/planilha/aplicar", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def aplicar_planilha_alocacoes():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    confirmar_conflitos = set(request.form.getlist("confirmar_conflitos"))

    session = SessionLocal()
    try:
        plano = analisar_planilha_alocacoes(arquivo, session)

        if plano["erros"]:
            return jsonify({
                "erro": "A planilha tem linhas com problema. Corrija antes de aplicar.",
                "plano": plano,
            }), 400

        pendentes = [
            item for item in plano["alocar"]
            if item["conflito"] and item["chapa"] not in confirmar_conflitos
        ]
        if pendentes:
            return jsonify({
                "erro": "Há conflitos de colaborador em outra equipe sem confirmação.",
                "plano": plano,
            }), 409

        for item in plano["remover"]:
            membro = (
                session.query(MembroEquipe)
                .filter(MembroEquipe.composicao_id == item["composicao_id"])
                .first()
            )
            if membro:
                session.delete(membro)
        session.flush()

        for item in plano["alocar"]:
            # "editar": troca o ocupante desta MESMA vaga antes de alocar o novo
            if item.get("chapa_antiga"):
                atual = (
                    session.query(MembroEquipe)
                    .filter(MembroEquipe.composicao_id == item["composicao_id"])
                    .first()
                )
                if atual:
                    session.delete(atual)
                session.flush()

            if item["conflito"]:
                antigo = (
                    session.query(MembroEquipe)
                    .filter(MembroEquipe.CHAPA == item["chapa"])
                    .first()
                )
                if antigo:
                    session.delete(antigo)
                session.flush()

            session.add(MembroEquipe(
                composicao_id=item["composicao_id"], CHAPA=item["chapa"]
            ))
            retirar_afastamento(
                session.query(Colaborador).filter(Colaborador.CHAPA == item["chapa"]).first()
            )

        session.commit()

        return jsonify({
            "sucesso": True,
            "alocados": len(plano["alocar"]),
            "removidos": len(plano["remover"]),
            "ignoradas": plano["ignoradas"],
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Alguma vaga ou colaborador ficou em conflito ao aplicar. Tente novamente."}), 400
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] aplicar_planilha_alocacoes: {erro}")
        return jsonify({"erro": "Não foi possível aplicar a planilha."}), 500
    finally:
        session.close()


# ============================================================
# API - FOLGUISTA EXTRA
# ============================================================

@app.route("/api/equipes/<int:equipe_id>/folguista-extra", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def adicionar_folguista_extra(equipe_id):
    """Aloca um colaborador extra numa equipe Folguista, sem alterar a
    quantidade padrao de vagas (a vaga criada aqui tem ORIGEM=EXTRA e fica
    fora do alcance da planilha de equipes e dos calculos de 'vagas')."""
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    funcao_er = funcao_da_vaga(dados.get("funcao_er", ""))
    chapa = str(dados.get("chapa", "")).strip()
    setor = str(dados.get("setor", "")).strip().upper()
    # disciplina (TIPO EQUIPE) da vaga extra: e ela que a liga aos filtros de tipo
    tipo = str(dados.get("tipo", "")).strip().upper() or TIPO_EQUIPE_PADRAO
    coordenador_informado = str(dados.get("coordenador", "")).strip() or None
    gerente_informado = str(dados.get("gerente", "")).strip() or None
    supervisor_informado = str(dados.get("supervisor", "")).strip() or None
    confirmar_transferencia = bool(dados.get("confirmar_transferencia"))

    if not funcao_er:
        return jsonify({"erro": "Função não informada."}), 400
    if not chapa:
        return jsonify({"erro": "CHAPA não informada."}), 400
    if setor not in SETORES_NEGOCIO:
        return jsonify({"erro": f"Setor precisa ser um de: {', '.join(SETORES_NEGOCIO)}."}), 400

    session = SessionLocal()
    try:
        with session.begin():
            equipe = (
                session.query(Equipe)
                .filter(Equipe.id == equipe_id)
                .with_for_update()
                .first()
            )
            if not equipe:
                return jsonify({"erro": "Equipe não encontrada."}), 404
            if not eh_folguista(equipe.PREFIXO):
                return jsonify({"erro": "Folguista Extra só pode ser adicionado numa equipe Folguista."}), 400

            colaborador = (
                session.query(Colaborador)
                .filter(Colaborador.CHAPA == chapa)
                .first()
            )
            if not colaborador:
                return jsonify({"erro": "Colaborador não encontrado."}), 404

            if (colaborador.TIPO_FUNÇÃO or "").strip().upper() != "DIRETO":
                return jsonify({
                    "erro": "Este colaborador está marcado como indireto e não pode ser alocado."
                }), 400

            if not auth.pode_realizar_operacao(
                auth.usuario_logado(), auth.OPERACAO_ALOCAR, equipe.BASE,
                tipo, equipe_id=equipe.id, setor=setor,
            ):
                return jsonify({
                    "erro": "Seu acesso não cobre a base ou o setor desta equipe."
                }), 403

            alocacao_existente = (
                session.query(MembroEquipe)
                .options(
                    joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe)
                )
                .filter(MembroEquipe.CHAPA == chapa)
                .first()
            )
            if alocacao_existente and not confirmar_transferencia:
                comp_atual = alocacao_existente.composicao
                equipe_atual = comp_atual.equipe if comp_atual else None
                return jsonify({
                    "conflito": True,
                    "erro": "Este colaborador já está alocado em outra equipe.",
                    "mensagem": "Este colaborador já está alocado em outra equipe.",
                    "alocacao_atual": {
                        "composicao_id": comp_atual.id if comp_atual else None,
                        "equipe_id": equipe_atual.id if equipe_atual else None,
                        "equipe": equipe_atual.PREFIXO if equipe_atual else "",
                        "base": equipe_atual.BASE if equipe_atual else "",
                        "tipo_equipe": tipo_equipe_da_vaga(comp_atual) if comp_atual else "",
                        "funcao_er": comp_atual.FUNÇÃO_ER if comp_atual else "",
                    },
                }), 409
            if alocacao_existente and confirmar_transferencia:
                session.delete(alocacao_existente)
                session.flush()

            # coordenador/supervisor escolhidos na tela; sem escolha, herda das
            # vagas da equipe (preferindo o mesmo setor). Sem vinculo, os
            # filtros de coordenador/supervisor esconderiam a vaga do resumo
            vagas_irmas = [
                c for c in (equipe.composicoes or [])
                if (c.COORDENADOR or c.SUPERVISOR) and not eh_extra(c)
            ]
            vagas_irmas.sort(key=lambda c: normalizar(c.SETOR or "") != normalizar(setor))
            modelo = vagas_irmas[0] if vagas_irmas else None
            if coordenador_informado or supervisor_informado:
                coordenador_final, supervisor_final = coordenador_informado, supervisor_informado
                gerente_final = gerente_informado
            else:
                coordenador_final = modelo.COORDENADOR if modelo else None
                gerente_final = gerente_informado or (modelo.GERENTE if modelo else None)
                supervisor_final = modelo.SUPERVISOR if modelo else None

            composicao = ComposicaoEquipe(
                equipe_id=equipe.id,
                FUNÇÃO_ER=funcao_er,
                ESTRUTURA=tipo,
                SETOR=setor,
                SUPERVISOR=supervisor_final,
                COORDENADOR=coordenador_final,
                GERENTE=gerente_final,
                ORIGEM=ORIGEM_EXTRA,
            )
            session.add(composicao)
            session.flush()

            membro = MembroEquipe(composicao_id=composicao.id, CHAPA=chapa)
            session.add(membro)
            retirar_afastamento(colaborador)

        return jsonify({
            "sucesso": True,
            "mensagem": "Folguista Extra adicionado com sucesso.",
            "vaga": {
                "id": composicao.id,
                "funcao_er": composicao.FUNÇÃO_ER,
                "setor": composicao.SETOR,
                "eh_extra": True,
            },
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Este colaborador já está alocado em outra equipe."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] adicionar_folguista_extra: {erro}")
        return jsonify({"erro": "Não foi possível adicionar o Folguista Extra."}), 500
    finally:
        session.close()


# ============================================================
# API - OPÇÕES DE ALOCAÇÃO
# ============================================================

@app.route("/api/opcoes-alocacao", methods=["GET"])
@exige_permissao(auth.VER_EQUIPES)
def obter_opcoes_alocacao():
    session = SessionLocal()
    try:
        equipes = (
            session.query(Equipe)
            .options(
                joinedload(Equipe.composicoes)
                .joinedload(ComposicaoEquipe.membro)
            )
            .order_by(Equipe.BASE, Equipe.PREFIXO)
            .all()
        )

        resultado = {}
        for equipe in equipes:
            base = str(equipe.BASE).strip() if equipe.BASE is not None else ""
            prefixo = str(equipe.PREFIXO).strip() if equipe.PREFIXO is not None else ""

            if not base or not equipe.ATIVA:
                continue

            if base not in resultado:
                resultado[base] = []

            vagas = [
                {
                    "id": composicao.id,
                    "funcao_er": composicao.FUNÇÃO_ER or "",
                    "estrutura": composicao.ESTRUTURA or "",
                }
                for composicao in (equipe.composicoes or [])
                if not composicao.membro
            ]

            resultado[base].append({
                "id": equipe.id,
                "prefixo": prefixo,
                "vagas": vagas,
            })

        for base in resultado:
            resultado[base].sort(
                key=lambda eq: (
                    ordem_folguista(eq["prefixo"]),
                    eq["prefixo"],
                )
            )

        return jsonify(resultado)
    except Exception as erro:
        print(f"[ERRO] obter_opcoes_alocacao: {erro}")
        return jsonify({"erro": "Não foi possível carregar as opções de alocação."}), 500
    finally:
        session.close()


# ============================================================
# API - COLABORADORES
# ============================================================

@app.route("/api/colaboradores", methods=["GET"])
@exige_permissao(auth.VER_EQUIPES)
def obter_colaboradores():
    """Traz DIRETO e INDIRETO: a tela tem um filtro pra alternar entre os
    dois (ver rota /api/colaboradores/tipo-funcao), então precisa dos dois
    pra poder reclassificar nos dois sentidos. Quem decide quem entra no
    conjunto disponível pra alocação continua sendo só "DIRETO" (ver
    obter_pessoas_nao_alocadas e alocar_colaborador)."""
    session = SessionLocal()
    try:
        colaboradores = (
            session.query(Colaborador)
            .order_by(Colaborador.NOME)
            .all()
        )
        chapas_alocadas = chapas_alocadas_do_banco(session)
        # página Indiretos: onde cada indireto está e quem é responsável por
        # alguém (conta como alocado lá, mesmo sem setor próprio)
        indiretos = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
        lideres_indiretos = {a.RESPONSAVEL_CHAPA for a in indiretos.values() if a.RESPONSAVEL_CHAPA}

        resultado = []
        for colaborador in colaboradores:
            chapa = str(colaborador.CHAPA).strip()
            dados_base = base_da_secao(colaborador.SEÇÃO)
            alocacao_indireto = indiretos.get(colaborador.CHAPA)

            resultado.append({
                "chapa": chapa,
                "nome": colaborador.NOME or "",
                "funcao": colaborador.FUNÇÃO or "",
                "secao": colaborador.SEÇÃO or "",
                "secao_tratada": colaborador.SEÇÃO_TRATADA or "",
                "tipo_ccusto": colaborador.TIPO_CCUSTO or "",
                "tipo_funcao": colaborador.TIPO_FUNÇÃO or "",
                "base": dados_base["nome"],
                "codigo_base": dados_base["codigo"],
                "alocado": chapa in chapas_alocadas,
                "afastado": bool(colaborador.AFASTADO),
                "justificativa_afastamento": justificativa_visivel(colaborador),
                **dados_afastamento(colaborador),
                **dados_tipo_funcao(colaborador),
                **dados_observacao(colaborador),
                "setor_indireto": (
                    f"{alocacao_indireto.SETOR} · {alocacao_indireto.BASE}"
                    if alocacao_indireto else ""
                ),
                "lidera_indiretos": colaborador.CHAPA in lideres_indiretos,
            })

        return jsonify(resultado)
    except Exception as erro:
        print(f"[ERRO] obter_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível carregar os colaboradores."}), 500
    finally:
        session.close()


# ============================================================
# API - PLANILHA DE COLABORADORES (ATUALIZAÇÃO DE CADASTRO)
# ============================================================
#
# Reaproveita database/importacao/importar_colaboradores.py (mesmo padrao de
# planilha, mesmas validações) por trás de um endpoint web, exclusivo do
# Administrador (GERENCIAR_COLABORADORES). A "previa" roda a MESMA lógica de
# upsert dentro de uma transação e dá rollback no final, em vez de manter um
# segundo caminho de código só para simular o resultado.

# TIPO_FUNÇÃO fica sempre por último
COLUNAS_DA_PLANILHA_DE_COLABORADORES = [
    "CHAPA", "NOME", "FUNÇÃO", "SEÇÃO", "SITUAÇÃO", "ADMISSÃO", "RATEIO_FUNCIONARIO", "GRPCCUSTO",
    "SEXO", "DATA LIMITE FÉRIAS", "TIPO_FUNÇÃO",
]


def montar_consulta_colaboradores(session, colaboradores):
    """Aba de consulta com TODOS os colaboradores cadastrados (DIRETO e
    INDIRETO, qualquer SITUAÇÃO) — só pra leitura, não é lida de volta na
    hora de aplicar planilha.

    RATEIO_FUNCIONARIO/GRPCCUSTO vêm da tabela Rateio (1 linha por rateio),
    não das colunas de mesmo nome em Colaborador — a importação (ver
    processar_planilha_colaboradores) só grava rateio ali, nunca no
    colaborador, então ler do colaborador deixava essas colunas sempre em
    branco aqui. Quem tem mais de um rateio aparece com os códigos juntos
    (" / "), igual a montar_planilha_ativos."""
    rateios_por_chapa = {}
    for chapa, rateio, grupo in session.query(
        Rateio.CHAPA, Rateio.RATEIO_FUNCIONARIO, Rateio.GRPCCUSTO
    ).all():
        dados = rateios_por_chapa.setdefault(chapa, {"rateios": [], "grupos": []})
        if rateio and rateio not in dados["rateios"]:
            dados["rateios"].append(rateio)
        if grupo and grupo not in dados["grupos"]:
            dados["grupos"].append(grupo)

    linhas = []
    for c in colaboradores:
        rateio = rateios_por_chapa.get(c.CHAPA, {})
        linhas.append({
            "CHAPA": c.CHAPA,
            "NOME": c.NOME,
            "FUNÇÃO": c.FUNÇÃO or "",
            "TIPO_FUNÇÃO": c.TIPO_FUNÇÃO or "",
            "SEÇÃO": c.SEÇÃO_TRATADA or c.SEÇÃO or "",
            "SITUAÇÃO": c.SITUAÇÃO or "",
            "ADMISSÃO": c.ADMISSÃO,
            "RATEIO_FUNCIONARIO": " / ".join(rateio.get("rateios", [])),
            "GRPCCUSTO": " / ".join(rateio.get("grupos", [])),
            "SEXO": c.SEXO or "",
            "DATA LIMITE FÉRIAS": c.DATA_LIMITE_FERIAS,
        })
    return pd.DataFrame(linhas, columns=COLUNAS_DA_PLANILHA_DE_COLABORADORES)


# linhas do modelo que já vêm com o PROCX
LINHAS_COM_PROCX = 2000


def preencher_procx_de_tipo(aba, colunas, consultas):
    """TIPO_FUNÇÃO: o que o colaborador (pela CHAPA) já tem no cadastro; quem
    não for encontrado, VERIFICAR."""
    letra = {nome: get_column_letter(i) for i, nome in enumerate(colunas, 1)}
    chapa, tipo = letra["CHAPA"], letra["TIPO_FUNÇÃO"]
    consulta = "'Consulta Colaboradores'!"
    ultima = consultas + 1
    for n in range(2, LINHAS_COM_PROCX + 2):
        # &"" porque a chapa digitada vira número e a da consulta é texto
        aba[f"{tipo}{n}"] = (
            f'=IF({chapa}{n}="","",'
            f'_xlfn.XLOOKUP({chapa}{n}&"",{consulta}${chapa}$2:${chapa}${ultima},'
            f'{consulta}${tipo}$2:${tipo}${ultima},"VERIFICAR"))'
        )
    aba.conditional_formatting.add(
        f"{tipo}2:{tipo}{LINHAS_COM_PROCX + 1}",
        FormulaRule(
            formula=[f'{tipo}2="VERIFICAR"'],
            fill=planilhas_estilo.fundo_condicional("FDF0CD"), font=planilhas_estilo.FONTE_ALERTA,
        ),
    )


@app.route("/api/colaboradores/planilha/modelo", methods=["GET"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def baixar_modelo_planilha_colaboradores():
    """Planilha modelo (cabeçalho + 1 linha de exemplo) com as colunas que
    processar_planilha_colaboradores espera, mais a aba de apoio calculada
    a partir do cadastro real: "Consulta Colaboradores" (lista completa do
    cadastro atual)."""
    session = SessionLocal()
    try:
        colunas = COLUNAS_DA_PLANILHA_DE_COLABORADORES
        assert set(COLUNAS_OBRIGATORIAS_COLABORADORES) <= set(colunas)
        linha_exemplo = {
            "CHAPA": "12345",
            "NOME": "FULANO DE TAL",
            "FUNÇÃO": "ELETRICISTA",
            "ADMISSÃO": "01/01/2024",
            "SEÇÃO": "MA-BCB-O007M",
            "SITUAÇÃO": "ATIVO",
            "RATEIO_FUNCIONARIO": "",
            "GRPCCUSTO": "",
            "SEXO": "M",
            "DATA LIMITE FÉRIAS": "31/12/2027",
            "TIPO_FUNÇÃO": "DIRETO",
        }
        df = pd.DataFrame([linha_exemplo], columns=colunas)

        colaboradores = session.query(Colaborador).order_by(Colaborador.NOME).all()
        df_consulta = montar_consulta_colaboradores(session, colaboradores)

        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Colaboradores")
            planilhas_estilo.estilizar_aba(
                writer.sheets["Colaboradores"],
                editaveis=colunas,
                validacoes={"TIPO_FUNÇÃO": list(TIPOS_FUNCAO_PLANILHA), "SEXO": ["F", "M"]},
                linhas_exemplo=(2,),
                largura_minima=14,
            )

            df_consulta.to_excel(writer, index=False, sheet_name="Consulta Colaboradores")
            planilhas_estilo.estilizar_aba(
                writer.sheets["Consulta Colaboradores"], consulta=True
            )

            preencher_procx_de_tipo(writer.sheets["Colaboradores"], colunas, max(len(df_consulta), 1))
            # data com cara de data nas duas abas
            for nome_aba in ("Colaboradores", "Consulta Colaboradores"):
                aba = writer.sheets[nome_aba]
                for nome_coluna in ("ADMISSÃO", "DATA LIMITE FÉRIAS"):
                    letra = get_column_letter(colunas.index(nome_coluna) + 1)
                    for celula in aba[letra][1:]:
                        celula.number_format = "DD/MM/YYYY"

            planilhas_estilo.adicionar_instrucoes(
                writer.book,
                "Cadastro de colaboradores",
                [
                    ("Para que serve", "Cadastrar colaboradores novos e atualizar os que já existem, de uma vez. Uma linha por CHAPA e rateio (quem tem mais de um rateio aparece em mais de uma linha, com a mesma CHAPA)."),
                    ("Linha de exemplo", "A linha 2 (cinza, em itálico) é só um exemplo do formato: APAGUE antes de enviar, ou o FULANO DE TAL será cadastrado."),
                    ("Obrigatórias", "CHAPA, NOME, FUNÇÃO, ADMISSÃO, SEÇÃO, SITUAÇÃO e TIPO_FUNÇÃO."),
                    ("TIPO_FUNÇÃO", "Última coluna. DIRETO (entra nas equipes e vagas) ou INDIRETO (fica fora delas). Já vem com um PROCX que busca o colaborador pela CHAPA no cadastro. Se não encontrar (pessoa nova), aparece VERIFICAR: escolha na lista."),
                    ("SEXO", "F ou M. Em branco não altera o que já está cadastrado."),
                    ("DATA LIMITE FÉRIAS", "Último dia para gozar as férias em aberto (dia/mês/ano). Em branco não altera."),
                    ("ADMISSÃO", "Data no formato dia/mês/ano (01/01/2024)."),
                    ("RATEIO e GRPCCUSTO", "Código do rateio (ex.: 2.170.05) e do grupo de centro de custo (ex.: 2.170). O sistema completa o zero final se o Excel tiver cortado (2.17 vira 2.170)."),
                    ("Aba Consulta Colaboradores", "Todo o cadastro de hoje, para consulta. Não é lida pelo sistema."),
                    ("Antes de aplicar", "Envie o arquivo na tela de Colaboradores: o sistema mostra uma prévia de quem será criado ou atualizado antes de gravar."),
                ],
            )

        buffer.seek(0)
        return send_file(
            buffer,
            mimetype=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
            as_attachment=True,
            download_name="cadastro-colaboradores.xlsx",
        )
    except Exception as erro:
        print(f"[ERRO] baixar_modelo_planilha_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível gerar o modelo."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/planilha/previa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def prever_planilha_colaboradores():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        resumo = processar_planilha_colaboradores(arquivo, session, aplicar=False)
        session.rollback()
        return jsonify(resumo)
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] prever_planilha_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível analisar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/planilha/aplicar", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def aplicar_planilha_colaboradores():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        resumo = processar_planilha_colaboradores(arquivo, session, aplicar=True)
        if resumo["erros"]:
            session.rollback()
            return jsonify({
                "erro": "A planilha tem linhas com problema. Corrija antes de aplicar.",
                "resumo": resumo,
            }), 400

        session.commit()
        return jsonify({"sucesso": True, **resumo})
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] aplicar_planilha_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível aplicar a planilha."}), 500
    finally:
        session.close()


# ============================================================
# API - CADASTRO DE COLABORADORES (inserir / editar / remover um a um)
# ============================================================
#
# Exclusivo do Administrador (GERENCIAR_COLABORADORES), igual a planilha. Usa
# as mesmas regras de normalizar_linha_colaborador: CHAPA, NOME e TIPO_FUNÇÃO
# obrigatórios. SEÇÃO_TRATADA e TIPO_CCUSTO são recalculados a cada gravação,
# com os rateios que o colaborador ficou. Afastamento continua sendo marcado
# na tela Banco de Dados (exige justificativa).

def _data_do_cadastro(valor):
    """Aceita AAAA-MM-DD (campo de data da tela) ou DD/MM/AAAA; vazio = None."""
    texto = str(valor or "").strip()
    if not texto:
        return None

    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue

    raise ValueError("ADMISSÃO inválida. Use o formato DD/MM/AAAA.")


def validar_cadastro_colaborador(dados):
    """Valida o corpo do cadastro. Devolve (campos, rateios, erro).

    `campos` traz a chave "chapa" mais as colunas de Colaborador; `rateios`
    é uma lista de (RATEIO_FUNCIONARIO, GRPCCUSTO) sem repetições, com ao
    menos um item (o rateio é obrigatório, como CHAPA, NOME e TIPO_FUNÇÃO).
    """
    def texto(chave):
        valor = str(dados.get(chave) or "").strip()
        return valor or None

    chapa = texto("chapa")
    if not chapa:
        return None, None, "CHAPA não informada."
    if chapa.endswith(".0"):
        chapa = chapa[:-2]

    nome = texto("nome")
    if not nome:
        return None, None, "NOME não informado."

    tipo_funcao = (texto("tipo_funcao") or "").upper()
    if not tipo_funcao:
        return None, None, "TIPO_FUNÇÃO não informado."
    if tipo_funcao not in ("DIRETO", "INDIRETO"):
        return None, None, "TIPO_FUNÇÃO deve ser DIRETO ou INDIRETO."

    try:
        admissao = _data_do_cadastro(dados.get("admissao"))
    except ValueError as erro:
        return None, None, str(erro)

    # quem não manda o campo (chamada antiga) não apaga o que está gravado
    extras = {}
    if "data_limite_ferias" in dados:
        try:
            extras["DATA_LIMITE_FERIAS"] = _data_do_cadastro(dados.get("data_limite_ferias"))
        except ValueError:
            return None, None, "DATA LIMITE FÉRIAS inválida. Use o formato DD/MM/AAAA."

    rateios = []
    for item in dados.get("rateios") or []:
        if not isinstance(item, dict):
            continue
        rateio = str(item.get("rateio") or "").strip()
        grupo = codigo_grupo_ccusto(item.get("grpccusto"))
        if rateio and (rateio, grupo) not in rateios:
            rateios.append((rateio, grupo))

    if not rateios:
        return None, None, "RATEIO não informado. Informe ao menos um rateio."

    campos = {
        **extras,
        "chapa": chapa,
        "NOME": nome,
        "FUNÇÃO": texto("funcao"),
        "ADMISSÃO": admissao,
        "SEÇÃO": texto("secao"),
        "SITUAÇÃO": texto("situacao"),
        "TIPO_FUNÇÃO": tipo_funcao,
    }
    return campos, rateios, None


def _json_cadastro_colaborador(colaborador, rateios, alocado, vinculo_indireto=None):
    """vinculo_indireto: (setor_indireto, lidera_indiretos) da página Indiretos."""
    setor_indireto, lidera_indiretos = vinculo_indireto or ("", False)
    return {
        "chapa": str(colaborador.CHAPA).strip(),
        "nome": colaborador.NOME or "",
        "funcao": colaborador.FUNÇÃO or "",
        "secao": colaborador.SEÇÃO or "",
        "situacao": colaborador.SITUAÇÃO or "",
        "admissao": colaborador.ADMISSÃO.isoformat() if colaborador.ADMISSÃO else "",
        "data_limite_ferias": (
            colaborador.DATA_LIMITE_FERIAS.isoformat() if colaborador.DATA_LIMITE_FERIAS else ""
        ),
        "tipo_funcao": colaborador.TIPO_FUNÇÃO or "",
        "secao_tratada": colaborador.SEÇÃO_TRATADA or "",
        "tipo_ccusto": colaborador.TIPO_CCUSTO or "",
        "afastado": bool(colaborador.AFASTADO),
        "alocado": alocado,
        "setor_indireto": setor_indireto,
        "lidera_indiretos": lidera_indiretos,
        "rateios": [{"rateio": r or "", "grpccusto": g or ""} for r, g in rateios],
    }


def _gravar_rateios_colaborador(session, colaborador, rateios):
    """Troca os rateios do colaborador pelos informados e recalcula
    SEÇÃO_TRATADA e TIPO_CCUSTO."""
    session.query(Rateio).filter(Rateio.CHAPA == colaborador.CHAPA).delete(
        synchronize_session=False
    )
    for rateio, grupo in rateios:
        session.add(Rateio(
            CHAPA=colaborador.CHAPA,
            RATEIO_FUNCIONARIO=rateio,
            GRPCCUSTO=grupo,
        ))

    colaborador.SEÇÃO_TRATADA = secao_tratada(colaborador.SEÇÃO)
    colaborador.TIPO_CCUSTO = tipos_ccusto_dos_rateios([r for r, _ in rateios])


@app.route("/api/colaboradores/cadastro", methods=["GET"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def listar_cadastro_colaboradores():
    session = SessionLocal()
    try:
        rateios_por_chapa = {}
        for r in session.query(Rateio).order_by(Rateio.id).all():
            rateios_por_chapa.setdefault(r.CHAPA, []).append(
                (r.RATEIO_FUNCIONARIO, r.GRPCCUSTO)
            )

        chapas_alocadas = chapas_alocadas_do_banco(session)
        # vínculo com a página Indiretos (setor onde está / responsável por alguém)
        indiretos = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
        lideres_indiretos = {a.RESPONSAVEL_CHAPA for a in indiretos.values() if a.RESPONSAVEL_CHAPA}

        def vinculo_indireto(c):
            a = indiretos.get(c.CHAPA)
            return (f"{a.SETOR} · {a.BASE}" if a else "", c.CHAPA in lideres_indiretos)

        return jsonify([
            _json_cadastro_colaborador(
                c,
                rateios_por_chapa.get(c.CHAPA, []),
                str(c.CHAPA).strip() in chapas_alocadas,
                vinculo_indireto(c),
            )
            for c in session.query(Colaborador).order_by(Colaborador.NOME).all()
        ])
    except Exception as erro:
        print(f"[ERRO] listar_cadastro_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível carregar o cadastro."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/cadastro", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def criar_colaborador_cadastro():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    campos, rateios, erro_validacao = validar_cadastro_colaborador(dados)
    if erro_validacao:
        return jsonify({"erro": erro_validacao}), 400

    session = SessionLocal()
    try:
        chapa = campos.pop("chapa")
        if session.query(Colaborador).filter(Colaborador.CHAPA == chapa).first():
            return jsonify({"erro": f"Já existe um colaborador com a CHAPA {chapa}."}), 409

        colaborador = Colaborador(CHAPA=chapa, **campos)
        session.add(colaborador)
        _gravar_rateios_colaborador(session, colaborador, rateios)
        session.commit()

        return jsonify({
            "sucesso": True,
            "mensagem": "Colaborador cadastrado.",
            "colaborador": _json_cadastro_colaborador(colaborador, rateios, False),
        }), 201
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe um colaborador com essa CHAPA."}), 409
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] criar_colaborador_cadastro: {erro}")
        return jsonify({"erro": "Não foi possível cadastrar o colaborador."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/cadastro/<chapa>", methods=["PUT"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def editar_colaborador_cadastro(chapa):
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    campos, rateios, erro_validacao = validar_cadastro_colaborador(dados)
    if erro_validacao:
        return jsonify({"erro": erro_validacao}), 400

    session = SessionLocal()
    try:
        colaborador = session.query(Colaborador).filter(Colaborador.CHAPA == chapa).first()
        if not colaborador:
            return jsonify({"erro": "Colaborador não encontrado."}), 404

        nova_chapa = campos.pop("chapa")
        alocacao = session.query(MembroEquipe).filter(MembroEquipe.CHAPA == chapa).first()

        # virou indireto: sai da vaga e fica livre para o setor (ver liberar_vagas)
        liberadas = []
        if campos["TIPO_FUNÇÃO"] == "INDIRETO" and alocacao:
            liberadas = liberar_vagas(session, [chapa])
            alocacao = None
        if campos["TIPO_FUNÇÃO"] == "DIRETO":
            apagar_alocacao_de_indireto(session, [chapa])

        if nova_chapa != chapa:
            if session.query(Colaborador).filter(Colaborador.CHAPA == nova_chapa).first():
                return jsonify({"erro": f"Já existe um colaborador com a CHAPA {nova_chapa}."}), 409

            # Trocar a matrícula mantém os vínculos porque é a mesma pessoa.
            # Com o nome trocado junto, poderia ser outra pessoa herdando a
            # equipe, o setor e os subordinados da anterior.
            if normalizar(campos["NOME"]) != normalizar(colaborador.NOME or ""):
                return jsonify({
                    "erro": "Não é possível trocar a CHAPA e o NOME ao mesmo tempo. "
                            "Se for a mesma pessoa, troque um de cada vez; "
                            "se for outra pessoa, faça um novo cadastro."
                }), 409

            # Membro, rateio e indiretos apontam para Colaborador.CHAPA sem ON
            # UPDATE CASCADE, então a chapa não pode ser trocada no lugar: cria
            # o registro novo com os mesmos dados, move as referências e só
            # então apaga o antigo.
            novo = Colaborador(CHAPA=nova_chapa, **{
                coluna.key: getattr(colaborador, coluna.key)
                for coluna in Colaborador.__table__.columns
                if coluna.key not in ("id", "CHAPA")
            })
            session.add(novo)
            session.flush()
            session.query(MembroEquipe).filter(MembroEquipe.CHAPA == chapa).update(
                {MembroEquipe.CHAPA: nova_chapa}, synchronize_session=False
            )
            session.query(Rateio).filter(Rateio.CHAPA == chapa).update(
                {Rateio.CHAPA: nova_chapa}, synchronize_session=False
            )
            for coluna in (
                AlocacaoIndireto.CHAPA,
                AlocacaoIndireto.RESPONSAVEL_CHAPA,
                SetorGerencia.RESPONSAVEL_CHAPA,
                SetorGerencia.GERENTE_CHAPA,
            ):
                session.query(coluna.class_).filter(coluna == chapa).update(
                    {coluna: nova_chapa}, synchronize_session=False
                )
            session.expire(colaborador, ["rateios"])
            session.delete(colaborador)
            colaborador = novo

        if (colaborador.TIPO_FUNÇÃO or "").strip().upper() != campos["TIPO_FUNÇÃO"]:
            colaborador.TIPO_FUNÇÃO_ALTERADO_POR = (auth.usuario_logado() or {}).get("usuario")
            colaborador.TIPO_FUNÇÃO_ALTERADO_EM = datetime.now(timezone.utc)

        for campo, valor in campos.items():
            setattr(colaborador, campo, valor)
        _gravar_rateios_colaborador(session, colaborador, rateios)
        session.commit()

        return jsonify({
            "sucesso": True,
            "mensagem": "Colaborador atualizado." + texto_vagas_liberadas(liberadas),
            "vagas_liberadas": liberadas,
            "colaborador": _json_cadastro_colaborador(colaborador, rateios, bool(alocacao)),
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe um colaborador com essa CHAPA."}), 409
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] editar_colaborador_cadastro: {erro}")
        return jsonify({"erro": "Não foi possível atualizar o colaborador."}), 500
    finally:
        session.close()


def dependentes_nos_indiretos(session, chapas):
    """Quantas pessoas (fora as próprias chapas) respondem a estas chapas na
    página Indiretos, e quantas ligações de setor no organograma geral elas têm."""
    subordinados = (
        session.query(AlocacaoIndireto)
        .filter(
            AlocacaoIndireto.RESPONSAVEL_CHAPA.in_(chapas),
            AlocacaoIndireto.CHAPA.notin_(chapas),
        )
        .count()
    )
    setores = (
        session.query(SetorGerencia)
        .filter(
            SetorGerencia.GERENTE_CHAPA.in_(chapas)
            | SetorGerencia.RESPONSAVEL_CHAPA.in_(chapas)
        )
        .count()
    )
    return subordinados, setores


def desligar_dos_indiretos(session, chapas):
    """Quem some do cadastro não pode continuar como chefe de ninguém: os
    subordinados ficam sem responsável, em vez de apontar para chapa inexistente."""
    session.query(AlocacaoIndireto).filter(
        AlocacaoIndireto.RESPONSAVEL_CHAPA.in_(chapas),
        AlocacaoIndireto.CHAPA.notin_(chapas),
    ).update({AlocacaoIndireto.RESPONSAVEL_CHAPA: None}, synchronize_session=False)
    session.query(SetorGerencia).filter(
        SetorGerencia.GERENTE_CHAPA.in_(chapas)
        | SetorGerencia.RESPONSAVEL_CHAPA.in_(chapas)
    ).delete(synchronize_session=False)


@app.route("/api/colaboradores/cadastro/<chapa>", methods=["DELETE"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def remover_colaborador_cadastro(chapa):
    # ?desalocar=1: confirma que a vaga ocupada por ele deve ser liberada
    desalocar = request.args.get("desalocar") == "1"
    # ?confirmar_subordinados=1: confirma que quem responde a ele fica sem chefe
    confirmar_subordinados = request.args.get("confirmar_subordinados") == "1"

    session = SessionLocal()
    try:
        colaborador = session.query(Colaborador).filter(Colaborador.CHAPA == chapa).first()
        if not colaborador:
            return jsonify({"erro": "Colaborador não encontrado."}), 404

        alocacao = session.query(MembroEquipe).filter(MembroEquipe.CHAPA == chapa).first()
        if alocacao and not desalocar:
            return jsonify({
                "erro": "Este colaborador está alocado em uma equipe.",
                "alocado": True,
            }), 409

        subordinados, setores = dependentes_nos_indiretos(session, [chapa])
        if (subordinados or setores) and not confirmar_subordinados:
            return jsonify({
                "erro": "Este colaborador tem pessoas ou setores ligados a ele na página Indiretos.",
                "subordinados": subordinados,
                "setores": setores,
            }), 409

        if alocacao:
            session.delete(alocacao)
            session.flush()

        desligar_dos_indiretos(session, [chapa])

        # os rateios saem junto (cascade em Colaborador.rateios)
        session.delete(colaborador)
        session.commit()

        return jsonify({"sucesso": True, "mensagem": "Colaborador removido."})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_colaborador_cadastro: {erro}")
        return jsonify({"erro": "Não foi possível remover o colaborador."}), 500
    finally:
        session.close()


# ------------------------------------------------------------
# Em massa: editar / excluir vários colaboradores de uma vez
# ------------------------------------------------------------

LIMITE_MASSA_COLABORADORES = 2000


def _chapas_da_massa(dados):
    """Lista de chapas (sem repetição, na ordem) do corpo, ou None."""
    bruto = dados.get("chapas")
    if not isinstance(bruto, list):
        return None

    chapas = []
    for item in bruto:
        chapa = str(item or "").strip()
        if chapa and chapa not in chapas:
            chapas.append(chapa)
    return chapas


def validar_edicao_massa(dados):
    """Só o que foi preenchido é alterado; vazio = não mexe. Devolve
    (alteracoes, rateios, erro): `alteracoes` com as colunas de Colaborador a
    trocar e `rateios` None (não mexe) ou a lista que substitui os atuais."""
    def texto(chave):
        return str(dados.get(chave) or "").strip() or None

    alteracoes = {}

    for chave, coluna in (("funcao", "FUNÇÃO"), ("secao", "SEÇÃO"), ("situacao", "SITUAÇÃO")):
        valor = texto(chave)
        if valor:
            alteracoes[coluna] = valor

    tipo_funcao = (texto("tipo_funcao") or "").upper()
    if tipo_funcao:
        if tipo_funcao not in ("DIRETO", "INDIRETO"):
            return None, None, "TIPO_FUNÇÃO deve ser DIRETO ou INDIRETO."
        alteracoes["TIPO_FUNÇÃO"] = tipo_funcao

    try:
        admissao = _data_do_cadastro(dados.get("admissao"))
    except ValueError as erro:
        return None, None, str(erro)
    if admissao:
        alteracoes["ADMISSÃO"] = admissao

    rateios = None
    if dados.get("rateios") is not None:
        rateios = []
        for item in dados.get("rateios") or []:
            if not isinstance(item, dict):
                continue
            rateio = str(item.get("rateio") or "").strip()
            grupo = codigo_grupo_ccusto(item.get("grpccusto"))
            if rateio and (rateio, grupo) not in rateios:
                rateios.append((rateio, grupo))
        if not rateios:
            return None, None, "RATEIO não informado. Informe ao menos um rateio."

    if not alteracoes and rateios is None:
        return None, None, "Preencha ao menos um campo para alterar."

    return alteracoes, rateios, None


@app.route("/api/colaboradores/cadastro/editar-massa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def editar_colaboradores_massa():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    chapas = _chapas_da_massa(dados)
    if not chapas:
        return jsonify({"erro": "Selecione ao menos um colaborador."}), 400
    if len(chapas) > LIMITE_MASSA_COLABORADORES:
        return jsonify({"erro": f"Selecione no máximo {LIMITE_MASSA_COLABORADORES} colaboradores por vez."}), 400

    alteracoes, rateios, erro_validacao = validar_edicao_massa(dados)
    if erro_validacao:
        return jsonify({"erro": erro_validacao}), 400

    session = SessionLocal()
    try:
        colaboradores = (
            session.query(Colaborador).filter(Colaborador.CHAPA.in_(chapas)).all()
        )
        if len(colaboradores) != len(chapas):
            return jsonify({"erro": "Algum colaborador selecionado não existe mais. Atualize a lista."}), 404

        # mesma regra da edição individual: quem vira indireto sai da vaga
        liberadas = []
        if alteracoes.get("TIPO_FUNÇÃO") == "INDIRETO":
            liberadas = liberar_vagas(session, chapas)
        elif alteracoes.get("TIPO_FUNÇÃO") == "DIRETO":
            apagar_alocacao_de_indireto(session, chapas)

        # só a seção mudou: o TIPO_CCUSTO continua vindo dos rateios atuais
        rateios_atuais = {}
        if rateios is None and "SEÇÃO" in alteracoes:
            for r in session.query(Rateio).filter(Rateio.CHAPA.in_(chapas)).all():
                if r.RATEIO_FUNCIONARIO:
                    rateios_atuais.setdefault(r.CHAPA, []).append(r.RATEIO_FUNCIONARIO)

        usuario = (auth.usuario_logado() or {}).get("usuario")
        agora = datetime.now(timezone.utc)

        for colaborador in colaboradores:
            mudou_tipo = (
                "TIPO_FUNÇÃO" in alteracoes
                and (colaborador.TIPO_FUNÇÃO or "").strip().upper() != alteracoes["TIPO_FUNÇÃO"]
            )
            for coluna, valor in alteracoes.items():
                setattr(colaborador, coluna, valor)
            if mudou_tipo:
                colaborador.TIPO_FUNÇÃO_ALTERADO_POR = usuario
                colaborador.TIPO_FUNÇÃO_ALTERADO_EM = agora

            if rateios is not None:
                _gravar_rateios_colaborador(session, colaborador, rateios)
            elif "SEÇÃO" in alteracoes:
                colaborador.SEÇÃO_TRATADA = secao_tratada(colaborador.SEÇÃO)
                colaborador.TIPO_CCUSTO = tipos_ccusto_dos_rateios(
                    rateios_atuais.get(colaborador.CHAPA, [])
                )

        session.commit()
        return jsonify({
            "sucesso": True,
            "mensagem": f"{len(colaboradores)} colaborador(es) atualizado(s)."
                        + texto_vagas_liberadas(liberadas),
            "vagas_liberadas": liberadas,
            "total": len(colaboradores),
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] editar_colaboradores_massa: {erro}")
        return jsonify({"erro": "Não foi possível atualizar os colaboradores."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/cadastro/excluir-massa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def excluir_colaboradores_massa():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    chapas = _chapas_da_massa(dados)
    if not chapas:
        return jsonify({"erro": "Selecione ao menos um colaborador."}), 400
    if len(chapas) > LIMITE_MASSA_COLABORADORES:
        return jsonify({"erro": f"Selecione no máximo {LIMITE_MASSA_COLABORADORES} colaboradores por vez."}), 400

    desalocar = dados.get("desalocar") is True

    session = SessionLocal()
    try:
        alocadas = sorted(set(chapas) & chapas_alocadas_do_banco(session))

        if alocadas and not desalocar:
            return jsonify({
                "erro": f"{len(alocadas)} colaborador(es) selecionado(s) estão alocados em equipes.",
                "alocados": len(alocadas),
            }), 409

        subordinados, setores = dependentes_nos_indiretos(session, chapas)
        if (subordinados or setores) and dados.get("confirmar_subordinados") is not True:
            return jsonify({
                "erro": "Os colaboradores selecionados têm pessoas ou setores ligados a eles na página Indiretos.",
                "subordinados": subordinados,
                "setores": setores,
            }), 409

        if alocadas:
            session.query(MembroEquipe).filter(MembroEquipe.CHAPA.in_(alocadas)).delete(
                synchronize_session=False
            )

        desligar_dos_indiretos(session, chapas)

        session.query(Rateio).filter(Rateio.CHAPA.in_(chapas)).delete(synchronize_session=False)
        removidos = session.query(Colaborador).filter(Colaborador.CHAPA.in_(chapas)).delete(
            synchronize_session=False
        )
        session.commit()

        return jsonify({
            "sucesso": True,
            "mensagem": f"{removidos} colaborador(es) removido(s).",
            "total": removidos,
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] excluir_colaboradores_massa: {erro}")
        return jsonify({"erro": "Não foi possível remover os colaboradores."}), 500
    finally:
        session.close()


# ============================================================
# ALOCAR COLABORADOR
# ============================================================

def liberar_vagas(session, chapas):
    """Tira estas chapas das vagas que ocupam e devolve onde cada uma estava
    ({chapa, nome, equipe, base}), para avisar quem fez a mudança. Usada quando
    alguém vira INDIRETO: indireto não ocupa vaga, então a vaga fica livre e a
    pessoa fica livre para ser alocada no setor dela, na página Indiretos."""
    membros = (
        session.query(MembroEquipe)
        .options(
            joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe),
            joinedload(MembroEquipe.colaborador),
        )
        .filter(MembroEquipe.CHAPA.in_(list(chapas)))
        .all()
    )
    liberadas = []
    for membro in membros:
        equipe = membro.composicao.equipe if membro.composicao else None
        liberadas.append({
            "chapa": membro.CHAPA,
            "nome": membro.colaborador.NOME if membro.colaborador else "",
            "equipe": equipe.PREFIXO if equipe else "",
            "base": equipe.BASE if equipe else "",
        })
        session.delete(membro)
    session.flush()
    return liberadas


def apagar_alocacao_de_indireto(session, chapas):
    """Quem vira DIRETO deixa de ter setor nos Indiretos. Guardar a alocação
    fazia a pessoa voltar ao setor antigo se um dia voltasse a ser indireta;
    assim ela volta como "sem setor", com a base do cadastro, para ser alocada
    de novo. Quem respondia a ela nos Indiretos continua respondendo."""
    session.query(AlocacaoIndireto).filter(
        AlocacaoIndireto.CHAPA.in_(list(chapas))
    ).delete(synchronize_session=False)


def texto_vagas_liberadas(liberadas):
    if not liberadas:
        return ""
    if len(liberadas) == 1:
        vaga = liberadas[0]
        return f" A vaga na equipe {vaga['equipe']} ({vaga['base']}) foi liberada."
    return f" {len(liberadas)} vagas foram liberadas."


def retirar_afastamento(colaborador):
    """Quem ocupa uma vaga volta a estar ativo: vale para qualquer caminho que
    coloque alguém numa vaga (alocar, trocar, folguista extra, planilha)."""
    colaborador.AFASTADO = False
    colaborador.JUSTIFICATIVA_AFASTAMENTO = None
    colaborador.AFASTADO_POR = None
    colaborador.AFASTADO_EM = None
    colaborador.DATA_DESLIGAMENTO = None


def erro_de_acesso_ao_colaborador(session, chapa, operacao):
    """Confere se quem está logado pode mudar afastamento, observação ou tipo
    de função deste colaborador. Devolve a mensagem de erro, ou None se pode.

    Alocado: a permissão e o vínculo valem para a vaga dele (operacao diz qual
    permissão). Livre ou afastado: ver auth.pode_alterar_colaborador_sem_vaga.
    """
    usuario = auth.usuario_logado()
    membro = (
        session.query(MembroEquipe)
        .options(joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe))
        .filter(MembroEquipe.CHAPA == chapa)
        .first()
    )

    if not membro:
        if auth.pode_alterar_colaborador_sem_vaga(usuario):
            return None
        return "Seu acesso não permite alterar este colaborador."

    composicao = membro.composicao
    equipe = composicao.equipe
    if auth.pode_realizar_operacao(
        usuario,
        operacao,
        equipe.BASE,
        tipo_equipe_da_vaga(composicao),
        equipe_id=equipe.id,
        setor=composicao.SETOR,
    ):
        return None

    return (
        f"Seu acesso não permite alterar este colaborador, "
        f"que está na equipe {equipe.PREFIXO} ({equipe.BASE})."
    )


@app.route("/api/equipes/alocar", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def alocar_colaborador():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    composicao_id = dados.get("composicao_id")
    chapa = str(dados.get("chapa", "")).strip()
    confirmar_transferencia = bool(dados.get("confirmar_transferencia"))

    if not composicao_id:
        return jsonify({"erro": "Vaga não informada."}), 400
    if not chapa:
        return jsonify({"erro": "CHAPA não informada."}), 400

    session = SessionLocal()
    try:
        with session.begin():
            colaborador = (
                session.query(Colaborador)
                .filter(Colaborador.CHAPA == chapa)
                .first()
            )
            if not colaborador:
                return jsonify({"erro": "Colaborador não encontrado."}), 404

            if (colaborador.TIPO_FUNÇÃO or "").strip().upper() != "DIRETO":
                return jsonify({
                    "erro": "Este colaborador está marcado como indireto e não pode ser alocado."
                }), 400

            composicao = (
                session.query(ComposicaoEquipe)
                .filter(ComposicaoEquipe.id == composicao_id)
                .with_for_update()
                .first()
            )
            if not composicao:
                return jsonify({"erro": "Vaga não encontrada."}), 404

            # consulta separada: FOR UPDATE nao pode ir junto de outer join
            equipe_da_vaga = (
                session.query(Equipe).filter(Equipe.id == composicao.equipe_id).first()
            )

            if not auth.pode_realizar_operacao(
                auth.usuario_logado(),
                auth.OPERACAO_ALOCAR,
                equipe_da_vaga.BASE if equipe_da_vaga else None,
                tipo_equipe_da_vaga(composicao),
                equipe_id=equipe_da_vaga.id if equipe_da_vaga else None,
                setor=composicao.SETOR,
            ):
                return jsonify({
                    "erro": "Seu acesso não cobre a base ou o tipo de equipe desta vaga."
                }), 403

            if equipe_da_vaga is not None and not equipe_da_vaga.ATIVA:
                return jsonify({"erro": "Esta equipe está inativa."}), 400

            if composicao.membro:
                return jsonify({"erro": "Esta vaga já está ocupada."}), 400

            alocacao_existente = (
                session.query(MembroEquipe)
                .options(
                    joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe)
                )
                .filter(MembroEquipe.CHAPA == chapa)
                .first()
            )
            if alocacao_existente and not confirmar_transferencia:
                comp_atual = alocacao_existente.composicao
                equipe_atual = comp_atual.equipe if comp_atual else None
                return jsonify({
                    "conflito": True,
                    "erro": "Este colaborador já está alocado em outra equipe.",
                    "mensagem": "Este colaborador já está alocado em outra equipe.",
                    "alocacao_atual": {
                        "composicao_id": comp_atual.id if comp_atual else None,
                        "equipe_id": equipe_atual.id if equipe_atual else None,
                        "equipe": equipe_atual.PREFIXO if equipe_atual else "",
                        "base": equipe_atual.BASE if equipe_atual else "",
                        "tipo_equipe": tipo_equipe_da_vaga(comp_atual) if comp_atual else "",
                        "funcao_er": comp_atual.FUNÇÃO_ER if comp_atual else "",
                    },
                }), 409
            if alocacao_existente and confirmar_transferencia:
                session.delete(alocacao_existente)
                session.flush()

            membro = MembroEquipe(composicao_id=composicao_id, CHAPA=chapa)
            session.add(membro)

            retirar_afastamento(colaborador)

        return jsonify({
            "sucesso": True,
            "mensagem": "Colaborador alocado com sucesso.",
            "colaborador": {
                "chapa": chapa,
                "nome": colaborador.NOME or "",
                "funcao": colaborador.FUNÇÃO or "",
            },
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Este colaborador já está alocado em outra equipe, ou a vaga já está ocupada."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] alocar_colaborador: {erro}")
        return jsonify({"erro": "Não foi possível alocar o colaborador."}), 500
    finally:
        session.close()


# ============================================================
# MARCAR COLABORADOR COMO AFASTADO
# ============================================================
#
# Afastado e um status do colaborador, independente de base/equipe/vaga --
# por isso nao passa pela rota de alocar. Se o colaborador estiver ocupando
# uma vaga no momento, a alocacao e desfeita (ele nao pode seguir "no
# trabalho" numa equipe estando afastado). Voltar a ser alocado numa vaga
# (rota /api/equipes/alocar) desfaz o afastamento automaticamente.

@app.route("/api/colaboradores/afastar", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def afastar_colaborador():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    chapa = str(dados.get("chapa", "")).strip()
    justificativa = str(dados.get("justificativa") or "").strip()
    desligamento = str(dados.get("tipo") or "afastamento").strip().lower() == "desligamento"
    data_desligamento = None

    if not chapa:
        return jsonify({"erro": "CHAPA não informada."}), 400

    if desligamento:
        # desligamento pede a data; afastamento pede a justificativa
        try:
            data_desligamento = datetime.strptime(
                str(dados.get("data_desligamento") or "").strip(), "%Y-%m-%d"
            ).date()
        except ValueError:
            return jsonify({"erro": "Informe a data do desligamento."}), 400
        justificativa = ""
    elif not justificativa:
        return jsonify({"erro": "A justificativa é obrigatória."}), 400

    session = SessionLocal()
    try:
        with session.begin():
            colaborador = (
                session.query(Colaborador)
                .filter(Colaborador.CHAPA == chapa)
                .first()
            )
            if not colaborador:
                return jsonify({"erro": "Colaborador não encontrado."}), 404

            # afastar tira a pessoa da vaga, então exige o mesmo que remover
            erro_acesso = erro_de_acesso_ao_colaborador(session, chapa, auth.OPERACAO_REMOVER)
            if erro_acesso:
                return jsonify({"erro": erro_acesso}), 403

            alocacao_existente = (
                session.query(MembroEquipe)
                .filter(MembroEquipe.CHAPA == chapa)
                .first()
            )
            if alocacao_existente:
                session.delete(alocacao_existente)

            colaborador.AFASTADO = True
            colaborador.JUSTIFICATIVA_AFASTAMENTO = justificativa or None
            colaborador.DATA_DESLIGAMENTO = data_desligamento
            # login, e nao o nome completo: cabe melhor nas tabelas
            colaborador.AFASTADO_POR = (auth.usuario_logado() or {}).get("usuario")
            colaborador.AFASTADO_EM = datetime.now(timezone.utc)
            dados_resposta_afastamento = dados_afastamento(colaborador)

        return jsonify({
            "sucesso": True,
            "mensagem": (
                "Desligamento registrado." if desligamento
                else "Colaborador marcado como afastado."
            ),
            "colaborador": {
                "chapa": chapa,
                "nome": colaborador.NOME or "",
                "afastado": True,
                "justificativa_afastamento": (
                    justificativa
                    if auth.pode_ver_motivo_fora_de_operacao(auth.usuario_logado())
                    else ""
                ),
                **dados_resposta_afastamento,
            },
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] afastar_colaborador: {erro}")
        return jsonify({"erro": "Não foi possível marcar o colaborador como afastado."}), 500
    finally:
        session.close()


# ============================================================
# OBSERVAÇÃO DO COLABORADOR
# ============================================================
#
# Texto livre (ex.: "férias de 01/11 a 30/11") que NÃO muda status nem vaga —
# para quando a pessoa segue alocada mas há algo a registrar. Texto vazio
# apaga a observação.

LIMITE_OBSERVACAO = 500


@app.route("/api/colaboradores/observacao", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def salvar_observacao_colaborador():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    chapa = str(dados.get("chapa", "")).strip()
    observacao = str(dados.get("observacao") or "").strip()

    if not chapa:
        return jsonify({"erro": "CHAPA não informada."}), 400
    if len(observacao) > LIMITE_OBSERVACAO:
        return jsonify({
            "erro": f"A observação pode ter no máximo {LIMITE_OBSERVACAO} caracteres."
        }), 400

    session = SessionLocal()
    try:
        with session.begin():
            colaborador = (
                session.query(Colaborador)
                .filter(Colaborador.CHAPA == chapa)
                .first()
            )
            if not colaborador:
                return jsonify({"erro": "Colaborador não encontrado."}), 404

            erro_acesso = erro_de_acesso_ao_colaborador(session, chapa, auth.OPERACAO_EDITAR)
            if erro_acesso:
                return jsonify({"erro": erro_acesso}), 403

            if observacao:
                colaborador.OBSERVACAO = observacao
                colaborador.OBSERVACAO_POR = (auth.usuario_logado() or {}).get("usuario")
                colaborador.OBSERVACAO_EM = datetime.now(timezone.utc)
            else:
                colaborador.OBSERVACAO = None
                colaborador.OBSERVACAO_POR = None
                colaborador.OBSERVACAO_EM = None
            resposta = {"chapa": chapa, **dados_observacao(colaborador)}

        return jsonify({
            "sucesso": True,
            "mensagem": "Observação salva." if observacao else "Observação removida.",
            "colaborador": resposta,
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] salvar_observacao_colaborador: {erro}")
        return jsonify({"erro": "Não foi possível salvar a observação."}), 500
    finally:
        session.close()


# ============================================================
# REMOVER O AFASTAMENTO (VOLTA A FICAR LIVRE)
# ============================================================

@app.route("/api/colaboradores/reativar", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def reativar_colaborador():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    chapa = str(dados.get("chapa", "")).strip()
    if not chapa:
        return jsonify({"erro": "CHAPA não informada."}), 400

    session = SessionLocal()
    try:
        with session.begin():
            colaborador = (
                session.query(Colaborador)
                .filter(Colaborador.CHAPA == chapa)
                .first()
            )
            if not colaborador:
                return jsonify({"erro": "Colaborador não encontrado."}), 404

            erro_acesso = erro_de_acesso_ao_colaborador(session, chapa, auth.OPERACAO_EDITAR)
            if erro_acesso:
                return jsonify({"erro": erro_acesso}), 403

            retirar_afastamento(colaborador)

        return jsonify({
            "sucesso": True,
            "mensagem": "Afastamento removido.",
            "colaborador": {
                "chapa": chapa,
                "nome": colaborador.NOME or "",
                "afastado": False,
                "justificativa_afastamento": "",
                "afastado_por": "",
                "afastado_em": "",
                "desligado": False,
                "data_desligamento": "",
            },
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] reativar_colaborador: {erro}")
        return jsonify({"erro": "Não foi possível remover o afastamento."}), 500
    finally:
        session.close()


# ============================================================
# TROCAR TIPO_FUNÇÃO (DIRETO / INDIRETO)
# ============================================================
#
# Mesma lógica do afastamento: um status do colaborador, independente de
# base/equipe/vaga, editável na tela Banco de Dados > Colaboradores. Quem
# vira INDIRETO sai do conjunto disponível pra alocação (ver
# obter_colaboradores, obter_pessoas_nao_alocadas e alocar_colaborador) --
# por isso, se estiver ocupando uma vaga no momento, a vaga é liberada e a
# resposta diz qual era (ver liberar_vagas).

@app.route("/api/colaboradores/tipo-funcao", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def alterar_tipo_funcao_colaborador():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    chapa = str(dados.get("chapa", "")).strip()
    tipo_funcao = str(dados.get("tipo_funcao", "")).strip().upper()

    if not chapa:
        return jsonify({"erro": "CHAPA não informada."}), 400
    if tipo_funcao not in ("DIRETO", "INDIRETO"):
        return jsonify({"erro": "TIPO_FUNÇÃO precisa ser DIRETO ou INDIRETO."}), 400

    session = SessionLocal()
    try:
        with session.begin():
            colaborador = (
                session.query(Colaborador)
                .filter(Colaborador.CHAPA == chapa)
                .first()
            )
            if not colaborador:
                return jsonify({"erro": "Colaborador não encontrado."}), 404

            erro_acesso = erro_de_acesso_ao_colaborador(session, chapa, auth.OPERACAO_EDITAR)
            if erro_acesso:
                return jsonify({"erro": erro_acesso}), 403

            liberadas = []
            if (colaborador.TIPO_FUNÇÃO or "").strip().upper() != tipo_funcao:
                if tipo_funcao == "INDIRETO":
                    # indireto não ocupa vaga: ela é liberada, o que exige o
                    # mesmo acesso que remover alguém dela
                    erro_acesso = erro_de_acesso_ao_colaborador(session, chapa, auth.OPERACAO_REMOVER)
                    if erro_acesso:
                        return jsonify({"erro": erro_acesso}), 403
                    liberadas = liberar_vagas(session, [chapa])
                else:
                    apagar_alocacao_de_indireto(session, [chapa])

                colaborador.TIPO_FUNÇÃO = tipo_funcao
                # login, e nao o nome completo: cabe melhor nas tabelas
                colaborador.TIPO_FUNÇÃO_ALTERADO_POR = (auth.usuario_logado() or {}).get("usuario")
                colaborador.TIPO_FUNÇÃO_ALTERADO_EM = datetime.now(timezone.utc)

            chapas_alocadas = chapas_alocadas_do_banco(session)
            dados_resposta_tipo = dados_tipo_funcao(colaborador)

        return jsonify({
            "sucesso": True,
            "mensagem": "Tipo de função atualizado." + texto_vagas_liberadas(liberadas),
            "vagas_liberadas": liberadas,
            "colaborador": {
                "chapa": chapa,
                "nome": colaborador.NOME or "",
                "tipo_funcao": colaborador.TIPO_FUNÇÃO or "",
                "alocado": chapa in chapas_alocadas,
                **dados_resposta_tipo,
            },
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] alterar_tipo_funcao_colaborador: {erro}")
        return jsonify({"erro": "Não foi possível atualizar o tipo de função."}), 500
    finally:
        session.close()


# ============================================================
# REMOVER COLABORADOR
# ============================================================

@app.route("/api/equipes/remover", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def remover_colaborador():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    composicao_id = dados.get("composicao_id")
    if not composicao_id:
        return jsonify({"erro": "Vaga não informada."}), 400

    session = SessionLocal()
    try:
        membro = (
            session.query(MembroEquipe)
            .options(
                joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe)
            )
            .filter(MembroEquipe.composicao_id == composicao_id)
            .first()
        )
        if not membro:
            return jsonify({"erro": "Não existe colaborador alocado nesta vaga."}), 404

        composicao = membro.composicao
        equipe_da_vaga = composicao.equipe if composicao else None
        usuario = auth.usuario_logado()

        # Folguista Extra e a unica remocao liberada para quem nao tem a
        # permissao REMOVER_ALOCACAO (ex.: usuarios nao administradores), mas
        # ainda precisa do vinculo. Qualquer outra vaga exige a checagem normal.
        if composicao and eh_extra(composicao):
            permitido = vaga_extra_no_escopo_de_escrita(usuario, equipe_da_vaga, composicao)
        else:
            permitido = auth.pode_realizar_operacao(
                usuario,
                auth.OPERACAO_REMOVER,
                equipe_da_vaga.BASE if equipe_da_vaga else None,
                tipo_equipe_da_vaga(composicao) if composicao else None,
                equipe_id=equipe_da_vaga.id if equipe_da_vaga else None,
                setor=composicao.SETOR if composicao else None,
            )

        if not permitido:
            return jsonify({
                "erro": "Seu acesso não cobre a base ou o tipo de equipe desta vaga."
            }), 403

        chapa = str(membro.CHAPA).strip()
        session.delete(membro)
        session.commit()

        return jsonify({
            "sucesso": True,
            "mensagem": "Colaborador removido com sucesso.",
            "chapa": chapa,
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_colaborador: {erro}")
        return jsonify({"erro": "Não foi possível remover o colaborador."}), 500
    finally:
        session.close()


# ============================================================
# EDITAR ALOCAÇÃO (TROCAR O COLABORADOR DE UMA VAGA OCUPADA)
# ============================================================
#
# Diferente de alocar/remover: aqui a vaga já está ocupada e o colaborador
# atual é substituído por outro, numa única operação. Pede a permissão
# EDITAR_ALOCACAO (não ALOCAR + REMOVER) e o vínculo com a vaga.

@app.route("/api/equipes/editar-alocacao", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def editar_alocacao():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    composicao_id = dados.get("composicao_id")
    chapa = str(dados.get("chapa", "")).strip()
    confirmar_transferencia = bool(dados.get("confirmar_transferencia"))

    if not composicao_id:
        return jsonify({"erro": "Vaga não informada."}), 400
    if not chapa:
        return jsonify({"erro": "CHAPA não informada."}), 400

    session = SessionLocal()
    try:
        with session.begin():
            # Sem joinedload aqui de proposito: FOR UPDATE com LEFT OUTER JOIN
            # (o que joinedload gera) da erro no Postgres ("FOR UPDATE cannot
            # be applied to the nullable side of an outer join") -- por isso
            # TODA troca de colaborador falhava com erro generico. equipe_id
            # e obrigatorio, entao o acesso a composicao.equipe mais abaixo
            # so faz um SELECT simples (lazy load), sem lock e sem problema.
            composicao = (
                session.query(ComposicaoEquipe)
                .filter(ComposicaoEquipe.id == composicao_id)
                .with_for_update()
                .first()
            )
            if not composicao:
                return jsonify({"erro": "Vaga não encontrada."}), 404

            membro_atual = (
                session.query(MembroEquipe)
                .filter(MembroEquipe.composicao_id == composicao_id)
                .first()
            )
            if not membro_atual:
                return jsonify({
                    "erro": "Esta vaga está livre. Use alocar em vez de editar."
                }), 400

            equipe_da_vaga = composicao.equipe
            if equipe_da_vaga is not None and not equipe_da_vaga.ATIVA:
                return jsonify({"erro": "Esta equipe está inativa."}), 400
            if not auth.pode_realizar_operacao(
                auth.usuario_logado(),
                auth.OPERACAO_EDITAR,
                equipe_da_vaga.BASE if equipe_da_vaga else None,
                tipo_equipe_da_vaga(composicao),
                equipe_id=equipe_da_vaga.id if equipe_da_vaga else None,
                setor=composicao.SETOR,
            ):
                return jsonify({
                    "erro": "Seu acesso não cobre a base ou o tipo de equipe desta vaga."
                }), 403

            if str(membro_atual.CHAPA).strip() == chapa:
                return jsonify({
                    "erro": "Este colaborador já está alocado nesta vaga."
                }), 400

            colaborador = (
                session.query(Colaborador)
                .filter(Colaborador.CHAPA == chapa)
                .first()
            )
            if not colaborador:
                return jsonify({"erro": "Colaborador não encontrado."}), 404

            if (colaborador.TIPO_FUNÇÃO or "").strip().upper() != "DIRETO":
                return jsonify({
                    "erro": "Este colaborador está marcado como indireto e não pode ser alocado."
                }), 400

            alocacao_existente = (
                session.query(MembroEquipe)
                .options(
                    joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe)
                )
                .filter(MembroEquipe.CHAPA == chapa)
                .first()
            )
            if alocacao_existente and not confirmar_transferencia:
                comp_atual = alocacao_existente.composicao
                equipe_atual = comp_atual.equipe if comp_atual else None
                return jsonify({
                    "conflito": True,
                    "erro": "Este colaborador já está alocado em outra equipe.",
                    "mensagem": "Este colaborador já está alocado em outra equipe.",
                    "alocacao_atual": {
                        "composicao_id": comp_atual.id if comp_atual else None,
                        "equipe_id": equipe_atual.id if equipe_atual else None,
                        "equipe": equipe_atual.PREFIXO if equipe_atual else "",
                        "base": equipe_atual.BASE if equipe_atual else "",
                        "tipo_equipe": tipo_equipe_da_vaga(comp_atual) if comp_atual else "",
                        "funcao_er": comp_atual.FUNÇÃO_ER if comp_atual else "",
                    },
                }), 409

            retirar_afastamento(colaborador)

            chapa_antiga = str(membro_atual.CHAPA).strip()
            session.delete(membro_atual)
            if alocacao_existente and confirmar_transferencia:
                session.delete(alocacao_existente)
            session.flush()

            session.add(MembroEquipe(composicao_id=composicao_id, CHAPA=chapa))

        return jsonify({
            "sucesso": True,
            "mensagem": "Alocação atualizada com sucesso.",
            "chapa_anterior": chapa_antiga,
            "colaborador": {
                "chapa": chapa,
                "nome": colaborador.NOME or "",
                "funcao": colaborador.FUNÇÃO or "",
            },
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Este colaborador já está alocado em outra equipe, ou a vaga já está ocupada."}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] editar_alocacao: {erro}")
        return jsonify({"erro": "Não foi possível editar a alocação."}), 500
    finally:
        session.close()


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
        "perfil": auth.normalizar_perfil(dados.get("perfil")),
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
            PERFIL=campos["perfil"],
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
        usuario.PERFIL = campos["perfil"]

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


# ============================================================
# API - PLANILHA DE USUÁRIOS (CRIAR/EDITAR EM LOTE)
# ============================================================
#
# Mesmo caminho das outras planilhas do sistema (baixar -> preencher ->
# prévia -> aplicar), com uma diferença: a planilha baixada já vem com os
# usuários de hoje preenchidos. É o MESMO arquivo para editar em lote (mexe
# na linha de quem já existe) e para cadastrar gente nova (acrescenta
# linhas no fim).
#
# NUNCA apaga ninguém: quem sumir da planilha fica exatamente como está.
# Para tirar o acesso de alguém, escreva NAO na coluna ATIVO; para excluir
# de vez, use o botão da lista de usuários.

COLUNA_USU_LOGIN = "USUARIO"
COLUNAS_PLANILHA_USUARIOS = (
    COLUNA_USU_LOGIN,
    "NOME",
    "NIVEL",
    "ATIVO",
    "RESPONSAVEL",
    "SENHA",
    "BASE",
    "TIPO_EQUIPE",
    "SETOR",
    "EQUIPE",
)

# USUARIO/NOME/NIVEL identificam e classificam a pessoa; sem uma delas a
# linha não dá pra interpretar. O resto é opcional: coluna ausente =
# "não mexe nesse campo"; coluna presente e vazia = "limpa esse campo".
COLUNAS_OBRIGATORIAS_USUARIOS = (COLUNA_USU_LOGIN, "NOME", "NIVEL")

COLUNA_POR_VINCULO = {
    auth.VINCULO_BASE: "BASE",
    auth.VINCULO_TIPO_EQUIPE: "TIPO_EQUIPE",
    auth.VINCULO_SETOR: "SETOR",
    auth.VINCULO_EQUIPE: "EQUIPE",
}

SEPARADOR_VINCULO_PLANILHA = " / "


def rotulo_equipe_vinculo(equipe):
    """Como a equipe aparece na coluna EQUIPE: mesmo formato do campo na
    tela de usuários (PREFIXO — BASE), pra quem preenche reconhecer."""
    return f"{equipe.PREFIXO or 'Equipe'} — {equipe.BASE or ''}".strip()


def _texto_celula(linha, coluna, colunas):
    """Texto limpo de uma célula, ou "" quando a coluna não existe/está
    vazia."""
    if coluna not in colunas:
        return ""
    valor = linha.get(colunas[coluna])
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return ""
    texto = str(valor).strip()
    # o pandas lê CHAPA/códigos numéricos como float ("123.0")
    return texto[:-2] if texto.endswith(".0") else texto


def _lista_da_celula(texto):
    """Vários valores numa célula só, separados por / ou ; — do jeito que a
    exportação escreve (BACABAL / ITAPECURU)."""
    if not texto:
        return []
    partes = [p.strip() for p in re.split(r"[/;]", texto)]
    return [p for p in dict.fromkeys(partes) if p]


VALORES_SIM = {"SIM", "S", "TRUE", "VERDADEIRO", "1", "X", "ATIVO"}
VALORES_NAO = {"NAO", "N", "FALSE", "FALSO", "0", "INATIVO"}


def _booleano_da_celula(texto):
    """SIM/NAO da coluna ATIVO. Devolve (valor, erro)."""
    normalizado = normalizar(texto)
    if normalizado in VALORES_SIM:
        return True, None
    if normalizado in VALORES_NAO:
        return False, None
    return None, f"ATIVO precisa ser SIM ou NAO (veio '{texto}')."


def _nivel_da_celula(texto):
    """Aceita tanto o código (SUPERVISOR) quanto o rótulo da tela
    (Supervisor). Devolve (nivel, erro)."""
    alvo = normalizar(texto)
    for nome, dados in auth.NIVEIS.items():
        if alvo in (normalizar(nome), normalizar(dados["rotulo"])):
            return nome, None
    validos = ", ".join(dados["rotulo"] for dados in auth.NIVEIS.values())
    return None, f"Nível '{texto}' não existe. Use um destes: {validos}."


def montar_planilha_usuarios(session):
    """1 linha por usuário, com os vínculos já resolvidos em texto. A coluna
    SENHA sai sempre vazia — o banco guarda só o hash, e em branco significa
    "mantém a senha atual" na hora de subir de volta."""
    usuarios = (
        session.query(Usuario)
        .options(joinedload(Usuario.vinculos))
        .order_by(Usuario.NOME)
        .all()
    )
    por_id = {u.id: u for u in usuarios}
    equipes_por_id = {
        str(e.id): rotulo_equipe_vinculo(e) for e in session.query(Equipe).all()
    }

    linhas = []
    for usuario in usuarios:
        vinculos = {}
        for vinculo in usuario.vinculos:
            vinculos.setdefault(vinculo.TIPO, []).append(vinculo.VALOR)

        def coluna_vinculo(tipo):
            valores = sorted(vinculos.get(tipo, []))
            if tipo == auth.VINCULO_EQUIPE:
                valores = [equipes_por_id.get(v, v) for v in valores]
            return SEPARADOR_VINCULO_PLANILHA.join(valores)

        responsavel = por_id.get(usuario.RESPONSAVEL_ID)

        linhas.append({
            COLUNA_USU_LOGIN: usuario.USUARIO,
            "NOME": usuario.NOME,
            "NIVEL": auth.NIVEIS.get(usuario.NIVEL, {}).get("rotulo", usuario.NIVEL),
            "ATIVO": "SIM" if usuario.ATIVO else "NAO",
            "RESPONSAVEL": responsavel.USUARIO if responsavel else "",
            "SENHA": "",
            "BASE": coluna_vinculo(auth.VINCULO_BASE),
            "TIPO_EQUIPE": coluna_vinculo(auth.VINCULO_TIPO_EQUIPE),
            "SETOR": coluna_vinculo(auth.VINCULO_SETOR),
            "EQUIPE": coluna_vinculo(auth.VINCULO_EQUIPE),
        })

    return pd.DataFrame(linhas, columns=list(COLUNAS_PLANILHA_USUARIOS))


def montar_aba_opcoes_usuarios(session):
    """Aba de consulta com TUDO que pode ser escrito em cada coluna: os
    níveis, os setores, e as bases/disciplinas/equipes que existem hoje no
    cadastro de vagas. Serve de cola pra quem preenche — a análise não lê
    esta aba."""
    equipes = session.query(Equipe).order_by(Equipe.BASE, Equipe.PREFIXO).all()

    valores = []
    for nome, dados in auth.NIVEIS.items():
        acima = auth.NIVEIS_DO_RESPONSAVEL.get(nome)
        observacao = (
            f"RESPONSAVEL precisa ser {auth.rotulos_dos_niveis(acima)}"
            if acima else "fica no topo — deixe RESPONSAVEL em branco"
        )
        if dados.get("ignora_vinculos"):
            observacao = "vê tudo — deixe as colunas de vínculo em branco"
        valores.append(("NIVEL", dados["rotulo"], observacao))

    for coluna in ("SETOR", "BASE", "TIPO_EQUIPE"):
        valores.append((coluna, auth.VALOR_TODOS, "sem restrição nesta coluna"))

    for setor in SETORES_NEGOCIO:
        valores.append(("SETOR", setor, "todas as equipes desse setor"))

    for base in sorted({(e.BASE or "").strip() for e in equipes if e.BASE}):
        valores.append(("BASE", base, "todas as equipes dessa base"))

    tipos = set()
    for equipe in equipes:
        tipos.update(tipos_da_equipe(equipe))
    for tipo in sorted(tipos):
        valores.append(("TIPO_EQUIPE", tipo, "todas as equipes dessa disciplina"))

    for equipe in equipes:
        valores.append(("EQUIPE", rotulo_equipe_vinculo(equipe), "só esta equipe"))

    valores.append(("ATIVO", "SIM ou NAO", "NAO tira o acesso sem apagar o cadastro"))
    valores.append((
        "SENHA",
        "(em branco)",
        "obrigatória só para usuário novo; em branco mantém a senha atual",
    ))

    return pd.DataFrame(valores, columns=["COLUNA", "VALOR ACEITO", "O QUE FAZ"])


def analisar_planilha_usuarios(arquivo, session):
    """Lê a planilha e monta o plano (criar/atualizar/ignoradas/erros) sem
    gravar nada. As MESMAS regras do formulário da tela valem aqui: nível
    válido, login único, senha mínima, hierarquia do responsável, só
    Administrador cria Administrador, e nunca zerar os Administradores
    ativos.
    """
    try:
        df = pd.read_excel(arquivo)
    except Exception as erro:
        raise ValueError(f"Não foi possível ler a planilha: {erro}")

    colunas = {str(c).strip().upper(): c for c in df.columns}
    faltando = [c for c in COLUNAS_OBRIGATORIAS_USUARIOS if c not in colunas]
    if faltando:
        raise ValueError(f"A planilha precisa das colunas {', '.join(faltando)}.")

    eu = auth.usuario_logado() or {}
    sou_administrador = bool(eu.get("ignora_vinculos"))

    existentes = {
        u.USUARIO.strip().upper(): u
        for u in session.query(Usuario).options(joinedload(Usuario.vinculos)).all()
    }
    equipes = session.query(Equipe).all()
    equipe_por_rotulo = {normalizar(rotulo_equipe_vinculo(e)): str(e.id) for e in equipes}
    equipe_por_id = {str(e.id): str(e.id) for e in equipes}

    plano = {"criar": [], "atualizar": [], "erros": [], "ignoradas": 0}
    logins_na_planilha = {}

    # quem a planilha vai deixar como Administrador ativo no fim, pra não
    # aplicar uma planilha que tranca todo mundo pra fora do sistema
    admins_ativos_depois = {
        login for login, u in existentes.items()
        if u.NIVEL == auth.NIVEL_ADMINISTRADOR and u.ATIVO
    }

    def registrar_erro(numero, login, mensagem):
        plano["erros"].append({"linha": numero, "usuario": login, "erro": mensagem})

    for indice, linha in df.iterrows():
        numero = int(indice) + 2
        login = _texto_celula(linha, COLUNA_USU_LOGIN, colunas)

        if not login and not _texto_celula(linha, "NOME", colunas):
            continue  # linha em branco no fim da planilha

        if not login:
            registrar_erro(numero, "", "USUARIO não informado.")
            continue

        chave = login.upper()
        if chave in logins_na_planilha:
            registrar_erro(
                numero, login,
                f"O usuário '{login}' já aparece na linha {logins_na_planilha[chave]}."
            )
            continue
        logins_na_planilha[chave] = numero

        nome = _texto_celula(linha, "NOME", colunas)
        if not nome:
            registrar_erro(numero, login, "NOME não informado.")
            continue

        nivel, problema = _nivel_da_celula(_texto_celula(linha, "NIVEL", colunas))
        if problema:
            registrar_erro(numero, login, problema)
            continue

        atual = existentes.get(chave)
        novo = atual is None

        ativo = True if novo else bool(atual.ATIVO)
        texto_ativo = _texto_celula(linha, "ATIVO", colunas)
        if texto_ativo:
            ativo, problema = _booleano_da_celula(texto_ativo)
            if problema:
                registrar_erro(numero, login, problema)
                continue
        elif "ATIVO" in colunas and novo:
            ativo = True

        senha = _texto_celula(linha, "SENHA", colunas)
        if novo and not senha:
            registrar_erro(numero, login, "Usuário novo precisa de SENHA.")
            continue
        if senha:
            problema_senha = auth.validar_senha(senha)
            if problema_senha:
                registrar_erro(numero, login, problema_senha)
                continue

        if nivel == auth.NIVEL_ADMINISTRADOR and not sou_administrador:
            if novo or atual.NIVEL != auth.NIVEL_ADMINISTRADOR:
                registrar_erro(
                    numero, login,
                    "Só um Administrador pode criar ou promover outro Administrador."
                )
                continue

        # vínculos: coluna ausente = mantém o que já está gravado;
        # coluna presente e vazia = limpa aquele vínculo
        vinculos = {}
        erro_vinculo = None
        for tipo, coluna in COLUNA_POR_VINCULO.items():
            if coluna not in colunas:
                if atual:
                    valores_atuais = [v.VALOR for v in atual.vinculos if v.TIPO == tipo]
                    if valores_atuais:
                        vinculos[tipo] = valores_atuais
                continue

            valores = _lista_da_celula(_texto_celula(linha, coluna, colunas))
            if tipo == auth.VINCULO_EQUIPE:
                convertidos = []
                for valor in valores:
                    id_equipe = equipe_por_id.get(valor) or equipe_por_rotulo.get(normalizar(valor))
                    if not id_equipe:
                        erro_vinculo = (
                            f"Equipe '{valor}' não encontrada. Use o formato da aba "
                            "Opções (PREFIXO — BASE)."
                        )
                        break
                    convertidos.append(id_equipe)
                valores = convertidos
            if erro_vinculo:
                break
            if valores:
                vinculos[tipo] = valores

        if erro_vinculo:
            registrar_erro(numero, login, erro_vinculo)
            continue

        if nivel == auth.NIVEL_ADMINISTRADOR:
            vinculos = {}

        login_responsavel = _texto_celula(linha, "RESPONSAVEL", colunas)
        niveis_aceitos = auth.NIVEIS_DO_RESPONSAVEL.get(nivel)

        if login_responsavel and not niveis_aceitos:
            registrar_erro(
                numero, login,
                f"{auth.NIVEIS[nivel]['rotulo']} fica no topo da hierarquia e não tem responsável."
            )
            continue
        if login_responsavel and login_responsavel.upper() == chave:
            registrar_erro(numero, login, "Um usuário não pode ser responsável por si mesmo.")
            continue

        item = {
            "linha": numero,
            "usuario": login,
            "nome": nome,
            "nivel": nivel,
            "nivel_rotulo": auth.NIVEIS[nivel]["rotulo"],
            "ativo": ativo,
            "senha": senha,
            "vinculos": vinculos,
            "responsavel": login_responsavel,
            "id": atual.id if atual else None,
        }

        # acompanha quantos Administradores ativos sobram depois da planilha
        if nivel == auth.NIVEL_ADMINISTRADOR and ativo:
            admins_ativos_depois.add(chave)
        else:
            admins_ativos_depois.discard(chave)

        if novo:
            plano["criar"].append(item)
            continue

        mudancas = []
        if atual.NOME != nome:
            mudancas.append({"campo": "Nome", "de": atual.NOME, "para": nome})
        if atual.NIVEL != nivel:
            mudancas.append({
                "campo": "Nível",
                "de": auth.NIVEIS.get(atual.NIVEL, {}).get("rotulo", atual.NIVEL),
                "para": auth.NIVEIS[nivel]["rotulo"],
            })
        if bool(atual.ATIVO) != ativo:
            mudancas.append({
                "campo": "Ativo",
                "de": "SIM" if atual.ATIVO else "NAO",
                "para": "SIM" if ativo else "NAO",
            })

        vinculos_atuais = {}
        for vinculo in atual.vinculos:
            vinculos_atuais.setdefault(vinculo.TIPO, []).append(vinculo.VALOR)
        for tipo, coluna in COLUNA_POR_VINCULO.items():
            antes = sorted(vinculos_atuais.get(tipo, []))
            depois = sorted(vinculos.get(tipo, []))
            if antes != depois:
                mudancas.append({
                    "campo": coluna,
                    "de": SEPARADOR_VINCULO_PLANILHA.join(antes) or "—",
                    "para": SEPARADOR_VINCULO_PLANILHA.join(depois) or "—",
                })

        responsavel_atual = ""
        if atual.RESPONSAVEL_ID:
            for u in existentes.values():
                if u.id == atual.RESPONSAVEL_ID:
                    responsavel_atual = u.USUARIO
                    break
        if (responsavel_atual or "").upper() != (login_responsavel or "").upper():
            mudancas.append({
                "campo": "Responde a",
                "de": responsavel_atual or "—",
                "para": login_responsavel or "—",
            })

        if senha:
            mudancas.append({"campo": "Senha", "de": "—", "para": "(nova senha)"})

        if not mudancas:
            plano["ignoradas"] += 1
            continue

        if atual.NIVEL == auth.NIVEL_ADMINISTRADOR and not sou_administrador:
            registrar_erro(numero, login, "Só um Administrador pode alterar outro Administrador.")
            continue

        item["mudancas"] = mudancas
        plano["atualizar"].append(item)

    # o responsável pode estar sendo criado na MESMA planilha, então esta
    # checagem roda depois de conhecer todas as linhas
    niveis_planejados = {
        item["usuario"].upper(): item["nivel"]
        for item in plano["criar"] + plano["atualizar"]
    }
    for item in plano["criar"] + plano["atualizar"]:
        login_responsavel = item["responsavel"]
        if not login_responsavel:
            continue

        chave_responsavel = login_responsavel.upper()
        nivel_responsavel = niveis_planejados.get(chave_responsavel)
        if nivel_responsavel is None:
            existente = existentes.get(chave_responsavel)
            nivel_responsavel = existente.NIVEL if existente else None

        if nivel_responsavel is None:
            registrar_erro(
                item["linha"], item["usuario"],
                f"Responsável '{login_responsavel}' não existe nem está sendo criado nesta planilha."
            )
            continue

        aceitos = auth.NIVEIS_DO_RESPONSAVEL.get(item["nivel"], ())
        if nivel_responsavel not in aceitos:
            registrar_erro(
                item["linha"], item["usuario"],
                f"O responsável de um {auth.NIVEIS[item['nivel']]['rotulo']} precisa ser "
                f"do nível {auth.rotulos_dos_niveis(aceitos)}."
            )

    if plano["erros"]:
        # com erro nada é aplicado, então nem vale checar o resto
        return plano

    if not admins_ativos_depois:
        plano["erros"].append({
            "linha": 0,
            "usuario": "",
            "erro": "Esta planilha deixaria o sistema sem nenhum Administrador ativo.",
        })

    meu_login = (eu.get("usuario") or "").upper()
    for item in plano["atualizar"]:
        if item["usuario"].upper() != meu_login:
            continue
        if item["nivel"] != auth.NIVEL_ADMINISTRADOR or not item["ativo"]:
            if existentes.get(meu_login) and existentes[meu_login].NIVEL == auth.NIVEL_ADMINISTRADOR:
                plano["erros"].append({
                    "linha": item["linha"],
                    "usuario": item["usuario"],
                    "erro": "Você não pode remover o seu próprio acesso de Administrador.",
                })

    return plano


@app.route("/api/usuarios/planilha", methods=["GET"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def baixar_planilha_usuarios():
    """Planilha com os usuários de hoje + uma aba de Opções com tudo que
    pode ser preenchido em cada coluna."""
    session = SessionLocal()
    try:
        df_usuarios = montar_planilha_usuarios(session)
        df_opcoes = montar_aba_opcoes_usuarios(session)

        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df_usuarios.to_excel(writer, index=False, sheet_name="Usuários")
            planilhas_estilo.estilizar_aba(
                writer.sheets["Usuários"],
                editaveis=list(COLUNAS_PLANILHA_USUARIOS),
                validacoes={
                    "NIVEL": [dados["rotulo"] for dados in auth.NIVEIS.values()],
                    "ATIVO": ["SIM", "NAO"],
                },
                largura_minima=14,
                largura_maxima=52,
            )

            df_opcoes.to_excel(writer, index=False, sheet_name="Opções")
            planilhas_estilo.estilizar_aba(
                writer.sheets["Opções"], consulta=True, largura_maxima=60
            )

            planilhas_estilo.adicionar_instrucoes(
                writer.book,
                "Planilha de usuários",
                [
                    ("Para que serve", "Editar os usuários de hoje e cadastrar novos, de uma vez. Uma linha por usuário."),
                    ("Editar", "Mude a linha de quem já existe. Coluna em branco limpa aquele campo (por exemplo, um vínculo); SENHA em branco mantém a senha atual."),
                    ("Cadastrar", "Acrescente uma linha no fim com USUARIO, NOME, NIVEL e SENHA (obrigatória para usuário novo, mínimo de 6 caracteres)."),
                    ("Nunca apaga", "Quem sumir da planilha continua como está. Para tirar o acesso, escreva NAO em ATIVO; para excluir de vez, use o botão na tela de Usuários."),
                    ("NIVEL e RESPONSAVEL", "Escolha o nível na lista. RESPONSAVEL é o login do superior direto (Supervisor responde a Coordenador ou Gerente, Coordenador a Gerente)."),
                    ("Vínculos", "BASE, TIPO_EQUIPE, SETOR e EQUIPE dizem o que a pessoa enxerga. Vários valores na mesma célula separados por \" / \". A aba Opções lista tudo que pode ser usado."),
                    ("Antes de aplicar", "Envie o arquivo na tela de Usuários: o sistema mostra uma prévia e só grava quando você confirmar."),
                ],
            )

        buffer.seek(0)
        return send_file(
            buffer,
            mimetype=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
            as_attachment=True,
            download_name="usuarios.xlsx",
        )
    except Exception as erro:
        print(f"[ERRO] baixar_planilha_usuarios: {erro}")
        return jsonify({"erro": "Não foi possível gerar a planilha de usuários."}), 500
    finally:
        session.close()


@app.route("/api/usuarios/planilha/previa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def prever_planilha_usuarios():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        return jsonify(analisar_planilha_usuarios(arquivo, session))
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        print(f"[ERRO] prever_planilha_usuarios: {erro}")
        return jsonify({"erro": "Não foi possível analisar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/usuarios/planilha/aplicar", methods=["POST"])
@exige_permissao(auth.GERENCIAR_USUARIOS)
def aplicar_planilha_usuarios():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        # reanalisa no momento de aplicar (o banco pode ter mudado desde a
        # prévia), mesmo padrão da planilha de alocações
        plano = analisar_planilha_usuarios(arquivo, session)

        if plano["erros"]:
            return jsonify({
                "erro": "A planilha tem linhas com problema. Corrija antes de aplicar.",
                "plano": plano,
            }), 400

        # 1ª passada: cria e atualiza todo mundo, sem tocar no responsável —
        # ele pode estar sendo criado nesta mesma planilha
        por_login = {}
        for item in plano["criar"]:
            usuario = Usuario(
                USUARIO=item["usuario"],
                NOME=item["nome"],
                NIVEL=item["nivel"],
                ATIVO=item["ativo"],
                SENHA_HASH=auth.gerar_hash_senha(item["senha"]),
            )
            session.add(usuario)
            session.flush()
            auth.substituir_vinculos(session, usuario, item["vinculos"])
            por_login[item["usuario"].upper()] = usuario

        for item in plano["atualizar"]:
            usuario = session.query(Usuario).filter(Usuario.id == item["id"]).first()
            if not usuario:
                continue
            usuario.NOME = item["nome"]
            usuario.NIVEL = item["nivel"]
            usuario.ATIVO = item["ativo"]
            if item["ativo"]:
                usuario.PENDENTE = False
            if item["senha"]:
                usuario.SENHA_HASH = auth.gerar_hash_senha(item["senha"])
            auth.substituir_vinculos(session, usuario, item["vinculos"])
            por_login[item["usuario"].upper()] = usuario

        session.flush()

        # 2ª passada: liga cada um ao responsável já com todos existindo
        for item in plano["criar"] + plano["atualizar"]:
            usuario = por_login.get(item["usuario"].upper())
            if not usuario:
                continue

            if not item["responsavel"]:
                usuario.RESPONSAVEL_ID = None
                continue

            chave = item["responsavel"].upper()
            responsavel = por_login.get(chave)
            if not responsavel:
                responsavel = (
                    session.query(Usuario)
                    .filter(func.upper(Usuario.USUARIO) == chave)
                    .first()
                )
            usuario.RESPONSAVEL_ID = responsavel.id if responsavel else None

        session.commit()

        # trocar a senha derruba as sessões abertas, menos a de quem trocou a própria
        eu = auth.usuario_logado()
        for item in plano["atualizar"]:
            if item["senha"] and item["id"] == eu["id"]:
                auth.registrar_login(por_login[item["usuario"].upper()])

        return jsonify({
            "sucesso": True,
            "criados": len(plano["criar"]),
            "atualizados": len(plano["atualizar"]),
            "ignoradas": plano["ignoradas"],
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Algum login ficou repetido ao aplicar. Confira a planilha."}), 400
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] aplicar_planilha_usuarios: {erro}")
        return jsonify({"erro": "Não foi possível aplicar a planilha de usuários."}), 500
    finally:
        session.close()


@app.route("/api/minha-senha", methods=["PUT"])
@auth.exige_login
def trocar_propria_senha():
    """Qualquer pessoa logada pode trocar a propria senha, informando a atual.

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

        if not usuario or not auth.senha_confere(usuario, senha_atual):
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


# ============================================================
# STATUS
# ============================================================

@app.route("/api/status")
def status():
    return jsonify({
        "status": "online",
        "aplicacao": "Gerenciador de Equipes",
    })


# ============================================================
# EXECUÇÃO
# ============================================================

# Rodar `python app.py` aqui sobe SÓ a API (o Vercel não usa este bloco —
# ele importa `app` via api/index.py). Serve para testar rotas /api/* na mão
# ou apontar o frontend local (`npm run dev`) pra cá; a tela completa em si
# (HTML/JS compilado) não é servida por este processo, ver vercel.json.
if __name__ == "__main__":
    print()
    print("=" * 60)
    print("GERENCIADOR DE EQUIPES (API local)")
    print("=" * 60)
    print("API: http://127.0.0.1:5000/api/status")
    print("=" * 60)
    print()

    # servidor de desenvolvimento do Flask: só para uso local, em produção
    # quem roda a API é a Vercel
    app.run(host="127.0.0.1", port=5000)
