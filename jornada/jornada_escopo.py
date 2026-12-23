"""Quem cada conta vê e grava no Controle de Jornada e nas Horas Extras.

São as mesmas regras do restante do Gerenciador (auth.py), aplicadas por chapa:

- Administrador: tudo.
- Demais: quem está numa vaga coberta pelo vínculo (escopo efetivo da
  hierarquia) e, com ver_indiretos, lê os indiretos; grava os indiretos dos
  setores onde já pode alocar na tela de Indiretos.
- Sem vínculo operacional: nada.

Colaborador direto que não está em vaga nenhuma não tem como ser coberto por
vínculo: só o Administrador o vê. Quem foi desligado continua
com quem cobria a filiação guardada em tp/sai.

"O que" a conta pode fazer é a permissão (exige_permissao na rota); aqui é só
"com quais pessoas".
"""

import re
import unicodedata

import auth
from rotas import indiretos
from database.models import (
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
)

SEM_RESPONSAVEL = "SEM RESPONSÁVEL"


def chp(chapa):
    """A chapa como a tela da Jornada compara: só dígitos, sem zeros à esquerda."""
    return re.sub(r"\D", "", str(chapa or "")).lstrip("0")


def chapa_do_documento(identificador):
    """Os documentos por pessoa têm id <chapa> ou <chapa>_<AAAA-MM>."""
    return chp(str(identificador or "").split("_")[0])


def no_escopo(escopo, chapa):
    """'escopo' é o que chapas_no_escopo devolveu (None = todas)."""
    return escopo is None or chp(chapa) in escopo


def chapas_no_escopo(session, usuario, para_gravar, saidas=(), sem_gerencia=False):
    """As chapas que a conta vê (ou grava). None quer dizer todas.

    'usuario' é o da sessão (auth.usuario_logado). 'saidas' são os registros de
    tp/sai (desligados), cada um com a filiação que a pessoa tinha. 'sem_gerencia'
    (a Escala) esconde o setor Gerência de quem não lê tudo.
    """
    if not usuario:
        return set()
    if usuario.get("ignora_vinculos"):
        return None
    if usuario.get("sem_vinculo"):
        return set()

    le_tudo = bool(usuario.get("le_tudo"))
    if le_tudo and not para_gravar:
        return None

    ve_indiretos = auth.VER_INDIRETOS in (usuario.get("permissoes") or ())
    operacao = indiretos.setores_da_operacao(session)

    def alcanca_indireto(setor, base=None):
        # o mesmo escopo da tela de Indiretos: setor e base juntos
        if not ve_indiretos:
            return False
        if not para_gravar:
            # na Escala, a Gerência só aparece para quem lê tudo (Administrador e
            # Visualizador, que já saíram acima); as demais contas não a veem
            if sem_gerencia and str(setor or "").strip().upper() == indiretos.SETOR_GERENCIA:
                return False
            return auth.indireto_no_escopo(
                usuario, setor, base, indiretos.SETOR_GERENCIA, operacao
            )
        return auth.pode_alterar_setor_de_indiretos(
            usuario, setor, indiretos.SETOR_GERENCIA, operacao, base=base
        )

    def alcanca_vaga(base, tipo, setor, equipe_id):
        # conta so de consulta nunca grava a escala da operação
        return not le_tudo and auth.pode_atuar_na_base_e_tipo(
            usuario, base, tipo, setor=setor, equipe_id=equipe_id
        )

    chapas = set()
    atuais = set()

    ocupadas = (
        session.query(MembroEquipe.CHAPA, ComposicaoEquipe, Equipe)
        .join(ComposicaoEquipe, ComposicaoEquipe.id == MembroEquipe.composicao_id)
        .join(Equipe, Equipe.id == ComposicaoEquipe.equipe_id)
        .all()
    )
    for chapa, vaga, equipe in ocupadas:
        atuais.add(chp(chapa))
        if alcanca_vaga(equipe.BASE, auth.tipo_equipe_da_vaga(vaga), vaga.SETOR, equipe.id):
            chapas.add(chp(chapa))

    pessoas_indiretas = (
        session.query(Colaborador.CHAPA, AlocacaoIndireto.SETOR, AlocacaoIndireto.BASE)
        .outerjoin(AlocacaoIndireto, AlocacaoIndireto.CHAPA == Colaborador.CHAPA)
        .filter(Colaborador.TIPO_FUNÇÃO == indiretos.TIPO_INDIRETO)
        .all()
    )
    for chapa, setor, base in pessoas_indiretas:
        atuais.add(chp(chapa))
        if alcanca_indireto(setor, base):
            chapas.add(chp(chapa))

    saidas = [x for x in saidas if x and chp(x.get("chapa")) not in atuais]
    if saidas:
        por_prefixo = {}
        for equipe in session.query(Equipe).all():
            por_prefixo.setdefault(str(equipe.PREFIXO).strip().upper(), []).append(equipe)
        for saida in saidas:
            if saida.get("grupo") == "Indireto":
                alcanca = alcanca_indireto(saida.get("setor"), saida.get("base"))
            else:
                achadas = por_prefixo.get(str(saida.get("equipe") or "").strip().upper(), [])
                equipe = achadas[0] if len(achadas) == 1 else None
                alcanca = alcanca_vaga(
                    equipe.BASE if equipe else saida.get("base"),
                    saida.get("tipo_equipe") or auth.TIPO_EQUIPE_PADRAO,
                    saida.get("setor"),
                    equipe.id if equipe else None,
                )
            if alcanca:
                chapas.add(chp(saida.get("chapa")))

    return chapas


