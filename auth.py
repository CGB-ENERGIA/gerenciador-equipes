"""Login, niveis de acesso e vinculos.

Separado das rotas para deixar claro o que e regra de permissao e o que e
regra de negocio das equipes.

COMO FUNCIONA
-------------
- Cada usuario tem um NIVEL, e o nivel e um conjunto de PERMISSOES.
  Quem pode o que esta em NIVEIS, logo abaixo — e o unico lugar a mexer
  para criar ou alterar um nivel.
- Alem do nivel, o usuario tem VINCULOS: pares TIPO/VALOR que dizem sobre
  QUAIS equipes ele age (base, setor, supervisor ou coordenador). Nivel diz
  "o que pode fazer"; vinculo diz "com quais dados".
- ADMINISTRADOR ignora vinculos: enxerga tudo.
"""

import hashlib
import secrets
from functools import wraps

from flask import g, jsonify, session
from sqlalchemy.orm import joinedload
from werkzeug.security import check_password_hash, generate_password_hash

from database.database import SessionLocal
from database.models import NivelPermissao, Usuario, VinculoUsuario


# ============================================================
# PERMISSÕES
# ============================================================

# Cada permissao e uma acao que a tela oferece. Para criar um nivel novo,
# monte uma combinacao destas em NIVEIS.
VER_RESUMO = "ver_resumo"
VER_EQUIPES = "ver_equipes"
VER_INDIRETOS = "ver_indiretos"        # abrir a tela de Indiretos (leitura)
ALOCAR = "alocar"                 # colocar colaborador numa vaga
EDITAR_ALOCACAO = "editar_alocacao"    # trocar o colaborador de uma vaga ocupada
REMOVER_ALOCACAO = "remover_alocacao"  # tirar colaborador de uma vaga
GERENCIAR_VAGAS = "gerenciar_vagas"   # criar/editar equipes e vagas, planilha
GERENCIAR_USUARIOS = "gerenciar_usuarios"
GERENCIAR_COLABORADORES = "gerenciar_colaboradores"  # atualizar cadastro por planilha
# Controle de Jornada e Horas Extras (quem a pessoa vê e grava: jornada/jornada_escopo.py)
VER_JORNADA = "ver_jornada"
EDITAR_ESCALA = "editar_escala"            # ajustes de dia, escala e chaves por pessoa/equipe
CONFIGURAR_JORNADA = "configurar_jornada"  # tipos de equipe, quadro, ciclos, feriados, apagar
VER_HORAS_EXTRAS = "ver_horas_extras"
GERENCIAR_HORAS_EXTRAS = "gerenciar_horas_extras"  # cargas, filiação e sincronização

TODAS_PERMISSOES = (
    VER_RESUMO,
    VER_EQUIPES,
    VER_INDIRETOS,
    ALOCAR,
    EDITAR_ALOCACAO,
    REMOVER_ALOCACAO,
    GERENCIAR_VAGAS,
    GERENCIAR_USUARIOS,
    GERENCIAR_COLABORADORES,
    VER_JORNADA,
    EDITAR_ESCALA,
    CONFIGURAR_JORNADA,
    VER_HORAS_EXTRAS,
    GERENCIAR_HORAS_EXTRAS,
)

# o que Gerente, Coordenador e Supervisor podem por padrão
_PERMISSOES_DE_LIDERANCA = (
    VER_RESUMO, VER_EQUIPES, VER_INDIRETOS, ALOCAR, EDITAR_ALOCACAO, REMOVER_ALOCACAO,
    VER_JORNADA, EDITAR_ESCALA, VER_HORAS_EXTRAS,
)

NIVEL_ADMINISTRADOR = "ADMINISTRADOR"
NIVEL_GERENTE = "GERENTE"
NIVEL_COORDENADOR = "COORDENADOR"
NIVEL_SUPERVISOR = "SUPERVISOR"
NIVEL_VISUALIZADOR = "VISUALIZADOR"

# o Visualizador vê as telas e extrai os dados. Mesmo que a tela de níveis
# marque outra coisa, ele nunca passa disto (ver descrever_sessao) e o servidor
# recusa qualquer gravação dele (rotas/acesso.py, exigir_sessao)
PERMISSOES_DE_CONSULTA = (
    VER_RESUMO, VER_EQUIPES, VER_INDIRETOS, VER_JORNADA, VER_HORAS_EXTRAS,
)

# Niveis que ficam acima do Supervisor na hierarquia e herdam escopo dos
# Supervisores abaixo deles (ver escopo_efetivo). Nao tem vinculo proprio.
NIVEIS_HIERARQUICOS = (NIVEL_GERENTE, NIVEL_COORDENADOR)

# Niveis que cada um destes pode escolher como RESPONSAVEL_ID (o superior
# direto): um Coordenador responde a um Gerente; um Supervisor a um
# Coordenador ou direto a um Gerente (equipes sem coordenador). Gerente nao
# tem responsavel (topo da arvore). O escopo herdado segue a arvore do jeito
# que ela estiver (ver _supervisores_subordinados).
NIVEIS_DO_RESPONSAVEL = {
    NIVEL_COORDENADOR: (NIVEL_GERENTE,),
    NIVEL_SUPERVISOR: (NIVEL_COORDENADOR, NIVEL_GERENTE),
}


def rotulos_dos_niveis(niveis):
    return " ou ".join(NIVEIS[nivel]["rotulo"] for nivel in niveis)

