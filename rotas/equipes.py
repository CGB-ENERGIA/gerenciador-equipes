"""Banco de Dados e Cadastro de Vagas: equipes, vagas e folguista extra."""

import io

import pandas as pd
from flask import jsonify, request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

import auth
from auth import exige_permissao
from database.database import SessionLocal
from database.models import Colaborador, ComposicaoEquipe, Equipe, MembroEquipe, Usuario
from nucleo.comum import (
    DE_PARA_BASES,
    EntradaInvalida,
    corpo_json,
    dados_observacao,
    funcao_da_vaga,
    normalizar,
    ordem_folguista,
    ordem_funcao,
    quantidade_do_formulario,
)
from nucleo.equipes import (
    ORIGEM_EXTRA,
    SETORES_NEGOCIO,
    TIPO_EQUIPE_PADRAO,
    eh_extra,
    eh_folguista,
    gerente_da_vaga,
    mapa_hierarquia_usuarios,
    retirar_afastamento,
    setores_da_equipe,
    tipo_equipe_da_vaga,
    tipos_da_equipe,
    tipos_e_setores_da_equipe,
    vaga_extra_no_escopo_de_escrita,
    vaga_no_escopo,
)
from rotas.planilha_equipes import (
    COLUNAS_FIXAS_PLANILHA,
    COLUNA_COORDENADOR,
    COLUNA_GERENTE,
    COLUNA_SETOR,
    COLUNA_SUPERVISOR,
    COLUNA_TIPO_EQUIPE,
    analisar_planilha_equipes,
    aplicar_mudancas_equipe,
)
from web import app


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


def vagas_do_corpo(dados):
    """A lista 'vagas' do pedido, só com os itens no formato esperado."""
    vagas = dados.get("vagas")
    return [v for v in vagas if isinstance(v, dict)] if isinstance(vagas, list) else []


def responsaveis_por_tipo(vagas, padrao):
    """Setor, supervisor, coordenador e gerente de cada disciplina, para a planilha
    virtual de criar_equipe/atualizar_equipe e da edição em massa.

    São por equipe + disciplina: uma vaga do corpo que traz qualquer um dos
    três define os da disciplina dela; sem eles, vale 'padrao' (os campos da
    equipe inteira, que é como a edição em massa manda)."""
    por_tipo = {}
    for vaga in vagas:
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
            for vaga in vagas_do_corpo(dados):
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
                vagas_do_corpo(dados), (setor or "", supervisor or "", coordenador or "", gerente or "")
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
            for vaga in vagas_do_corpo(item):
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

            responsaveis = responsaveis_por_tipo(vagas_do_corpo(item), (setor, supervisor, coordenador, gerente))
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
            if not equipe.ATIVA:
                return jsonify({"erro": "Esta equipe está inativa e não pode receber alocações."}), 400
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
        usuario = auth.usuario_logado()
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
            # só o que a conta enxerga na tela (mesma regra de /api/equipes)
            if not auth.equipe_visivel(
                usuario, equipe.BASE, tipos_e_setores_da_equipe(equipe), equipe_id=equipe.id,
            ):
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
                if not composicao.membro and vaga_no_escopo(usuario, equipe, composicao)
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
