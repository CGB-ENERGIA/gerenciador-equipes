"""Mudanças da Escala: o previsto congelado na data de corte e o que mudou depois, dia a dia.

    GET  /api/mudancas-escala?de=&ate=[&versao=id]  previsto, atual e histórico de quem a conta vê
    GET  /api/mudancas-escala/meses                 os meses já congelados
    GET  /api/mudancas-escala/previa?mes=AAAA-MM    o que vai entrar no congelamento (Administrador)
    POST /api/mudancas-escala/congelar  {mes, justificativa}             (Administrador)
    POST /api/mudancas-escala/motivo    {motivo, itens: [{chapa, data}]} (quem edita a escala)
    POST /api/mudancas-escala/excel     {linhas}    as mudanças exibidas na tela

O congelamento e o registro estão em jornada/registro_escala.py.
"""

import re
from datetime import timedelta

from flask import Blueprint, request, send_file
from sqlalchemy.exc import DBAPIError, IntegrityError

import auth
from database.database import SessionLocal
from ferias import folgas
from jornada import cadastros
from jornada import jornada_escopo as escopos
from jornada import jornada_he as nucleo
from jornada import registro_escala as registro

bp = Blueprint("mudancas_escala", __name__)

MES = re.compile(r"\d{4}-(0[1-9]|1[0-2])")
PRIMEIRO_MES, ULTIMO_MES = "2026-12", "2028-01"  # os meses que a tela da Escala oferece
DIAS_MAX = 92
COLUNAS = ("CHAPA", "NOME", "FUNÇÃO", "BASE", "EQUIPE", "SUPERVISOR", "COORDENADOR", "GERENTE", "DIA", "PREVISTO", "ATUAL",
           "QUEM MUDOU", "QUANDO", "ONDE", "MOTIVO", "MOTIVO INFORMADO POR")


def _e_administrador(usuario):
    return usuario.get("nivel") == auth.NIVEL_ADMINISTRADOR


def _sem_tabela(falha):
    """A migration 038 ainda não rodou neste banco."""
    if "escala_congel" not in str(falha) and "escala_mudancas" not in str(falha):
        raise falha
    return nucleo.erro("Falta criar as tabelas desta tela no banco (migration 038).", 503)


def _mes_valido(valor):
    mes = str(valor or "")
    return mes if MES.fullmatch(mes) and PRIMEIRO_MES <= mes <= ULTIMO_MES else None


def _quando(valor):
    """Data e hora do Maranhão (UTC-3), que é o que a tela mostra."""
    if not hasattr(valor, "strftime"):
        return str(valor or "")
    if valor.tzinfo:
        valor = (valor - valor.utcoffset()).replace(tzinfo=None) - timedelta(hours=3)
    return valor.strftime("%Y-%m-%dT%H:%M")


def _versoes(session, mes):
    linhas = registro._linhas(
        session, "select id, mes, versao, em, por_nome, justificativa from escala_congelamentos where mes = :mes order by versao desc", mes=mes)
    return [{"id": x["id"], "versao": x["versao"], "em": _quando(x["em"]), "por": x["por_nome"] or "",
             "justificativa": x["justificativa"] or ""} for x in linhas]


def _ler_mes(session, mes, versao, escopo, de, ate, juntas, indice):
    """Junta em 'juntas' os dias deste mês entre 'de' e 'ate'; devolve o congelamento lido."""
    versoes = _versoes(session, mes)
    if not versoes:
        return {"mes": mes, "versao": None, "versoes": []}
    escolhida = next((v for v in versoes if v["id"] == versao), versoes[0])
    if escolhida is versoes[0]:
        registro.conferir(session, mes)
        session.commit()
    dias = [(i, d) for i, d in enumerate(registro.dias_do_mes(mes)) if de <= d <= ate]
    for x in registro._linhas(session, "select chapa, pessoa, previsto, atual, entrou_em from escala_congelada where congelamento_id = :id",
                              id=escolhida["id"]):
        if not escopos.no_escopo(escopo, x["chapa"]):
            continue
        p = juntas.setdefault(x["chapa"], {**registro._doc(x["pessoa"]), "entrou": "", "previsto": [None] * ((ate - de).days + 1), "atual": {}, "historico": []})
        if x["entrou_em"]:
            p["entrou"] = _quando(x["entrou_em"])
        previsto, atual = registro._doc(x["previsto"]), registro._doc(x["atual"])
        for i, d in dias:
            n = (d - de).days
            p["previsto"][n] = indice(previsto[i])
            if atual[i] != previsto[i]:
                p["atual"][n] = indice(atual[i])
    for x in registro._linhas(
            session, """select id, chapa, data, de, para, origem, em, ator_nome, motivo, motivo_por from escala_mudancas
                         where congelamento_id = :id and data between :de and :ate order by id""",
            id=escolhida["id"], de=de, ate=ate):
        p = juntas.get(x["chapa"])
        if p:
            p["historico"].append({
                "dia": str(x["data"])[:10], "de": indice(x["de"]), "para": indice(x["para"]), "em": _quando(x["em"]),
                "por": x["ator_nome"] or "", "onde": registro.ORIGENS.get(x["origem"], x["origem"]),
                "auto": x["origem"] == "cadastro", "motivo": x["motivo"] or "", "motivo_por": x["motivo_por"] or ""})
    return {"mes": mes, "versao": escolhida["id"], "versoes": versoes}