# ------------------------------------------------------------
# NIVEIS
# ------------------------------------------------------------
# Os demais niveis entram aqui quando as regras forem definidas: basta uma
# linha nova com o nome e a lista de permissoes. A tela de usuarios le esta
# tabela, entao um nivel novo aparece no formulario sem precisar mexer no
# frontend.
#
# O nivel antigo "MESTRE" foi renomeado para "ADMINISTRADOR" (codigo e banco
# — ver migrations/006_renomear_mestre_para_administrador.sql). O nivel
# "ANALISTA" foi descontinuado (nenhum usuario real o usava) em favor da
# hierarquia Gerente -> Coordenador -> Supervisor (migrations/008).
NIVEIS = {
    NIVEL_ADMINISTRADOR: {
        "rotulo": "Administrador",
        "descricao": "Acesso total, inclusive ao cadastro de usuários.",
        "permissoes": set(TODAS_PERMISSOES),
        "ignora_vinculos": True,
    },
    NIVEL_GERENTE: {
        "rotulo": "Gerente",
        "descricao": (
            "Aloca, troca e remove colaboradores em todas as equipes e "
            "bases dos Coordenadores sob sua responsabilidade (e dos "
            "Supervisores deles)."
        ),
        "permissoes": set(_PERMISSOES_DE_LIDERANCA),
        "ignora_vinculos": False,
    },
    NIVEL_COORDENADOR: {
        "rotulo": "Coordenador",
        "descricao": (
            "Aloca, troca e remove colaboradores em todas as equipes e "
            "bases dos Supervisores sob sua responsabilidade."
        ),
        "permissoes": set(_PERMISSOES_DE_LIDERANCA),
        "ignora_vinculos": False,
    },
    NIVEL_SUPERVISOR: {
        "rotulo": "Supervisor",
        "descricao": (
            "Visualiza o resumo e as equipes; aloca, troca e remove "
            "colaboradores nas equipes vinculadas a ele."
        ),
        "permissoes": set(_PERMISSOES_DE_LIDERANCA),
        "ignora_vinculos": False,
    },
    NIVEL_VISUALIZADOR: {
        "rotulo": "Visualizador",
        "descricao": (
            "Só consulta: vê as telas e exporta os dados (tudo, se não tiver vínculo), "
            "sem alterar nada e sem ver observações, justificativas nem desligamentos."
        ),
        "permissoes": set(PERMISSOES_DE_CONSULTA),
        "ignora_vinculos": False,
    },
}

# O Administrador sempre tem acesso total — nao pode ser personalizado pela
# tela de niveis (senao dá pra alguem se trancar fora do proprio sistema).
NIVEIS_PERMISSOES_FIXAS = {NIVEL_ADMINISTRADOR}

# So o Administrador tem, mesmo que apareca gravada para outro nivel: a aba
# "Carga da base" das Horas Extras muda a base de todo mundo.
PERMISSOES_SO_DO_ADMINISTRADOR = {GERENCIAR_HORAS_EXTRAS}


# ============================================================
# VÍNCULOS
# ============================================================

VINCULO_BASE = "BASE"
VINCULO_TIPO_EQUIPE = "TIPO_EQUIPE"
VINCULO_SETOR = "SETOR"
VINCULO_EQUIPE = "EQUIPE"          # id de uma equipe especifica
# setor da tela de Indiretos (ADMINISTRATIVO, FROTA, ...) onde a conta ve,
# aloca e remove, junto com a base do vinculo (ver indireto_no_escopo). Nao e o
# SETOR das equipes (GSTC/GOMAN), mas conta como escopo da conta.
VINCULO_SETOR_INDIRETO = "SETOR_INDIRETO"

# SUPERVISOR e COORDENADOR existiram aqui como vinculo (texto livre) antes da
# hierarquia Gerente -> Coordenador -> Supervisor existir. Esse laco agora e
# RESPONSAVEL_ID (o campo "Responde a" na tela, ver escopo_efetivo) — manter
# os dois de pe causava confusao (um Supervisor ligado ao Coordenador pelo
# vinculo errado, e nao pelo responsavel, ficava fora do escopo dele). Nao
# recriar um vinculo chamado "Coordenador"/"Supervisor": quem manda nisso e
# RESPONSAVEL_ID.
#
# BASE e TIPO_EQUIPE sao obrigatorios para enxergar/agir numa vaga (ver
# pode_atuar_na_base_e_tipo). SETOR e EQUIPE sao filtros OPCIONAIS que so
# entram em vigor quando o usuario tem aquele vinculo cadastrado — sem ele, a
# dimensao correspondente nao restringe nada, pra nao quebrar quem so usa
# BASE+TIPO_EQUIPE. O valor de SETOR casa com o campo SETOR da vaga (editavel
# na tela de vagas e na planilha de equipes, ver ComposicaoEquipe.SETOR).
# "TODOS" numa dimensao libera ela inteira e ainda conta como vinculo: e o
# jeito de dar a alguem a empresa toda sem o nivel de Administrador (sem
# vinculo nenhum a conta nao ve nada, ver descrever_sessao).
VALOR_TODOS = "TODOS"
VINCULOS_COM_TODOS = (VINCULO_BASE, VINCULO_TIPO_EQUIPE, VINCULO_SETOR, VINCULO_SETOR_INDIRETO)

