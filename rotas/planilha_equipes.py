"""Planilha de equipes e vagas: baixar, conferir e aplicar."""

import io

import pandas as pd
from flask import jsonify, request, send_file
from sqlalchemy.orm import joinedload

import auth
from nucleo import planilhas_estilo
from auth import exige_permissao
from database.database import SessionLocal
from database.models import ComposicaoEquipe, Equipe
from nucleo.comum import (
    funcao_da_vaga,
    normalizar,
    ordem_funcao,
    quantidade_da_celula,
    texto_da_celula,
    texto_ou_none,
)
from nucleo.equipes import (
    TIPO_EQUIPE_PADRAO,
    eh_extra,
    gerente_da_vaga,
    mapa_hierarquia_usuarios,
    tipo_equipe_da_vaga,
)
from web import app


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
        tipos_excluidos = {l["tipo"] for l in exclusoes}
        # o que sobra na equipe depois de TODAS as exclusoes da planilha. A vaga
        # EXTRA nunca sai por aqui, entao ela tambem segura a equipe.
        sobra_vaga = bool(equipe) and any(
            eh_extra(c) or tipo_equipe_da_vaga(c) not in tipos_excluidos
            for c in equipe.composicoes
        )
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
            plano["excluir"].append({
                "linha": l["numero"],
                "equipe": l["rotulo"],
                "equipe_id": equipe.id,
                "tipo": l["tipo"],
                "vagas": len(alvo),
                "apaga_equipe": not sobra_vaga and not mantidas,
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