@bp.route("/api/mudancas-escala", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def dados():
    usuario = auth.usuario_logado()
    de, ate = folgas._dia(request.args.get("de")), folgas._dia(request.args.get("ate"))
    if not de or not ate or not 0 <= (ate - de).days < DIAS_MAX:
        return nucleo.erro(f"Escolha um período de até {DIAS_MAX} dias.", 400)
    versao = int(request.args["versao"]) if re.fullmatch(r"\d{1,9}", request.args.get("versao", "")) else None
    session = SessionLocal()
    try:
        escopo = nucleo._escopo(session, usuario, False, escala=True)
        textos = {}
        juntas, lidos, mes = {}, [], de.isoformat()[:7]
        while mes <= ate.isoformat()[:7]:
            lidos.append(_ler_mes(session, mes, versao, escopo, de, ate, juntas, lambda t: textos.setdefault(t, len(textos))))
            mes = (registro.dias_do_mes(mes)[-1] + timedelta(days=1)).isoformat()[:7]
        # onde a pessoa está hoje, para dizer quem mudou de equipe depois do congelamento
        agora = registro._pessoas(session) if juntas else {}
        for chapa, p in juntas.items():
            hoje = agora.get(chapa)
            p["agora"] = hoje["grupo"] if hoje and hoje["grupo"] != p.get("grupo") else ""
        permissoes = usuario.get("permissoes") or ()
        corpo = {
            "de": de.isoformat(), "ate": ate.isoformat(), "meses": lidos, "textos": list(textos),
            "pessoas": sorted(juntas.values(), key=lambda p: (p.get("base", ""), p.get("tipo", ""), p.get("grupo", ""), p.get("nome", ""))),
            "feriados": [f for f in cadastros.lista_feriados(folgas.ler_colecao(session, "feriado")) if de.isoformat() <= f["data"] <= ate.isoformat()],
            "pode": {"congelar": _e_administrador(usuario),
                     "motivo": auth.EDITAR_ESCALA in permissoes and not usuario.get("somente_leitura")},
        }
        return nucleo.responder(corpo)
    except DBAPIError as falha:
        session.rollback()
        return _sem_tabela(falha)
    finally:
        session.close()


@bp.route("/api/mudancas-escala/meses", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def meses():
    """Os meses já congelados, para a escolha do mês: {mês: quando}."""
    session = SessionLocal()
    try:
        return nucleo.responder({"congelados": {m: _quando(x["em"]) for m, x in registro.congelamentos(session).items()}})
    except DBAPIError as falha:
        session.rollback()
        return _sem_tabela(falha)
    finally:
        session.close()


@bp.route("/api/mudancas-escala/previa", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def previa():
    """Quantas pessoas entram no congelamento e em que equipes ainda falta escala."""
    if not _e_administrador(auth.usuario_logado()):
        return nucleo.erro("Só o Administrador congela a escala.", 403)
    mes = _mes_valido(request.args.get("mes"))
    if not mes:
        return nucleo.erro("Mês inválido.", 400)
    session = SessionLocal()
    try:
        versoes = _versoes(session, mes)
        pessoas = registro._pessoas(session)
        todas = registro.escalas_do_mes(session, pessoas, mes)
        com_escala = set(todas)
        escalas = {c: d for c, d in todas.items() if not registro._fora(d)}
        falta = {}
        for chapa, dias in escalas.items():
            vazios = sum(d in ("BR", "?") for d in dias)
            if vazios:
                linha = falta.setdefault(pessoas[chapa]["grupo"], {"pessoas": 0, "dias": 0, "sem_escala": 0})
                linha["pessoas"] += 1
                linha["dias"] += vazios
        for chapa in set(pessoas) - com_escala:
            falta.setdefault(pessoas[chapa]["grupo"], {"pessoas": 0, "dias": 0, "sem_escala": 0})["sem_escala"] += 1
        return nucleo.responder({
            "mes": mes, "pessoas": len(escalas), "versoes": versoes,
            "falta": [{"equipe": k, **v} for k, v in sorted(falta.items())],
        })
    except DBAPIError as falha:
        session.rollback()
        return _sem_tabela(falha)
    finally:
        session.close()


@bp.route("/api/mudancas-escala/congelar", methods=["POST"])
@auth.exige_permissao(auth.VER_JORNADA)
def congelar():
    usuario = auth.usuario_logado()
    if not _e_administrador(usuario):
        return nucleo.erro("Só o Administrador congela a escala.", 403)
    corpo = request.get_json(silent=True)
    corpo = corpo if isinstance(corpo, dict) else {}
    mes, justificativa = _mes_valido(corpo.get("mes")), str(corpo.get("justificativa") or "").strip()
    if not mes:
        return nucleo.erro("Mês inválido.", 400)
    session = SessionLocal()
    try:
        # a tela diz qual versão viu: dois cliques, ou duas pessoas, não criam duas versões
        vale = registro.congelamentos(session, mes).get(mes)
        if (vale["versao"] if vale else 0) != corpo.get("versao", 0):
            return nucleo.erro("Este mês já foi congelado enquanto a tela estava aberta. Atualize e confira.", 409)
        if vale and not justificativa:
            return nucleo.erro("Para congelar de novo, escreva a justificativa.", 422)
        feito = registro.congelar(session, usuario, mes, justificativa)
        session.commit()
    except IntegrityError:
        session.rollback()
        return nucleo.erro("Este mês já foi congelado enquanto a tela estava aberta. Atualize e confira.", 409)
    except DBAPIError as falha:
        session.rollback()
        return _sem_tabela(falha)
    finally:
        session.close()
    nucleo.auditar(usuario, "jornada.congelar_escala", "escala", mes, depois={**feito, "justificativa": justificativa})
    return nucleo.responder({"ok": True, **feito})


@bp.route("/api/mudancas-escala/motivo", methods=["POST"])
@auth.exige_permissao(auth.EDITAR_ESCALA)
def informar_motivo():
    """O motivo vale para o dia: preenche as mudanças dele que ainda não têm e troca o da última."""
    usuario = auth.usuario_logado()
    corpo = request.get_json(silent=True)
    corpo = corpo if isinstance(corpo, dict) else {}
    motivo, itens = str(corpo.get("motivo") or "").strip(), corpo.get("itens")
    if not motivo:
        return nucleo.erro("Escreva o motivo.", 422)
    if not isinstance(itens, list) or not 0 < len(itens) <= 5000:
        return nucleo.erro("Escolha os dias.", 400)
    dias = {(escopos.chp(x.get("chapa")), folgas._dia(x.get("data"))) for x in itens if isinstance(x, dict)}
    if len({d for _, d in dias}) == 0 or any(not c or not d for c, d in dias):
        return nucleo.erro("Escolha os dias.", 400)
    session = SessionLocal()
    try:
        escopo = nucleo._escopo(session, usuario, True)
        if any(not escopos.no_escopo(escopo, c) for c, _ in dias):
            return nucleo.erro(f"{nucleo.FORA_DO_ESCOPO}.", 403)
        valem = registro.congelamentos(session)
        ultimas, sem_motivo = {}, []
        for mes in {d.isoformat()[:7] for _, d in dias} & set(valem):
            for x in registro._linhas(session, "select id, chapa, data, motivo from escala_mudancas where congelamento_id = :id order by id",
                                      id=valem[mes]["id"]):
                chave = (x["chapa"], folgas._dia(x["data"]))
                if chave in dias:
                    ultimas[chave] = x["id"]
                    if not x["motivo"]:
                        sem_motivo.append(x["id"])
        alvo = sorted(set(ultimas.values()) | set(sem_motivo))
        if not alvo:
            return nucleo.erro("Nenhuma mudança nestes dias. Atualize a tela.", 404)
        registro._varios(session, "update escala_mudancas set motivo = :motivo, motivo_por = :por, motivo_em = current_timestamp where id = :id",
                         [{"motivo": motivo, "por": usuario.get("nome"), "id": i} for i in alvo])
        session.commit()
    except DBAPIError as falha:
        session.rollback()
        return _sem_tabela(falha)
    finally:
        session.close()
    nucleo.auditar(usuario, "jornada.motivo_da_mudanca", "escala", "lote", depois={
        "motivo": motivo, "dias": [f"{c}|{d}" for c, d in sorted(ultimas)][:500]})
    return nucleo.responder({"ok": True, "dias": len(ultimas)})


@bp.route("/api/mudancas-escala/excel", methods=["POST"])
@auth.exige_permissao(auth.VER_JORNADA)
def excel():
    corpo = request.get_json(silent=True)
    linhas = corpo.get("linhas") if isinstance(corpo, dict) else None
    if not isinstance(linhas, list) or not linhas:
        return nucleo.erro("Nenhuma mudança para exportar.", 400)
    # a célula do motivo não é cortada: ele não tem limite de tamanho (32 mil é o do próprio Excel)
    def celula(valor):
        texto = str(valor if valor is not None else "")[:32000]
        return f"'{texto}" if texto[:1] in ("=", "+", "-", "@") else texto

    planilha = folgas._planilha("Mudanças da Escala", list(COLUNAS), [[celula(v) for v in x[:len(COLUNAS)]] for x in linhas[:40000] if isinstance(x, list)])
    return send_file(planilha, as_attachment=True, download_name="mudancas-da-escala.xlsx", mimetype=folgas.XLSX)