TIPOS_VINCULO = {
    VINCULO_BASE: "Base",
    VINCULO_TIPO_EQUIPE: "Tipo de equipe",
    VINCULO_SETOR: "Setor",
    VINCULO_EQUIPE: "Equipe específica",
    VINCULO_SETOR_INDIRETO: "Setor de indiretos",
}

# Identificadores de operacao usados por pode_realizar_operacao — nao sao
# vinculo (isso e "o que fazer", nao "sobre qual equipe"). O que cada nivel
# pode fazer e a PERMISSAO correspondente (ver PERMISSAO_POR_OPERACAO),
# editavel na tela de Usuarios > Niveis de acesso.
OPERACAO_ALOCAR = "ALOCAR"
OPERACAO_EDITAR = "EDITAR"
OPERACAO_REMOVER = "REMOVER"

PERMISSAO_POR_OPERACAO = {
    OPERACAO_ALOCAR: ALOCAR,
    OPERACAO_EDITAR: EDITAR_ALOCACAO,
    OPERACAO_REMOVER: REMOVER_ALOCACAO,
}


# ============================================================
# SENHAS
# ============================================================

def gerar_hash_senha(senha):
    """A senha nunca e guardada: so este hash vai para o banco."""
    return generate_password_hash(senha)


def senha_confere(usuario, senha):
    if not usuario or not usuario.SENHA_HASH:
        return False
    return check_password_hash(usuario.SENHA_HASH.removeprefix(PREFIXO_TEMPORARIA), senha)


# Senha definida pelo Administrador no reset: vale para entrar, mas a conta só
# consegue cadastrar a senha nova. A marca vai no próprio campo do hash, então
# qualquer gravação normal de senha a apaga (e não precisa de coluna nova).
PREFIXO_TEMPORARIA = "temporaria$"

# sem 0/O, 1/l/I: a senha é ditada ou copiada à mão
ALFABETO_TEMPORARIA = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TAMANHO_TEMPORARIA = 10


def gerar_senha_temporaria():
    return "".join(secrets.choice(ALFABETO_TEMPORARIA) for _ in range(TAMANHO_TEMPORARIA))


def senha_e_temporaria(usuario):
    return (usuario.SENHA_HASH or "").startswith(PREFIXO_TEMPORARIA)


SENHA_MINIMA = 6


def validar_senha(senha):
    """Devolve a mensagem de erro, ou None se a senha serve."""
    if not senha or len(senha) < SENHA_MINIMA:
        return f"A senha precisa de pelo menos {SENHA_MINIMA} caracteres."
    return None


# ============================================================
# SESSÃO
# ============================================================

CHAVE_SESSAO = "usuario_id"
CHAVE_MARCA_SENHA = "marca_senha"


def marca_da_senha(senha_hash):
    """Resumo da senha atual, guardado no cookie ao entrar. Trocar a senha muda
    o hash e, com ele, a marca: toda sessão aberta antes deixa de valer."""
    return hashlib.sha256((senha_hash or "").encode()).hexdigest()[:16]


def registrar_login(usuario):
    session.clear()
    session[CHAVE_SESSAO] = usuario.id
    session[CHAVE_MARCA_SENHA] = marca_da_senha(usuario.SENHA_HASH)
    session.permanent = True


def encerrar_sessao():
    session.clear()


def usuario_logado():
    """Usuario da requisicao atual, ou None. Fica em cache no g."""
    if "usuario_atual" in g:
        return g.usuario_atual

    g.usuario_atual = None
    usuario_id = session.get(CHAVE_SESSAO)

    if usuario_id is not None:
        sessao_banco = SessionLocal()
        try:
            usuario = (
                sessao_banco.query(Usuario)
                .options(joinedload(Usuario.vinculos))
                .filter(Usuario.id == usuario_id)
                .first()
            )
            # usuario apagado, desativado ou com a senha trocada depois de
            # entrar perde o acesso
            if (
                usuario
                and usuario.ATIVO
                and session.get(CHAVE_MARCA_SENHA) == marca_da_senha(usuario.SENHA_HASH)
            ):
                g.usuario_atual = descrever_sessao(usuario, sessao_banco)
        finally:
            sessao_banco.close()

    return g.usuario_atual


def _permissoes_customizadas(session, nivel):
    """Permissoes gravadas na tela de niveis para este nivel, ou None se ele
    nunca foi personalizado (nesse caso usa o padrao do codigo)."""
    linhas = (
        session.query(NivelPermissao.PERMISSAO)
        .filter(NivelPermissao.NIVEL == nivel)
        .all()
    )
    if not linhas:
        return None
    return {linha[0] for linha in linhas}


def permissoes_de_todos_os_niveis(session=None):
    """{nivel: permissoes} de todos os niveis, com uma consulta so."""
    gravadas = {}
    if session is not None:
        for nivel, permissao in session.query(
            NivelPermissao.NIVEL, NivelPermissao.PERMISSAO
        ).all():
            gravadas.setdefault(nivel, set()).add(permissao)
    return {
        nivel: gravadas.get(nivel) or set(dados.get("permissoes", ()))
        for nivel, dados in NIVEIS.items()
    }


def permissoes_do_nivel(nivel, session=None):
    """Permissoes de um nivel: personalizadas (se existirem no banco) ou o
    padrao do codigo. 'session' e opcional de proposito — sem ela (como nos
    testes unitarios) a funcao nunca toca o banco, so devolve o padrao."""
    if session is not None:
        personalizado = _permissoes_customizadas(session, nivel)
        if personalizado is not None:
            return personalizado if nivel in NIVEIS_PERMISSOES_FIXAS else personalizado - PERMISSOES_SO_DO_ADMINISTRADOR

    return set(NIVEIS.get(nivel, {}).get("permissoes", ()))


