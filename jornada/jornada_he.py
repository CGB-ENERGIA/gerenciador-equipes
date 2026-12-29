"""Controle de Jornada: as rotas que a tela da Jornada (vinda da Gestão
Administrativa) já chama, com os mesmos parâmetros e respostas.

    GET  /api/eu       quem está logado, no formato da Gestão
    GET  /api/jornada  ?col=…[&ym=…][&ver=1] · ?conferir=1 · ?batidas=AAAA-MM
    POST /api/jornada  {op: set|update|delete|setmany, col, id, data | docs}

As regras da escala rodam na própria tela; aqui é o armazém de documentos
(tabela jornada_docs), as permissões, o escopo (jornada/jornada_escopo.py) e o
histórico (jornada_auditoria). O SQL é o mesmo da Gestão (api/jornada.js).
"""

import json
import re
import unicodedata
from datetime import date, datetime, timezone
from decimal import Decimal

from flask import Blueprint, Response, request
from sqlalchemy import text

import auth
from jornada import jornada_escopo as escopos
from jornada import registro_escala
from he import vinculo
from database.database import SessionLocal
from nucleo.gerentes import gerentes_por_chapa

bp = Blueprint("jornada_he", __name__)

COLS = ("emps", "cic", "fer", "aj", "bh", "pt", "tp")
# coleções com um documento por pessoa: <chapa> ou <chapa>_<AAAA-MM>
POR_PESSOA = ("emps", "aj", "pt")
LIMITE = 300_000            # caracteres de JSON por documento
LIMITE_LOTE = 3_000_000
# chaves de tp/cfg que quem só edita a escala pode gravar
LIVRE = re.compile(r"^(cf|sob|fora|hq|rg|tv|ini|of)\|")
ID_VALIDO = re.compile(r"[\w.-]{1,80}", re.ASCII)
FMT_VERSAO = "YYYYMMDDHH24MISSUS"

FORA_DO_ESCOPO = "Seu acesso não alcança esta pessoa ou equipe"


# ------------------------------------------------------------
# Base
# ------------------------------------------------------------

def consulta(session, sql, **parametros):
    """Roda o SQL e devolve as linhas como dicionários (vazio se não houver)."""
    resultado = session.execute(text(sql), parametros)
    return [dict(linha._mapping) for linha in resultado] if resultado.returns_rows else []


_PARAMETRO = re.compile(r"\$(\d+)")


def consulta_posicional(session, sql, parametros=()):
    """Roda o SQL escrito para o Postgres com $1, $2... (o da Gestão, sem
    alteração). Coluna repetida: vale a última, como lá."""
    nomeados = {f"p{i}": v for i, v in enumerate(parametros, 1)} or {"p0": None}
    convertido = _PARAMETRO.sub(r"%(p\1)s", sql.replace("%", "%%"))
    resultado = session.connection().exec_driver_sql(convertido, nomeados)
    if not resultado.returns_rows:
        return []
    colunas = list(resultado.keys())
    return [dict(zip(colunas, linha)) for linha in resultado]


def _para_json(valor):
    """Os tipos do banco no formato que a tela recebia da Gestão."""
    if isinstance(valor, datetime):
        if valor.tzinfo:
            valor = valor.astimezone(timezone.utc)
        return valor.strftime("%Y-%m-%dT%H:%M:%S.") + f"{valor.microsecond // 1000:03d}Z"
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return str(valor)
    raise TypeError(f"não serializável: {type(valor)}")


def responder(corpo, status=200):
    # sem o jsonify: ele reordena as chaves, e a assinatura das confirmações
    # da tela depende da ordem que o banco devolve
    return Response(
        json.dumps(corpo, ensure_ascii=False, separators=(",", ":"), default=_para_json),
        status=status,
        mimetype="application/json",
        headers={"Cache-Control": "no-store"},
    )


def erro(mensagem, status):
    return responder({"erro": mensagem}, status)


def _json(valor):
    return None if valor is None else json.dumps(valor, ensure_ascii=False, separators=(",", ":"))


def _resumo(dados):
    tamanho = len(_json(dados) or "null")
    if tamanho <= 20_000:
        return dados
    return {"resumo": "grande demais para o histórico", "bytes": tamanho}