# ------------------------------------------------------------
# Chaves de tp/cfg
# ------------------------------------------------------------
# A tela guarda numa configuração só o que é de uma pessoa ('hq|chapa', 'tv|chapa',
# 'sob|chapa|data'...), o que é de uma equipe ('ini|BASE|EQUIPE',
# 'cf|mês|BASE · EQUIPE') e o que vale para todos (tipos, quadro de horários).

CHAVES_DE_PESSOA = ("sob", "hq", "rg", "tv", "fora", "of")

# como baseDe em motor.js grava a base: apelidos, e Bacabal quando vazia
APELIDOS_DE_BASE = {"SPOT STI": "SPOT SANTA INES", "STI": "SANTA INES", "": "BACABAL"}


def _normal(texto):
    sem_acento = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).upper().strip()


def _chave_normal(chave):
    """'BASE|EQUIPE' ou 'BASE · EQUIPE' sem diferença de acento, maiúsculas e
    apelido da base."""
    for separador in (" · ", "|"):
        if separador in chave:
            base, equipe = chave.split(separador, 1)
            base = _normal(base)
            return APELIDOS_DE_BASE.get(base, base) + separador + _normal(equipe)
    return _normal(chave)


def chaves_da_equipe(pessoa):
    """Os nomes com que a tela chama a equipe desta pessoa, a partir da filiação
    (base, equipe, tipo_equipe, grupo, responsavel). Espelha grupoDe e gk de
    motor.js; se mudar lá, mudar aqui."""
    base = pessoa.get("base") or ""
    if pessoa.get("grupo") == "Indireto":
        equipe = pessoa.get("responsavel") or SEM_RESPONSAVEL
        tipo = "ADMINISTRATIVO"
    else:
        equipe = pessoa.get("equipe") or ""
        tipo = pessoa.get("tipo_equipe") or ""

    if equipe.lower().startswith("folguista"):
        nome = f"FOLGUISTA {tipo.upper()}"
        return {f"{base}|{nome}", f"{base} · {nome}"}

    nomes = {f"{base}|" + re.sub(r"[MT]$", "", equipe.upper()), f"{base} · {equipe}"}
    # o plantão 16h junta os turnos M e T num grupo só
    if re.search(r"\d[MT]$", equipe):
        nomes.add(f"{base} · {equipe[:-1]}M/T")
    return nomes


def pode_gravar_chave_cfg(chave, escopo, filiacao, pode_configurar):
    """Diz se a conta pode gravar esta chave de tp/cfg.

    'escopo' é o de gravação (None = todas) e 'filiacao' é {chapa: filiação},
    a mesma base que a tela usa para montar as equipes.
    """
    partes = str(chave).split("|")
    prefixo = partes[0]

    if prefixo in CHAVES_DE_PESSOA and len(partes) > 1:
        return no_escopo(escopo, partes[1])

    if prefixo == "ini" and len(partes) > 1:
        equipe = "|".join(partes[1:])
    elif prefixo == "cf" and len(partes) > 2:
        equipe = "|".join(partes[2:])
    else:
        # vale para todo mundo: só quem configura a Jornada
        return bool(pode_configurar)

    if escopo is None:
        return True
    equipe = _chave_normal(equipe)
    return any(
        chp(chapa) in escopo
        and equipe in {_chave_normal(nome) for nome in chaves_da_equipe(pessoa)}
        for chapa, pessoa in filiacao.items()
    )