def substituir_permissoes_nivel(session, nivel, permissoes):
    """Grava o conjunto completo de permissoes desejado para um nivel.

    Levanta ValueError se o nivel nao existe ou se e o Administrador
    (permissoes fixas, ver NIVEIS_PERMISSOES_FIXAS).
    """
    if nivel not in NIVEIS:
        raise ValueError("Nível de acesso inválido.")
    if nivel in NIVEIS_PERMISSOES_FIXAS:
        raise ValueError("As permissões deste nível não podem ser alteradas.")

    validas = {p for p in (permissoes or []) if p in TODAS_PERMISSOES} - PERMISSOES_SO_DO_ADMINISTRADOR
    if not validas:
        # sem nenhuma linha gravada o nivel volta ao padrao do codigo: gravar
        # "nada" devolveria as permissoes em vez de tirar
        raise ValueError("O nível precisa de ao menos uma permissão.")

    session.query(NivelPermissao).filter(NivelPermissao.NIVEL == nivel).delete()
    for permissao in validas:
        session.add(NivelPermissao(NIVEL=nivel, PERMISSAO=permissao))


def _supervisores_subordinados(session, usuario_id, visitados=None):
    """Todos os usuarios NIVEL_SUPERVISOR alcancaveis a partir de usuario_id
    descendo a arvore de RESPONSAVEL_ID (Gerente -> Coordenador -> Supervisor).

    'visitados' evita loop infinito se alguem cadastrar um ciclo por engano
    (ex.: A responde a B e B responde a A).
    """
    visitados = visitados if visitados is not None else set()
    if usuario_id in visitados:
        return []
    visitados.add(usuario_id)

    filhos = (
        session.query(Usuario)
        .options(joinedload(Usuario.vinculos))
        .filter(Usuario.RESPONSAVEL_ID == usuario_id)
        .all()
    )

    supervisores = []
    for filho in filhos:
        if filho.NIVEL == NIVEL_SUPERVISOR:
            supervisores.append(filho)
        else:
            supervisores.extend(_supervisores_subordinados(session, filho.id, visitados))
    return supervisores


def _vinculos_por_tipo(pessoa):
    """Os vinculos de UMA conta no formato {TIPO: [valores]}."""
    agrupados = {}
    for vinculo in pessoa.vinculos:
        agrupados.setdefault(vinculo.TIPO, []).append(vinculo.VALOR)
    return {tipo: sorted(set(valores)) for tipo, valores in agrupados.items()}


def escopos_efetivos(session, usuario):
    """Para GERENTE/COORDENADOR: a LISTA de escopos que ele herda — o vinculo
    proprio da conta, mais o vinculo de CADA Supervisor abaixo dele na
    hierarquia (RESPONSAVEL_ID), cada um separado.

    Separado, e nao somado, de proposito. Juntar tudo num escopo so misturava
    as dimensoes de pessoas diferentes e criava combinacoes que ninguem tem:
    a RAFAELA (Coordenadora) tinha o GABRIEL em PRES DUTRA/CONSTRUÇÃO e o
    RAFAEL em PRES DUTRA + BARRA DO CORDA/PODA+LINHA VIVA+TAT; a soma virava
    bases={PRES DUTRA, BARRA DO CORDA} x tipos={CONSTRUÇÃO, PODA, LINHA VIVA,
    TAT}, e ela passava a ver a CONSTRUÇÃO de Barra do Corda, que nao e de
    nenhum dos dois. Agora vale a regra certa: ela ve o que o GABRIEL ve, OU
    o que o RAFAEL ve, OU o que o vinculo da propria conta dela cobre.

    Contas sem nenhum vinculo entram como escopo vazio e nao cobrem nada
    (ver pode_atuar_na_base_e_tipo) — nao viram curinga.
    """
    pessoas = [usuario] + _supervisores_subordinados(session, usuario.id)
    return [_vinculos_por_tipo(pessoa) for pessoa in pessoas]


def escopo_efetivo(session, usuario):
    """A uniao dos escopos acima, num dicionario so. Serve para MOSTRAR na
    tela de Usuarios o alcance de um Gerente/Coordenador de forma legivel —
    quem decide o que ele ve e escopos_efetivos, nao isto aqui.
    """
    return _uniao_dos_escopos(escopos_efetivos(session, usuario))


def _uniao_dos_escopos(escopos):
    uniao = {}
    for escopo in escopos:
        for tipo, valores in escopo.items():
            uniao.setdefault(tipo, set()).update(valores)
    # TODOS já cobre o resto: listar as bases junto só repete
    for tipo, valores in uniao.items():
        if VALOR_TODOS in valores:
            uniao[tipo] = {VALOR_TODOS}

    resultado = {
        VINCULO_BASE: sorted(uniao.get(VINCULO_BASE, ())),
        VINCULO_TIPO_EQUIPE: sorted(uniao.get(VINCULO_TIPO_EQUIPE, ())),
    }
    for tipo in (VINCULO_SETOR, VINCULO_EQUIPE, VINCULO_SETOR_INDIRETO):
        if uniao.get(tipo):
            resultado[tipo] = sorted(uniao[tipo])
    return resultado