# o que cada coleção muda na escala, para a tela Mudanças da Escala; as outras não mudam o dia de ninguém
ORIGEM_DA_COLECAO = {"aj": "grade", "emps": "pessoa", "cic": "ciclo"}


def _registrar_mudancas(session, usuario, col, ids, auto=False):
    """Antes do commit: anota os dias que esta gravação mudou nos meses congelados."""
    if col in ORIGEM_DA_COLECAO:
        registro_escala.registrar(session, usuario, "cadastro" if auto else ORIGEM_DA_COLECAO[col],
                                  None if col == "cic" else [escopos.chapa_do_documento(i) for i in ids])


def auditar(usuario, acao, tipo, identificador, antes=None, depois=None, nome=None):
    """Histórico de gravações. Uma falha aqui não desfaz a gravação."""
    session = SessionLocal()
    try:
        ip = (request.headers.get("x-forwarded-for") or request.remote_addr or "").split(",")[0].strip()
        consulta(
            session,
            """insert into jornada_auditoria
                 (ator_id, ator_nome, ator_usuario, acao, alvo_tipo, alvo_id, alvo_nome, antes, depois, ip, agente)
               values (:ator_id, :nome, :login, :acao, :tipo, :alvo, :alvo_nome,
                       cast(:antes as jsonb), cast(:depois as jsonb), :ip, :agente)""",
            ator_id=usuario.get("id"), nome=usuario.get("nome"), login=usuario.get("usuario"),
            acao=acao, tipo=tipo, alvo=str(identificador), alvo_nome=nome,
            antes=_json(antes), depois=_json(depois), ip=ip or None,
            agente=(request.headers.get("user-agent") or "")[:300] or None,
        )
        session.commit()
    except Exception as falha:  # noqa: BLE001
        session.rollback()
        print(f"[jornada] auditoria falhou: {falha}")
    finally:
        session.close()


def _saidas(session):
    """Os desligados guardados em tp/sai pela sincronização do cadastro."""
    linhas = consulta(session, "select data from jornada_docs where col = 'tp' and id = 'sai'")
    registros = ((linhas[0]["data"] if linhas else None) or {}).get("t") or {}
    return [x for x in registros.values() if x]


def _escopo(session, usuario, para_gravar, escala=False):
    if usuario.get("ignora_vinculos"):
        return None
    return escopos.chapas_no_escopo(
        session, usuario, para_gravar, saidas=_saidas(session), sem_gerencia=escala
    )


# ------------------------------------------------------------
# Quem está logado
# ------------------------------------------------------------

@bp.route("/api/eu", methods=["GET"])
@auth.exige_login
def eu():
    usuario = auth.usuario_logado()
    permissoes = usuario.get("permissoes") or ()
    if auth.GERENCIAR_HORAS_EXTRAS in permissoes:
        nivel = "gestor"
    elif auth.VER_HORAS_EXTRAS in permissoes:
        nivel = "usuario"
    else:
        nivel = None
    return responder({
        "id": usuario.get("id"),
        "usuario": usuario.get("usuario"),
        "nome": usuario.get("nome"),
        "admin": bool(usuario.get("ignora_vinculos")),
        "modulos": {"horas": {"nivel": nivel}} if nivel else {},
    })


# ------------------------------------------------------------
# Leitura
# ------------------------------------------------------------

# Cadastro unificado (he_base). Operação entra pela equipe e tipo;
# administrativos (indiretos) pelo responsável.
SQL_CONFERIR = """
    select b.chapa, b.nome, b.funcao, b.base, b.base as base_nome,
           (select c."SEXO" from colaboradores c where c."CHAPA" = b.chapa) as sexo,
           coalesce(b.desligamento, '') = '' as ativo,
           case when b.grupo = 'Indireto' then coalesce(nullif(b.responsavel, ''), 'SEM RESPONSÁVEL') else b.equipe end as equipe,
           case when b.grupo = 'Indireto' then 'ADMINISTRATIVO' else b.tipo_equipe end as tipo,
           case when b.grupo = 'Indireto' then b.responsavel else b.supervisor end as supervisor,
           case when b.grupo = 'Indireto' then coalesce(nullif(b.coordenador, ''), b.responsavel) else b.coordenador end as coordenador,
           b.setor, b.grupo, b.situacao
      from he_base b where b.grupo in ('Alocado', 'Indireto') order by b.chapa"""

