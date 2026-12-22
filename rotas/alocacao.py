"""Alocar, afastar, observação, reativar, remover e editar alocação."""

from datetime import datetime, timezone

from flask import jsonify
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

import auth
from auth import exige_permissao
from database.database import SessionLocal
from database.models import Colaborador, ComposicaoEquipe, Equipe, MembroEquipe
from nucleo.comum import (
    chapas_alocadas_do_banco,
    corpo_json,
    dados_afastamento,
    dados_observacao,
    dados_tipo_funcao,
    id_da_vaga,
)
from nucleo.equipes import (
    apagar_alocacao_de_indireto,
    eh_extra,
    erro_de_acesso_ao_colaborador,
    liberar_vagas,
    retirar_afastamento,
    texto_vagas_liberadas,
    tipo_equipe_da_vaga,
    vaga_extra_no_escopo_de_escrita,
)
from web import app


@app.route("/api/equipes/alocar", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def alocar_colaborador():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    composicao_id = id_da_vaga(dados.get("composicao_id"))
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

    composicao_id = id_da_vaga(dados.get("composicao_id"))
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

    composicao_id = id_da_vaga(dados.get("composicao_id"))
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