def descrever_usuario(usuario, incluir_vinculos=True, session=None):
    """Formato que vai para a tela e para as checagens de permissao."""
    dados = {
        "id": usuario.id,
        "usuario": usuario.USUARIO,
        "nome": usuario.NOME,
        "nivel": usuario.NIVEL,
        "nivel_rotulo": NIVEIS.get(usuario.NIVEL, {}).get("rotulo", usuario.NIVEL),
        "ativo": bool(usuario.ATIVO),
        "pendente": bool(usuario.PENDENTE),
        "permissoes": sorted(permissoes_do_nivel(usuario.NIVEL, session)),
        "ignora_vinculos": bool(
            NIVEIS.get(usuario.NIVEL, {}).get("ignora_vinculos", False)
        ),
        "responsavel_id": usuario.RESPONSAVEL_ID,
        "responsavel_nome": usuario.responsavel.NOME if usuario.responsavel else None,
        "chapa": usuario.CHAPA,
        "trocar_senha": senha_e_temporaria(usuario),
    }
    dados["ve_motivo"] = pode_ver_motivo_fora_de_operacao(dados)
    # só os da própria conta: é o que o formulário de edição mostra e grava.
    # Em Gerente/Coordenador, "vinculos" é a soma com os de quem responde a
    # ele (só para exibir); gravar a soma prenderia na conta o vínculo dos
    # supervisores, mesmo depois que eles saíssem.
    if incluir_vinculos:
        dados["vinculos_proprios"] = _vinculos_por_tipo(usuario)

    if incluir_vinculos:
        if usuario.NIVEL in NIVEIS_HIERARQUICOS and session is not None:
            # Gerente/Coordenador herda o escopo de cada Supervisor abaixo
            # dele, alem do vinculo da propria conta. 'escopos' e o que vale
            # na checagem (um por pessoa, avaliados em OU); 'vinculos' e a
            # soma deles, so para exibir na tela. Ver escopos_efetivos.
            dados["escopos"] = escopos_efetivos(session, usuario)
            dados["vinculos"] = escopo_efetivo(session, usuario)
        else:
            dados["vinculos"] = _vinculos_por_tipo(usuario)

    return dados


def descrever_usuarios(session, usuarios):
    """descrever_usuario para a lista inteira de uma vez (tela de Usuários).

    Chamar descrever_usuario conta por conta fazia uma consulta de permissões
    por pessoa, outra para o nome do responsável e, para cada Gerente e
    Coordenador, uma por nível da árvore abaixo dele: mais de 80 idas ao banco
    com ~40 contas. Aqui as permissões vêm numa consulta só e a hierarquia é
    montada com a própria lista. 'usuarios' precisa ser a lista completa, com
    os vínculos já carregados, para a árvore sair certa.
    """
    personalizadas = {}
    for nivel, permissao in session.query(NivelPermissao.NIVEL, NivelPermissao.PERMISSAO).all():
        personalizadas.setdefault(nivel, set()).add(permissao)

    por_id = {u.id: u for u in usuarios}
    filhos = {}
    for u in sorted(usuarios, key=lambda x: x.id):
        if u.RESPONSAVEL_ID is not None:
            filhos.setdefault(u.RESPONSAVEL_ID, []).append(u)

    # mesma regra de _supervisores_subordinados, sem ir ao banco
    def supervisores_abaixo(usuario_id, visitados):
        if usuario_id in visitados:
            return []
        visitados.add(usuario_id)
        achados = []
        for filho in filhos.get(usuario_id, []):
            if filho.NIVEL == NIVEL_SUPERVISOR:
                achados.append(filho)
            else:
                achados.extend(supervisores_abaixo(filho.id, visitados))
        return achados

    resultado = []
    for usuario in usuarios:
        responsavel = por_id.get(usuario.RESPONSAVEL_ID)
        permissoes = personalizadas.get(usuario.NIVEL)
        if permissoes is None:
            permissoes = set(NIVEIS.get(usuario.NIVEL, {}).get("permissoes", ()))
        dados = {
            "id": usuario.id,
            "usuario": usuario.USUARIO,
            "nome": usuario.NOME,
            "nivel": usuario.NIVEL,
            "nivel_rotulo": NIVEIS.get(usuario.NIVEL, {}).get("rotulo", usuario.NIVEL),
            "ativo": bool(usuario.ATIVO),
            "pendente": bool(usuario.PENDENTE),
            "permissoes": sorted(permissoes),
            "ignora_vinculos": bool(NIVEIS.get(usuario.NIVEL, {}).get("ignora_vinculos", False)),
            "responsavel_id": usuario.RESPONSAVEL_ID,
            "responsavel_nome": responsavel.NOME if responsavel else None,
            "chapa": usuario.CHAPA,
            "trocar_senha": senha_e_temporaria(usuario),
        }
        dados["ve_motivo"] = pode_ver_motivo_fora_de_operacao(dados)
        dados["vinculos_proprios"] = _vinculos_por_tipo(usuario)
        if usuario.NIVEL in NIVEIS_HIERARQUICOS:
            pessoas = [usuario] + supervisores_abaixo(usuario.id, set())
            dados["escopos"] = [_vinculos_por_tipo(p) for p in pessoas]
            dados["vinculos"] = _uniao_dos_escopos(dados["escopos"])
        else:
            dados["vinculos"] = _vinculos_por_tipo(usuario)
        resultado.append(dados)
    return resultado