SQL_SEM_VINCULO = """
    select chapa, nome, funcao, grupo, situacao, tipo_funcao, base, setor from he_base
     where grupo in ('Sem vínculo', 'Não alocado') and coalesce(desligamento, '') = ''
     order by grupo, nome"""


def _sem_acento(texto):
    return "".join(
        c for c in unicodedata.normalize("NFD", str(texto or "")) if not unicodedata.combining(c)
    ).upper().strip()


def _completar_nomes(colab):
    """Supervisor/coordenador às vezes chegam abreviados ("CLIMACO"): troca pelo
    nome completo quando só um nome completo o contém como palavra."""
    completos = list(dict.fromkeys(
        v for r in colab for v in (r.get("supervisor"), r.get("coordenador"))
        if v and len(v.split()) >= 2
    ))
    cache = {}

    def completa(valor):
        if not valor or len(valor.split()) >= 2:
            return valor
        if valor not in cache:
            chave = _sem_acento(valor)
            achados = [n for n in completos if chave in _sem_acento(n).split()]
            cache[valor] = achados[0] if len(achados) == 1 else valor
        return cache[valor]

    for registro in colab:
        registro["supervisor"] = completa(registro.get("supervisor"))
        registro["coordenador"] = completa(registro.get("coordenador"))


def _conferir(session, usuario):
    colab = consulta(session, SQL_CONFERIR)
    # desligados continuam na escala até a data de saída (cópia em tp/sai)
    presentes = {r["chapa"] for r in colab}
    saidas = _saidas(session)
    for x in saidas:
        if not x.get("chapa") or x["chapa"] in presentes:
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.get("saida") or ""):
            continue
        indireto = x.get("grupo") == "Indireto"
        colab.append({
            "chapa": x["chapa"], "nome": x.get("nome"), "funcao": x.get("funcao"),
            "base": x.get("base"), "base_nome": x.get("base"), "sexo": None, "ativo": True,
            "saida": x["saida"],
            "equipe": (x.get("responsavel") or "SEM RESPONSÁVEL") if indireto else x.get("equipe"),
            "tipo": "ADMINISTRATIVO" if indireto else x.get("tipo_equipe"),
            "supervisor": x.get("responsavel") if indireto else x.get("supervisor"),
            "coordenador": x.get("coordenador") or (x.get("responsavel") if indireto else None), "setor": x.get("setor"),
            "grupo": x.get("grupo"), "situacao": "Desligado",
        })
    _completar_nomes(colab)
    gerentes = gerentes_por_chapa(session)
    for registro in colab:
        registro["gerente"] = gerentes.get(registro["chapa"], "")
    semv = consulta(session, SQL_SEM_VINCULO)

    escopo = escopos.chapas_no_escopo(session, usuario, False, saidas=saidas, sem_gerencia=True)
    return {
        "colab": [r for r in colab if escopos.no_escopo(escopo, r["chapa"])],
        "semv": [r for r in semv if escopos.no_escopo(escopo, r["chapa"])],
    }


def _limites_do_mes(mes):
    """Primeiro dia do mês e primeiro do seguinte ('2026-12' -> 2026-12-01 e
    2027-01-01). Filtrar a data por faixa deixa o banco usar o índice em
    data; to_char(data, 'YYYY-MM') = mes lia a tabela inteira. None se o mês
    não existir (ex.: 2026-13), que antes não achava linha nenhuma."""
    ano, numero = int(mes[:4]), int(mes[5:])
    if not 1 <= numero <= 12 or not 1 <= ano <= 9998:
        return None
    seguinte = date(ano + (numero == 12), numero % 12 + 1, 1)
    return date(ano, numero, 1), seguinte


