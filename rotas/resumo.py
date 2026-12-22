"""Resumo, pessoas não alocadas, afastadas e exportação."""

import io

import pandas as pd
from flask import jsonify, request, send_file
from sqlalchemy.orm import joinedload

import auth
from nucleo import planilhas_estilo
from auth import exige_permissao
from database.database import SessionLocal
from database.models import (
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
    Rateio,
)
from rotas.indiretos import subsetor_efetivo, topo_do_setor
from nucleo.comum import (
    DE_PARA_BASES,
    ORDEM_FUNCOES,
    base_da_secao,
    chapas_alocadas_do_banco,
    corpo_json,
    dados_afastamento,
    data_br,
    justificativa_visivel,
    normalizar,
    ordem_funcao,
    padronizar_funcao,
)
from nucleo.equipes import (
    bases_visiveis_do_usuario,
    eh_extra,
    eh_folguista,
    gerente_da_vaga,
    mapa_hierarquia_usuarios,
    tipo_equipe_da_vaga,
    tipos_e_setores_da_equipe,
    vaga_no_escopo,
)
from rotas.colaboradores import montar_consulta_colaboradores
from web import app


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