def descrever_sessao(usuario, session):
    """A conta logada, com o que ela pode de fato nesta sessao.

    Conta sem nenhum vinculo nao acessa dado de equipe nem de
    colaborador, em nenhuma rota: das permissoes do nivel sobram gerenciar
    usuarios e abrir os Indiretos (leitura). Cortar aqui vale para todo
    exige_permissao e para a tela, que le a mesma lista. O vinculo pode ser
    herdado (ver escopos_efetivos).

    Nao ha mais perfil Direto/Indireto: o escopo da conta (vinculos) decide o
    que ela ve e altera, nas equipes e nos Indiretos (setor e base juntos,
    ver indireto_no_escopo). So o Visualizador sem vinculo le a empresa toda.
    """
    dados = descrever_usuario(usuario, session=session)
    dados["somente_leitura"] = dados["nivel"] == NIVEL_VISUALIZADOR
    # Visualizador sem vínculo consulta tudo; com vínculo, só o que ele cobre
    dados["le_tudo"] = dados["somente_leitura"] and not tem_algum_vinculo(dados)
    dados["sem_vinculo"] = not dados["le_tudo"] and not tem_algum_vinculo(dados)

    if dados["sem_vinculo"]:
        dados["permissoes"] = [
            p for p in dados["permissoes"] if p in (GERENCIAR_USUARIOS, VER_INDIRETOS)
        ]

    if dados["somente_leitura"]:
        dados["permissoes"] = [p for p in dados["permissoes"] if p in PERMISSOES_DE_CONSULTA]

    return dados


TIPO_EQUIPE_PADRAO = "CONSTRUÇÃO"


def tipo_equipe_da_vaga(composicao):
    """A disciplina da vaga fica na ESTRUTURA: CONSTRUÇÃO, PODA, LINHA VIVA, TAT...

    Dados antigos gravavam "Folguista" na ESTRUTURA, quando ela ainda separava
    equipe normal de folguista. Nesses casos a disciplina e construcao.
    """
    valor = str(composicao.ESTRUTURA or "").strip().upper()
    if not valor or valor == "FOLGUISTA":
        return TIPO_EQUIPE_PADRAO
    return valor


def pode_atuar_na_base_e_tipo(usuario, base, tipo_equipe, setor=None, equipe_id=None):
    """Diz se o usuario pode alocar/remover numa vaga daquela base e tipo.

    ADMINISTRADOR (ignora_vinculos) sempre pode.

    Para os demais, CADA tipo de vinculo (BASE, TIPO_EQUIPE, SETOR, EQUIPE) e
    um filtro que so entra em jogo quando o usuario TEM aquele vinculo
    cadastrado. Um vinculo ausente nao restringe aquela dimensao: quem tem so
    SETOR=GSTC enxerga todas as equipes de GSTC, em qualquer base e qualquer
    disciplina; quem tem BASE=BACABAL + TIPO_EQUIPE=CONSTRUÇÃO enxerga so a
    construcao de Bacabal. Os filtros presentes valem todos ao mesmo tempo.

    Antes BASE e TIPO_EQUIPE eram obrigatorios, entao um usuario vinculado so
    a um SETOR caia no "base not in bases" (conjunto vazio) e nao via NADA.

    Sem nenhum vinculo o usuario nao ve nada — a regra falha fechada, para uma
    conta sem escopo nunca virar um curinga que enxerga a operacao inteira.
    """
    if not usuario:
        return False
    if usuario.get("ignora_vinculos"):
        return True

    # Gerente/Coordenador carrega um escopo por pessoa da equipe dele
    # (ver escopos_efetivos): basta UM cobrir a vaga. Avaliar cada escopo
    # inteiro, em vez da soma de todos, evita liberar combinacoes de base e
    # tipo que nenhum Supervisor sozinho tem.
    escopos = usuario.get("escopos")
    if escopos is not None:
        return any(
            _escopo_cobre(escopo, base, tipo_equipe, setor, equipe_id)
            for escopo in escopos
        )

    return _escopo_cobre(
        usuario.get("vinculos") or {}, base, tipo_equipe, setor, equipe_id
    )


def _escopo_cobre(vinculos, base, tipo_equipe, setor, equipe_id):
    """A regra do vinculo aplicada a UM escopo ({TIPO: [valores]})."""
    bases = set(vinculos.get(VINCULO_BASE, []))
    tipos = set(vinculos.get(VINCULO_TIPO_EQUIPE, []))
    setores = set(vinculos.get(VINCULO_SETOR, []))
    equipes = set(vinculos.get(VINCULO_EQUIPE, []))

    if not (bases or tipos or setores or equipes):
        return False

    # "Construção" e "CONSTRUÇÃO" são a mesma disciplina: compara sem
    # diferença de maiúsculas, como a tela já mostra
    def maiusculas(valores):
        return {str(v).strip().upper() for v in valores}

    bases, tipos, setores = (
        set() if VALOR_TODOS in maiusculas(valores) else maiusculas(valores)
        for valores in (bases, tipos, setores)
    )

    if bases and str(base or "").strip().upper() not in bases:
        return False

    if tipos and str(tipo_equipe or "").strip().upper() not in tipos:
        return False

    if setores and str(setor or "").strip().upper() not in setores:
        return False

    if equipes and (equipe_id is None or str(equipe_id) not in equipes):
        return False

    return True