def _batidas(session, usuario, mes):
    # uma só leitura do mês: as linhas com batida e, das mesmas linhas, quem
    # tem registro no mês (inclusive sem batida)
    limites = _limites_do_mes(mes)
    linhas = consulta(
        session,
        """select chapa, to_char(data, 'YYYY-MM-DD') as d, batidas from he_batidas
            where data >= cast(:ini as date) and data < cast(:fim as date)
            order by chapa, data""",
        ini=limites[0].isoformat(), fim=limites[1].isoformat(),
    ) if limites else []
    ultimo = consulta(session, "select to_char(max(data), 'YYYY-MM-DD') as d from he_batidas")
    escopo = _escopo(session, usuario, False, escala=True)
    no_escopo = [r for r in linhas if escopos.no_escopo(escopo, r["chapa"])]
    return {
        "linhas": [[r["chapa"], r["d"], r["batidas"]] for r in no_escopo if r["batidas"]],
        "chapas": list(dict.fromkeys(r["chapa"] for r in no_escopo)),
        "ultimo": ultimo[0]["d"] if ultimo else None,
    }


def _filtrar_documentos(col, linhas, escopo):
    """Só o que a conta pode ler. Ciclos, feriados e a configuração vão
    inteiros."""
    if escopo is None or col in ("cic", "fer"):
        return [{"id": r["id"], "data": r["data"]} for r in linhas]

    docs = []
    for linha in linhas:
        identificador, dados = linha["id"], linha["data"]
        if col in POR_PESSOA:
            if escopos.chapa_do_documento(identificador) not in escopo:
                continue
        elif col == "bh":
            # um documento por mês, com os lançamentos de várias pessoas
            itens = (dados or {}).get("items") or {}
            dados = {**(dados or {}), "items": {
                k: v for k, v in itens.items()
                if v and escopos.no_escopo(escopo, v.get("mat"))
            }}
        elif col == "tp" and identificador == "sai":
            registros = (dados or {}).get("t") or {}
            dados = {**(dados or {}), "t": {
                k: v for k, v in registros.items()
                if v and escopos.no_escopo(escopo, v.get("chapa"))
            }}
        docs.append({"id": identificador, "data": dados})
    return docs