def equipe_visivel(usuario, base, tipos_e_setores, equipe_id=None):
    """Diz se o usuario pode VER aquela equipe nas telas de Resumo/Banco de
    Dados/Cadastro de Vagas — nao so alocar/remover nela.

    ADMINISTRADOR ve tudo. Os demais (Supervisor, e Coordenador/Gerente pelo
    escopo herdado em usuario['vinculos'], ver escopo_efetivo) so veem a
    equipe se pelo menos uma das vagas dela bater com todos os vinculos do
    usuario — a equipe Folguista, por exemplo, pode ter vagas de varias
    disciplinas e setores ao mesmo tempo, entao basta UMA bater.

    'tipos_e_setores' e uma lista de pares (tipo, setor), um por disciplina
    presente na equipe (SETOR e por vaga — ver tipos_e_setores_da_equipe em
    rotas/).
    """
    if not usuario:
        return False
    if usuario.get("ignora_vinculos") or usuario.get("le_tudo"):
        return True

    pares = tipos_e_setores or [(None, None)]
    return any(
        pode_atuar_na_base_e_tipo(usuario, base, tipo, setor=setor, equipe_id=equipe_id)
        for tipo, setor in pares
    )


def pode_realizar_operacao(
    usuario, operacao, base, tipo_equipe, equipe_id=None, setor=None
):
    """Diz se o usuario pode ALOCAR/EDITAR/REMOVER numa vaga/equipe dada: o
    nivel precisa ter a PERMISSAO (ver PERMISSAO_POR_OPERACAO — editavel na
    tela de Usuarios > Niveis de acesso) e o VINCULO precisa cobrir a vaga
    onde a acao acontece.

    O vinculo vale so para a vaga de destino. Um Supervisor de LIGAÇÃO NOVA
    pode trazer para a equipe dele um colaborador que esta numa vaga de outra
    disciplina ou base, invisivel pra ele: quem chama esta funcao (alocar,
    editar-alocacao, planilha de alocacoes) checa so a vaga de destino, mostra
    de onde o colaborador esta saindo ("alocacao_atual") e pede confirmacao
    antes de mover. O que ele nao pode e mexer direto numa vaga fora do vinculo.
    """
    if not usuario:
        return False

    permissao_necessaria = PERMISSAO_POR_OPERACAO.get(operacao)
    if permissao_necessaria and permissao_necessaria not in (usuario.get("permissoes") or ()):
        return False

    return pode_atuar_na_base_e_tipo(
        usuario, base, tipo_equipe, setor=setor, equipe_id=equipe_id
    )


def tem_algum_vinculo(usuario):
    """Diz se a conta tem escopo sobre alguma equipe: vinculo proprio ou, para
    Gerente/Coordenador, herdado dos subordinados. Administrador sempre tem."""
    if not usuario:
        return False
    if usuario.get("ignora_vinculos"):
        return True

    escopos = usuario.get("escopos")
    if escopos is None:
        escopos = [usuario.get("vinculos") or {}]
    return any(any(valores for valores in escopo.values()) for escopo in escopos)


def _pares_de_indiretos(usuario, setores_da_operacao=()):
    """O escopo da conta nos Indiretos: uma lista de (setores, bases), um par
    por escopo (a conta e, em Gerente/Coordenador, cada Supervisor abaixo).

    Setor e base valem JUNTOS, dentro do mesmo escopo: um coordenador de
    Itapecuru com o setor GOMAN so alcanca a GOMAN de Itapecuru. 'bases' None
    quer dizer qualquer base (escopo sem vinculo de base, ou BASE = TODOS).
    O setor da operacao e o dos Indiretos sao o MESMO: SETOR = GOMAN ja vale
    nos Indiretos da GOMAN. SETOR = TODOS vale para os setores da operacao
    ('setores_da_operacao', que quem chama le do banco); SETOR_INDIRETO = TODOS
    cobre todos os setores, exceto a GERENCIA (so o Administrador mexe)."""
    from he.he_regras import padronizar_base

    escopos = usuario.get("escopos")
    if escopos is None:
        escopos = [usuario.get("vinculos") or {}]
    operacao = {str(s).strip().upper() for s in setores_da_operacao if str(s).strip()}
    pares = []
    for escopo in escopos:
        setores = set()
        for valor in escopo.get(VINCULO_SETOR_INDIRETO, []):
            setores.add(str(valor).strip().upper())
        for valor in escopo.get(VINCULO_SETOR, []):
            valor = str(valor).strip().upper()
            if valor == VALOR_TODOS:
                setores.update(operacao)
            elif valor:
                setores.add(valor)
        setores.discard("")
        if not setores:
            continue
        bases = {str(v).strip().upper() for v in escopo.get(VINCULO_BASE, []) if str(v).strip()}
        bases = None if (not bases or VALOR_TODOS in bases) else {padronizar_base(b) for b in bases}
        pares.append((setores, bases))
    return pares


def setores_de_indiretos_do_usuario(usuario, setores_da_operacao=()):
    """Os setores da tela de Indiretos que a conta alcanca. Devolve None para
    quem alcanca todos (Administrador) e, para os demais, o conjunto de setores
    em maiusculas. A base nao entra aqui: ver indireto_no_escopo."""
    if not usuario or usuario.get("somente_leitura"):
        return set()
    if usuario.get("ignora_vinculos"):
        return None
    setores = set()
    for pares_setores, _bases in _pares_de_indiretos(usuario, setores_da_operacao):
        setores.update(pares_setores)
    return setores


def indireto_no_escopo(usuario, setor, base=None, setor_gerencia="GERÊNCIA", setores_da_operacao=()):
    """Diz se o indireto (setor + base) esta no escopo da conta, para LER.
    Quem so consulta (Visualizador) e cobrado pelo mesmo escopo; o Visualizador
    sem vinculo le tudo. A GERENCIA e sempre visivel (e o organograma)."""
    if not usuario:
        return False
    if usuario.get("ignora_vinculos") or usuario.get("le_tudo"):
        return True
    setor = str(setor or "").strip().upper()
    if setor == setor_gerencia:
        return True
    if not setor:
        return True  # indireto sem alocacao: precisa aparecer para ser alocado
    from he.he_regras import padronizar_base

    base_padrao = padronizar_base(base) if str(base or "").strip() else None
    for setores, bases in _pares_de_indiretos(usuario, setores_da_operacao):
        if VALOR_TODOS not in setores and setor not in setores:
            continue
        if bases is None or base_padrao is None or base_padrao in bases:
            return True
    return False


def pode_alterar_setor_de_indiretos(
    usuario, setor, setor_gerencia="GERÊNCIA", setores_da_operacao=(), base=None
):
    """Diz se a conta pode alocar/remover alguem neste setor (e base, quando
    informada) da tela de Indiretos: o mesmo escopo de leitura, sem ser conta
    de consulta. Nunca o subsetor nem a posicao no organograma."""
    if not usuario:
        return False
    if usuario.get("ignora_vinculos"):
        return True
    if usuario.get("somente_leitura"):
        return False
    setor = str(setor or "").strip().upper()
    if not setor or setor == setor_gerencia:
        return False
    return indireto_no_escopo(
        usuario, setor, base, setor_gerencia=setor_gerencia,
        setores_da_operacao=setores_da_operacao,
    )


# Quem ve o MOTIVO de estar fora de operacao (justificativa, data de desligamento,
# se foi afastamento ou desligamento e quem registrou). Os demais so sabem que a
# pessoa esta fora de operacao.
NIVEIS_QUE_VEEM_O_MOTIVO = (NIVEL_ADMINISTRADOR, NIVEL_GERENTE, NIVEL_COORDENADOR)


def pode_ver_motivo_fora_de_operacao(usuario):
    if not usuario:
        return False
    if usuario.get("ignora_vinculos"):
        return True
    return usuario.get("nivel") in NIVEIS_QUE_VEEM_O_MOTIVO


def pode_ver_observacao(usuario):
    """A observação livre do colaborador: todos, menos o Visualizador."""
    return bool(usuario) and usuario.get("nivel") != NIVEL_VISUALIZADOR


def pode_alterar_colaborador_sem_vaga(usuario):
    """Colaborador livre ou afastado nao tem vaga para o vinculo conferir: basta
    a conta poder operar (nao ser so de consulta) e ter algum vinculo."""
    if not tem_algum_vinculo(usuario):
        return False
    permissoes = usuario.get("permissoes") or ()
    return any(p in permissoes for p in PERMISSAO_POR_OPERACAO.values())


# ============================================================
# GUARDAS DE ROTA
# ============================================================

def exige_login(funcao):
    @wraps(funcao)
    def protegida(*args, **kwargs):
        if not usuario_logado():
            return jsonify({"erro": "Faça login para continuar."}), 401
        return funcao(*args, **kwargs)

    return protegida


def exige_permissao(permissao):
    def decorador(funcao):
        @wraps(funcao)
        def protegida(*args, **kwargs):
            usuario = usuario_logado()

            if not usuario:
                return jsonify({"erro": "Faça login para continuar."}), 401

            if permissao not in usuario["permissoes"]:
                return jsonify(
                    {"erro": "Seu nível de acesso não permite esta ação."}
                ), 403

            return funcao(*args, **kwargs)

        return protegida

    return decorador


def exige_administrador(funcao):
    """Só o Administrador (nível que ignora vínculos). Usado em páginas em
    liberação gradual, antes de terem permissão própria por nível."""
    @wraps(funcao)
    def protegida(*args, **kwargs):
        usuario = usuario_logado()
        if not usuario:
            return jsonify({"erro": "Faça login para continuar."}), 401
        if not usuario.get("ignora_vinculos"):
            return jsonify({"erro": "Disponível apenas para o Administrador."}), 403
        return funcao(*args, **kwargs)

    return protegida


# ============================================================
# APLICAR VÍNCULOS
# ============================================================

def substituir_vinculos(sessao_banco, usuario, vinculos):
    """Troca os vinculos do usuario pelos informados.

    'vinculos' e um dicionario {TIPO: [valores]}. Tipos desconhecidos e
    valores em branco sao descartados em silencio.
    """
    usuario.vinculos.clear()
    sessao_banco.flush()

    for tipo, valores in (vinculos or {}).items():
        if tipo not in TIPOS_VINCULO:
            continue

        valores = [str(v).strip() for v in valores or []]
        # TODOS junto com valores avulsos: os avulsos nao restringiriam nada
        if tipo in VINCULOS_COM_TODOS and any(v.upper() == VALOR_TODOS for v in valores):
            valores = [VALOR_TODOS]

        for valor in dict.fromkeys(valores):
            texto = str(valor).strip()

            if texto:
                usuario.vinculos.append(
                    VinculoUsuario(TIPO=tipo, VALOR=texto)
                )