@bp.route("/api/jornada", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def ler():
    usuario = auth.usuario_logado()
    args = request.args
    session = SessionLocal()
    try:
        if args.get("batidas"):
            mes = args["batidas"]
            if not re.fullmatch(r"\d{4}-\d{2}", mes):
                return erro("Mês inválido.", 400)
            return responder(_batidas(session, usuario, mes))

        if args.get("conferir"):
            vinculo.atualizar(session)
            return responder(_conferir(session, usuario))

        col = args.get("col", "")
        if col in ("fer", "aus"):  # vêm do cadastro único, não da jornada_docs
            from jornada import cadastros  # tardio: cadastros usa este módulo

            doc = cadastros.para_a_jornada(session, usuario, col)
            return responder({"v": doc["v"]} if args.get("ver") else doc)
        if col not in COLS:
            return erro("Coleção inválida.", 400)
        meses = [m for m in args.get("ym", "").split(",") if re.fullmatch(r"\d{4}-\d{2}", m)][:12]
        filtro, parametros = "col = :col", {"col": col}
        if col == "pt" and "ym" in args:
            filtro += " and ym = any(cast(:meses as text[]))"
            parametros["meses"] = meses

        # a versão conta todos os documentos, igual nas duas consultas: a tela
        # só baixa de novo quando ela muda
        if args.get("ver"):
            v = consulta(
                session,
                f"select count(*) as n, to_char(max(atualizado_em), '{FMT_VERSAO}') as m "
                f"from jornada_docs where {filtro}",
                **parametros,
            )[0]
            return responder({"v": f"{v['n']}|{v['m'] or ''}"})

        linhas = consulta(
            session,
            f"select id, data, to_char(atualizado_em, '{FMT_VERSAO}') as m "
            f"from jornada_docs where {filtro} order by id",
            **parametros,
        )
        ultima = max((r["m"] for r in linhas if r["m"]), default="")
        escopo = None if col in ("cic", "fer") else _escopo(session, usuario, False, escala=True)
        return responder({
            "docs": _filtrar_documentos(col, linhas, escopo),
            "v": f"{len(linhas)}|{ultima}",
        })
    finally:
        session.close()


# ------------------------------------------------------------
# Gravação
# ------------------------------------------------------------

def _barrar_por_permissao(configura, op, col, identificador, dados):
    """As regras da Gestão: 'gestor' lá é quem tem configurar_jornada aqui."""
    if col == "tp" and identificador == "sai":
        return "O histórico de desligados é gravado só pela sincronização do cadastro."
    if op == "delete" and col == "tp":
        return "A configuração da jornada não pode ser excluída."
    if configura:
        return None
    if op == "delete":
        return "Só quem configura a Jornada exclui registros."
    if col in ("cic", "fer"):
        return "Só quem configura a Jornada altera ciclos e feriados."
    if col == "tp":
        if op != "update" or identificador != "cfg":
            return "Só quem configura a Jornada altera a configuração."
        chaves = dados.get("t") if isinstance(dados, dict) else None
        if not isinstance(chaves, dict) or set(dados) != {"t"}:
            return "Alteração não permitida."
        if any(not LIVRE.match(k) for k in chaves):
            return "Só quem configura a Jornada altera tipos de equipe e o quadro de horários."
    return None


def _filiacao(session):
    """A base que a tela usa para montar as equipes, com os desligados."""
    linhas = consulta(
        session,
        "select chapa, base, equipe, tipo_equipe, grupo, responsavel from he_base "
        "where grupo in ('Alocado', 'Indireto')",
    )
    filiacao = {r["chapa"]: r for r in linhas}
    for x in _saidas(session):
        if x.get("chapa"):
            filiacao.setdefault(x["chapa"], x)
    return filiacao


def _sem_posicoes_de_fora(dados, escopo):
    """A tela grava sozinha, ao abrir, a posição de cada plantonista no ciclo
    ('of|chapa'), também de quem a conta só vê. Essas saem do lote em vez de
    derrubar as que são dela; as demais chaves continuam recusadas."""
    chaves = dados.get("t") if isinstance(dados, dict) else None
    if not isinstance(chaves, dict):
        return dados
    return {**dados, "t": {
        k: v for k, v in chaves.items()
        if not k.startswith("of|") or escopos.no_escopo(escopo, k[3:])
    }}


def _itens_fora_do_escopo(session, identificador, dados, escopo):
    """Banco de horas: cada lançamento gravado ou apagado tem de ser de alguém
    do escopo."""
    itens = dados.get("items") if isinstance(dados, dict) else None
    if not isinstance(itens, dict) or set(dados) != {"items"}:
        return True
    atuais = consulta(
        session, "select data from jornada_docs where col = 'bh' and id = :id", id=identificador
    )
    atuais = ((atuais[0]["data"] if atuais else None) or {}).get("items") or {}
    for chave, item in itens.items():
        envolvidos = [x for x in (atuais.get(chave), item) if x is not None]
        if any(
            not isinstance(x, dict) or not escopos.no_escopo(escopo, x.get("mat"))
            for x in envolvidos
        ):
            return True
    return False


def _barrar_por_escopo(session, escopo, configura, op, col, identificador, dados):
    """403 quando a gravação sai do que a conta alcança. None se pode."""
    if escopo is None:
        return None

    if col in POR_PESSOA:
        chapa = escopos.chapa_do_documento(identificador)
        matricula = dados.get("mat") if isinstance(dados, dict) else None
        if chapa not in escopo or (matricula is not None and escopos.chp(matricula) != chapa):
            return f"{FORA_DO_ESCOPO}: {identificador}."
        return None

    if col == "bh":
        # "set" e "delete" trocariam os lançamentos de todo mundo no mês
        if op != "update" or _itens_fora_do_escopo(session, identificador, dados, escopo):
            return f"{FORA_DO_ESCOPO}: banco de horas {identificador}."
        return None

    if col == "tp":
        chaves = dados.get("t") if isinstance(dados, dict) else None
        if op != "update" or identificador != "cfg":
            return None if configura and identificador != "cfg" else f"{FORA_DO_ESCOPO}: configuração."
        if not isinstance(chaves, dict) or set(dados) != {"t"}:
            return "Alteração não permitida."
        filiacao = _filiacao(session)
        fora = [
            k for k in chaves
            if not escopos.pode_gravar_chave_cfg(k, escopo, filiacao, configura)
        ]
        if fora:
            return f"{FORA_DO_ESCOPO}: {', '.join(fora[:5])}."
    return None


CONFIRMACAO = re.compile(r"^cf\|")


def _sem_justificativa(session, dados):
    """Mensagem de erro quando a gravação confirma de novo uma escala que já foi
    confirmada (ou desfeita) sem trazer uma justificativa nova. None se está certo.
    A tela já pede; aqui o servidor garante, para quem chamar a API direto."""
    chaves = dados.get("t") if isinstance(dados, dict) else None
    if not isinstance(chaves, dict):
        return None
    pedidas = {k: v for k, v in chaves.items() if CONFIRMACAO.match(k) and isinstance(v, dict) and v.get("sig")}
    if not pedidas:
        return None
    atuais = {}
    for linha in consulta(session, "select id, data from jornada_docs where col = :col and id = :id",
                          col="tp", id="cfg"):
        if linha.get("id") == "cfg" and isinstance(linha.get("data"), dict):
            atuais = (linha["data"].get("t") or {})
    for chave, novo in pedidas.items():
        antigo = atuais.get(chave)
        if not isinstance(antigo, dict) or not antigo:
            continue  # primeira confirmação
        antes = antigo.get("jus") if isinstance(antigo.get("jus"), list) else []
        depois = novo.get("jus") if isinstance(novo.get("jus"), list) else []
        ultima = depois[-1] if depois else None
        texto = str(ultima.get("txt") or "").strip() if isinstance(ultima, dict) else ""
        if len(depois) <= len(antes) or not texto:
            return "Reconfirmar uma equipe já confirmada exige justificativa."
    return None


def _gravar_lote(session, usuario, configura, col, docs, auto=False):
    """'auto' é a Escala atualizando sozinha, ao abrir, a cópia de quem mudou no
    cadastro: quem está fora do escopo de gravação sai do lote, em vez de derrubá-lo."""
    if not configura and col not in ("emps", "aj"):
        return erro("Só quem configura a Jornada grava em lote nesta coleção.", 403)
    if col == "tp" and any(isinstance(d, dict) and str(d.get("id")) == "sai" for d in docs):
        return erro("O histórico de desligados é gravado só pela sincronização do cadastro.", 403)
    if len(docs) > 1000:
        return erro("Documentos demais de uma vez.", 413)

    validos = [
        {"id": str(d["id"]), "data": d["data"]}
        for d in docs
        if isinstance(d, dict) and ID_VALIDO.fullmatch(str(d.get("id") or ""))
        and isinstance(d.get("data"), dict)
    ]
    corpo = _json(validos)
    if len(corpo) > LIMITE_LOTE:
        return erro("Documentos grandes demais.", 413)

    if col == "tp":
        for d in validos:
            if d["id"] == "cfg":
                motivo = _sem_justificativa(session, d["data"])
                if motivo:
                    return erro(motivo, 422)

    escopo = _escopo(session, usuario, True)
    if escopo is not None:
        if col not in POR_PESSOA:
            return erro(f"{FORA_DO_ESCOPO}: gravação em lote de {col}.", 403)
        fora = [
            d["id"] for d in validos
            if _barrar_por_escopo(session, escopo, configura, "set", col, d["id"], d["data"])
        ]
        if fora and auto and col == "emps":
            validos = [d for d in validos if d["id"] not in fora]
            if not validos:
                return responder({"ok": True, "n": 0})
            corpo = _json(validos)
        elif fora:
            return erro(f"{FORA_DO_ESCOPO}: {', '.join(fora[:10])}.", 403)

    if validos:
        consulta(
            session,
            """insert into jornada_docs (col, id, data, atualizado_por)
               select :col, x.id, jsonb_strip_nulls(x.data), :autor
                 from jsonb_to_recordset(cast(:docs as jsonb)) as x(id text, data jsonb)
               on conflict (col, id) do update set
                 data = excluded.data, atualizado_por = excluded.atualizado_por, atualizado_em = now()""",
            col=col, docs=corpo, autor=usuario.get("nome"),
        )
        _registrar_mudancas(session, usuario, col, [d["id"] for d in validos], auto)
        session.commit()
    ids = [d["id"] for d in validos]
    auditar(usuario, "jornada.lote", f"jornada.{col}", "lote", depois={"ids": ids[:500], "n": len(ids)})
    return responder({"ok": True, "n": len(ids)})


@bp.route("/api/jornada", methods=["POST"])
@auth.exige_login
def gravar():
    usuario = auth.usuario_logado()
    permissoes = usuario.get("permissoes") or ()
    configura = auth.CONFIGURAR_JORNADA in permissoes
    if not configura and auth.EDITAR_ESCALA not in permissoes:
        return erro("Seu nível de acesso não permite esta ação.", 403)

    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict):
        return erro("Operação inválida.", 400)
    op, col = corpo.get("op"), corpo.get("col")
    if col in ("fer", "aus"):
        return erro("Feriados e férias são lançados em Cadastros.", 403)

    session = SessionLocal()
    try:
        if op == "setmany" and col in COLS and isinstance(corpo.get("docs"), list):
            return _gravar_lote(session, usuario, configura, col, corpo["docs"], corpo.get("auto") is True)

        if op not in ("set", "update", "delete"):
            return erro("Operação inválida.", 400)
        if col not in COLS:
            return erro("Coleção inválida.", 400)
        identificador = str(corpo.get("id") or "")
        if not ID_VALIDO.fullmatch(identificador):
            return erro("Identificador inválido.", 400)
        dados = corpo.get("data")

        motivo = _barrar_por_permissao(configura, op, col, identificador, dados)
        if not motivo:
            escopo = _escopo(session, usuario, True)
            if escopo is not None and op == "update" and col == "tp" and identificador == "cfg":
                dados = _sem_posicoes_de_fora(dados, escopo)
                if dados == {"t": {}}:
                    return responder({"ok": True})
            motivo = _barrar_por_escopo(session, escopo, configura, op, col, identificador, dados)
        if motivo:
            return erro(motivo, 403)
        if op in ("set", "update") and col == "tp" and identificador == "cfg":
            motivo = _sem_justificativa(session, dados)
            if motivo:
                return erro(motivo, 422)

        if op == "delete":
            antes = consulta(
                session,
                "delete from jornada_docs where col = :col and id = :id returning data",
                col=col, id=identificador,
            )
            _registrar_mudancas(session, usuario, col, [identificador])
            session.commit()
            auditar(usuario, "jornada.excluir", f"jornada.{col}", identificador,
                    antes=_resumo(antes[0]["data"]) if antes else None)
            return responder({"ok": True})

        if not isinstance(dados, dict):
            return erro("Envie os dados em JSON.", 400)
        texto = _json(dados)
        if len(texto) > LIMITE:
            return erro("Documento grande demais.", 413)
        ym = dados.get("ym")
        if not (col == "pt" and isinstance(ym, str) and re.fullmatch(r"\d{4}-\d{2}", ym)):
            ym = None
        novo = "excluded.data" if op == "set" else "jornada_merge(jornada_docs.data, cast(:dados as jsonb))"
        consulta(
            session,
            f"""insert into jornada_docs (col, id, ym, data, atualizado_por)
                values (:col, :id, :ym, jsonb_strip_nulls(cast(:dados as jsonb)), :autor)
                on conflict (col, id) do update set
                  data = {novo}, ym = coalesce(excluded.ym, jornada_docs.ym),
                  atualizado_por = excluded.atualizado_por, atualizado_em = now()""",
            col=col, id=identificador, ym=ym, dados=texto, autor=usuario.get("nome"),
        )
        _registrar_mudancas(session, usuario, col, [identificador])
        session.commit()
        auditar(usuario, "jornada.substituir" if op == "set" else "jornada.alterar",
                f"jornada.{col}", identificador, depois=_resumo(dados))
        return responder({"ok": True})
    finally:
        session.close()
