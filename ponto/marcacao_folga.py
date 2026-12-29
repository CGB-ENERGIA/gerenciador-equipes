"""Marcação de folga: quem trabalhou na folga ganha outro dia de folga.

    POST /api/marcacao-folga/consultar  {dia, chapas}              o que dá para marcar
    POST /api/marcacao-folga            {dia, marcacoes: [{chapa, para}]}
    GET  /api/marcacao-folga?dia=       as folgas marcadas no mês do dia
    POST /api/marcacao-folga/excluir    {dia, chapa}        desfaz a troca do dia trabalhado

A troca muda os dois dias na Escala (jornada_docs, aj/<chapa>): o dia trabalhado vira
trabalho e o dia escolhido vira folga. A nova folga fica no mesmo mês calendário do dia
trabalhado: a de 25/12 só pode ir para outro dia de dezembro, antes ou depois de hoje, desde
que ele não tenha batido ponto nesse dia. Semana sem repouso e mais de 6 dias seguidos geram
aviso, sem impedir. Ponto Diário, Horas Extras e a integração leem a Escala, então mudam juntos.

Cada dia trocado guarda 'tf' (igual ao 't' da gravação), 'par' (o outro dia da troca),
'antes' (o ajuste inteiro que havia, para a exclusão devolver) e 'ant' (o de antes de
qualquer troca, só com o que a confirmação compara). É com eles que a tela da Escala mantém a confirmação da
equipe (motor.js, cfSig): a troca não pede para confirmar de novo. Se alguém mudar o dia à
mão depois, 't' muda, 'tf' deixa de valer e a confirmação volta a ser pedida.
"""

import time
from calendar import monthrange
from datetime import date, timedelta

from flask import Blueprint, request

import auth
from database.database import SessionLocal
from ferias import folgas
from ferias.folgas import roster
from jornada import escala_prevista as escala
from jornada import jornada_escopo as escopos
from jornada import jornada_he as nucleo
from jornada import registro_escala
from ponto import ponto_diario
from ponto import ponto_regras as regras

bp = Blueprint("marcacao_folga", __name__)

MAXIMO = 300  # pessoas de uma vez
AO_REDOR = timedelta(days=7)  # antes e depois do mês, para contar a semana e os dias seguidos


def _br(data):
    return f"{data:%d/%m/%Y}"


def _e_troca(ajuste):
    return bool(ajuste and ajuste.get("tf") and ajuste["tf"] == ajuste.get("t"))


def mes_de(dia):
    """(primeiro, último) dia do mês calendário de 'dia', de onde a nova folga não pode sair."""
    return dia.replace(day=1), dia.replace(day=monthrange(dia.year, dia.month)[1])


def motivo_da_origem(prevista, batidas, data, ajuste=None):
    """Por que este dia não gera folga; '' quando gera."""
    if _e_troca(ajuste) and ajuste.get("c") in escala.TRABALHO and (par := ponto_diario._data(ajuste.get("par"))):
        return f"A folga deste dia já foi marcada para {_br(par)}."
    if data < escala.INICIO_PREVISTO_ESCALA:
        return f"Só vale para dias a partir de {_br(escala.INICIO_PREVISTO_ESCALA)}."
    if not prevista:
        return "Sem escala montada."
    if prevista["cod"] not in regras.FOLGAS and prevista["cod"] != "FE":
        return f"Não havia folga prevista em {_br(data)}."
    if not batidas:
        return f"Não há batida em {_br(data)}."
    return ""


def motivo_do_destino(prevista, batidas, data, origem):
    """Por que este dia não pode receber a folga; '' quando pode: tem de ser dia previsto de
    trabalho e sem batida, mesmo que já tenha passado."""
    if data == origem:
        return "É o próprio dia trabalhado."
    if mes_de(data) != mes_de(origem):
        return f"A folga precisa ficar no mesmo mês do dia trabalhado ({origem:%m/%Y})."
    if data < escala.INICIO_PREVISTO_ESCALA:
        return f"Só vale para dias a partir de {_br(escala.INICIO_PREVISTO_ESCALA)}."
    if prevista and prevista["cod"] in regras.FOLGAS:
        return "Folga já prevista para esta data."
    if prevista and prevista["cod"] == "FE":
        return "Feriado já previsto para esta data."
    if not prevista or not prevista["trabalha"]:
        return "Sem trabalho previsto nesta data (férias, afastamento ou dia em branco)."
    if batidas:
        return "O colaborador trabalhou nesta data."
    return ""


def _situacao_do_dia(prevista, batidas):
    """'T' trabalho, 'F' repouso, 'FE' feriado, '' não se sabe ou não conta (férias, afastamento).
    Feriado não vale como repouso (Termo Aditivo, cl. 4ª, §5º); o sobreaviso sem acionamento, sim."""
    if batidas or (prevista and prevista["trabalha"]):
        return "T"
    if not prevista:
        return ""
    return "F" if prevista["cod"] in regras.FOLGAS else "FE" if prevista["cod"] == "FE" else ""


def _apurado_ate(session):
    """O último dia com batidas carregadas: antes dele, dia de trabalho sem batida não foi trabalhado."""
    return nucleo.consulta(session, "select max(data) as fim from he_batidas where jsonb_array_length(batidas) > 0")[0]["fim"]


def avisos_da_troca(previstos, batidas, origem, destino, apurado=None):
    """O que a troca deixa fora do Termo Aditivo (cl. 5ª, II e III). Só avisa: não impede a marcação.
    Até 'apurado' vale o que foi batido; dali em diante, o previsto. Dia de trabalho sem batida
    interrompe os dias seguidos, mas não vira repouso."""
    def como_fica(d):
        if d in (origem, destino):
            return "T" if d == origem else "F"
        # antes da Escala do mês não há previsto confiável: vale só o que foi batido
        prevista = previstos.get(d) if d >= escala.INICIO_PREVISTO_ESCALA else None
        if apurado and d < apurado and prevista and prevista["trabalha"] and not batidas.get(d):
            return "-"
        return _situacao_do_dia(prevista, batidas.get(d))

    avisos = []
    segunda = origem - timedelta(days=origem.weekday())
    if all(como_fica(segunda + timedelta(days=n)) in ("T", "FE", "-") for n in range(7)):
        avisos.append(f"A semana de {segunda:%d/%m} a {segunda + timedelta(days=6):%d/%m} fica sem folga.")
    de = ate = origem
    while como_fica(de - timedelta(days=1)) == "T":
        de -= timedelta(days=1)
    while como_fica(ate + timedelta(days=1)) == "T":
        ate += timedelta(days=1)
    seguidos = (ate - de).days + 1
    if seguidos > regras.LIMITES["dias_seguidos_max"]:
        avisos.append(f"{seguidos} dias seguidos de trabalho, de {de:%d/%m} a {ate:%d/%m}.")
    return avisos


def _anterior(ajuste):
    """O ajuste do dia antes da troca, no que a confirmação da Escala compara."""
    if ajuste is None:
        return None
    if _e_troca(ajuste):
        return ajuste.get("ant")  # já era uma troca: vale o de antes dela
    if ajuste.get("st") and not ajuste.get("c") and not ajuste.get("em"):
        return None  # só o sinal de sobreaviso trabalhado: a confirmação não o compara
    return {k: ajuste[k] for k in ("c", "tu", "hq") if ajuste.get(k)}


def _turno_batido(emp, ciclo, entrada):
    """Plantão de dois turnos: o turno (A ou B) cuja entrada é a mais perto da que foi batida."""
    if not ciclo or not set("AB") & set(ciclo["p"]):
        return None
    entradas = {k: escala.minutos((emp.get("t" + k) or ciclo.get("t" + k) or [None])[0]) for k in "AB"}
    entradas = {k: v for k, v in entradas.items() if v is not None}
    longe = lambda k: min((entrada - entradas[k]) % 1440, (entradas[k] - entrada) % 1440)  # noqa: E731
    return min(entradas, key=longe) if entradas else None


def ajustes_da_troca(emp, ciclo, ajustes, origem, destino, codigo, entrada, agora):
    """{data: ajuste} dos dois dias. 'codigo' é o da folga trabalhada (o feriado vira
    trabalho em feriado) e 'entrada', a primeira batida dela."""
    de, para = origem.isoformat(), destino.isoformat()
    antes_de, antes_para = ajustes.get(de), ajustes.get(para)

    def marca(anterior, par):
        extra = {"t": agora, "tf": agora, "par": par}
        if (ant := _anterior(anterior)) is not None:
            extra["ant"] = ant
        if anterior:
            extra["antes"] = anterior
        if anterior and anterior.get("em"):
            extra["em"] = True
        return extra

    trabalho = {"c": "TF" if codigo == "FE" else "T", **marca(antes_de, para)}
    if antes_para and antes_para.get("hq"):  # o horário que ele cumpriria no dia trocado vem junto
        trabalho.update({k: antes_para[k] for k in ("hq", "h", "sx", "tu") if antes_para.get(k)})
    elif turno := _turno_batido(emp, ciclo, entrada):
        trabalho["tu"] = turno
    return {de: trabalho, para: {"c": "F", **marca(antes_para, de)}}


def trocas_do_mes(ajustes, de, ate):
    """[(dia trabalhado, nova folga)] das trocas que ainda valem, de 'de' a 'ate'."""
    trabalhados = ((ponto_diario._data(d), a) for d, a in ajustes.items() if _e_troca(a) and a.get("c") in escala.TRABALHO)
    return sorted((d, para) for d, a in trabalhados if d and de <= d <= ate and (para := ponto_diario._data(a.get("par"))))


def motivo_da_exclusao(ajustes, origem, destino):
    """Por que a troca não pode ser desfeita por aqui; '' quando pode: os dois dias têm de estar como ela deixou."""
    aqui, la = ajustes.get(origem.isoformat()), ajustes.get(destino.isoformat())
    if _e_troca(aqui) and _e_troca(la) and la["t"] == aqui["t"]:
        return ""
    if _e_troca(la) and la.get("c") in escala.TRABALHO:
        return f"A folga de {_br(destino)} também foi trocada. Exclua primeiro a marcação dela."
    return f"O dia {_br(destino)} foi alterado na Escala depois da marcação. Acerte os dois dias por lá."


def _batidas(session, chapas, de, ate, previstos):
    """{chapa: {data: batidas}}, com a saída da madrugada no dia em que a jornada começou."""
    por_chapa = {}
    for r in ponto_diario._ler(session, de - timedelta(days=ponto_diario.JANELA), ate + timedelta(days=ponto_diario.ADIANTE), chapas):
        chave = escopos.chp(r["chapa"])
        prevista = ponto_diario._da_escala(previstos.get(chave, {}), r["data"])
        por_chapa.setdefault(chave, []).append(ponto_diario._dia_do_ponto(r, prevista))
    return {chave: {d["data"]: d["p"] for d in regras.ajustar_viradas(dias)} for chave, dias in por_chapa.items()}


def _situacao(session, usuario, dia, chapas, de, ate):
    """As pessoas pedidas que a conta pode gravar, com a escala e as batidas de 'de' a 'ate'."""
    pedidas = {escopos.chp(c) for c in chapas}
    escopo = nucleo._escopo(session, usuario, True)
    pessoas = [p for p in roster(session, com_livres=True)
               if escopos.chp(p["chapa"]) in pedidas and escopos.no_escopo(escopo, p["chapa"])]
    dados = ponto_diario.ler_escala(session, pessoas, min(de, dia), max(ate, dia))
    formas = sorted({c for p in pessoas for c in (p["chapa"], escopos.chp(p["chapa"]))})
    return pessoas, dados, _batidas(session, formas, min(de, dia), max(ate, dia), dados["previstos"])


def _pedido():
    """(corpo, dia) ou (None, None) quando o pedido não vale."""
    corpo = request.get_json(silent=True)
    dia = ponto_diario._data(corpo.get("dia")) if isinstance(corpo, dict) else None
    return (corpo, dia) if dia else (None, None)


@bp.route("/api/marcacao-folga/consultar", methods=["POST"])
@auth.exige_permissao(auth.EDITAR_ESCALA)
def consultar():
    corpo, dia = _pedido()
    chapas = corpo.get("chapas") if corpo else None
    if not isinstance(chapas, list) or not 0 < len(chapas) <= MAXIMO:
        return nucleo.erro(f"Escolha o dia e de 1 a {MAXIMO} colaboradores.", 400)
    session = SessionLocal()
    try:
        de, ate = mes_de(dia)
        de = max(de, escala.INICIO_PREVISTO_ESCALA)
        # os dias de fora do mês entram só para os avisos
        pessoas, dados, batidas = _situacao(session, auth.usuario_logado(), dia, chapas, de - AO_REDOR, ate + AO_REDOR)
        apurado = _apurado_ate(session)
        saida = []
        for p in pessoas:
            chave = escopos.chp(p["chapa"])
            previstos, batidas_dele = dados["previstos"].get(chave, {}), batidas.get(chave, {})
            prevista = previstos.get(dia)
            dias = {}
            for d, x in sorted(previstos.items()):
                if de <= d <= ate:
                    motivo = motivo_do_destino(x, batidas_dele.get(d), d, dia)
                    dias[d.isoformat()] = [x["cod"], motivo, [] if motivo else avisos_da_troca(previstos, batidas_dele, dia, d, apurado)]
            saida.append({
                **{k: p.get(k, "") for k in ("chapa", "nome", "funcao", "base", "equipe", "supervisor")},
                "cod": prevista["cod"] if prevista else "", "batidas": batidas_dele.get(dia, []),
                "motivo": motivo_da_origem(prevista, batidas_dele.get(dia), dia, dados["ajustes"].get(chave, {}).get(dia.isoformat())),
                "dias": dias,
            })
        saida.sort(key=lambda x: x["nome"])
        return nucleo.responder({"dia": dia.isoformat(), "de": de.isoformat(), "ate": ate.isoformat(), "pessoas": saida})
    finally:
        session.close()


def _marcadas(session, usuario, dia, chapa=None):
    """[(pessoa, emps, ajustes, previstos, dia trabalhado, nova folga)] do mês, de quem a conta pode gravar."""
    escopo = nucleo._escopo(session, usuario, True)
    pessoas = [p for p in roster(session, com_livres=True) if escopos.no_escopo(escopo, p["chapa"])
               and (chapa is None or escopos.chp(p["chapa"]) == chapa)]
    de, ate = mes_de(dia)
    dados = ponto_diario.ler_escala(session, pessoas, de - AO_REDOR, ate + AO_REDOR)
    for p in pessoas:
        chave = escopos.chp(p["chapa"])
        ajustes = dados["ajustes"].get(chave, {})
        for origem, destino in trocas_do_mes(ajustes, de, ate):
            yield p, dados["emps"][chave], ajustes, dados["previstos"].get(chave, {}), origem, destino


@bp.route("/api/marcacao-folga", methods=["GET"])
@auth.exige_permissao(auth.EDITAR_ESCALA)
def marcadas():
    dia = ponto_diario._data(request.args.get("dia")) or folgas._hoje()
    session = SessionLocal()
    try:
        lista = list(_marcadas(session, auth.usuario_logado(), dia))
        batidas, apurado = {}, None
        if lista:
            apurado = _apurado_ate(session)
            de, ate = mes_de(dia)
            formas = sorted({c for x in lista for c in (x[0]["chapa"], escopos.chp(x[0]["chapa"]))})
            batidas = _batidas(session, formas, de - AO_REDOR, ate + AO_REDOR, {escopos.chp(x[0]["chapa"]): x[3] for x in lista})
        saida = [{**{k: p.get(k, "") for k in ("chapa", "nome", "funcao", "base", "setor", "gerente", "coordenador", "supervisor", "equipe", "tipo_equipe")},
                  "de": origem.isoformat(), "para": destino.isoformat(),
                  "feriado": ajustes[origem.isoformat()].get("c") == "TF",
                  "avisos": avisos_da_troca(previstos, batidas.get(escopos.chp(p["chapa"]), {}), origem, destino, apurado),
                  "motivo": motivo_da_exclusao(ajustes, origem, destino)}
                 for p, _emp, ajustes, previstos, origem, destino in lista]
        saida.sort(key=lambda x: (x["de"], x["nome"]))
        return nucleo.responder({"mes": dia.isoformat()[:7], "marcadas": saida})
    finally:
        session.close()


# só desfaz se os dois dias ainda são os da troca lida ('tf'); senão não acha linha nenhuma
SQL_EXCLUIR = """
    update jornada_docs
       set data = jsonb_set(data, '{m}', ((data->'m') - cast(:de as text) - cast(:para as text)) || cast(:antes as jsonb)),
           atualizado_por = :autor, atualizado_em = now()
     where col = 'aj' and id = :id
       and data->'m'->cast(:de as text)->>'t' = :tf and data->'m'->cast(:para as text)->>'t' = :tf
    returning id"""


@bp.route("/api/marcacao-folga/excluir", methods=["POST"])
@auth.exige_permissao(auth.EDITAR_ESCALA)
def excluir():
    """Devolve os dois dias da troca ao que eram antes dela."""
    corpo, dia = _pedido()
    chapa = escopos.chp(corpo.get("chapa")) if corpo else ""
    if not chapa:
        return nucleo.erro("Informe o colaborador e o dia trabalhado.", 400)
    usuario = auth.usuario_logado()
    session = SessionLocal()
    try:
        achada = next((x for x in _marcadas(session, usuario, dia, chapa) if x[4] == dia), None)
        if not achada:
            return nucleo.erro("Esta marcação não existe mais.", 404)
        _p, emp, ajustes, _previstos, _origem, para = achada
        if motivo := motivo_da_exclusao(ajustes, dia, para):
            return nucleo.erro(motivo, 409)
        dias = (dia.isoformat(), para.isoformat())
        antes = {d: ajustes[d]["antes"] for d in dias if ajustes[d].get("antes")}
        feito = nucleo.consulta(session, SQL_EXCLUIR, id=str(emp["_id"]), de=dias[0], para=dias[1],
                                tf=str(ajustes[dias[0]]["t"]), antes=nucleo._json(antes), autor=usuario.get("nome"))
        if feito:
            registro_escala.registrar(session, usuario, "folga", [chapa], {chapa: "Troca de folga desfeita"})
        session.commit()
        if not feito:
            return nucleo.erro("A Escala mudou enquanto a tela estava aberta. Atualize e tente de novo.", 409)
        nucleo.auditar(usuario, "jornada.excluir_troca_folga", "jornada.aj", chapa, antes={"de": dias[0], "para": dias[1]})
        return nucleo.responder({"ok": True})
    finally:
        session.close()


SQL_GRAVAR = """
    insert into jornada_docs (col, id, data, atualizado_por)
    select 'aj', x.id, jsonb_build_object('m', x.m), :autor
      from jsonb_to_recordset(cast(:docs as jsonb)) as x(id text, m jsonb)
    on conflict (col, id) do update set
      data = jsonb_set(coalesce(jornada_docs.data, '{}'::jsonb), '{m}',
                       coalesce(jornada_docs.data->'m', '{}'::jsonb) || (excluded.data->'m'), true),
      atualizado_por = excluded.atualizado_por, atualizado_em = now()"""


@bp.route("/api/marcacao-folga", methods=["POST"])
@auth.exige_permissao(auth.EDITAR_ESCALA)
def marcar():
    """Grava as trocas que podem ser feitas e devolve, em 'erros', o motivo de cada chapa recusada."""
    corpo, dia = _pedido()
    marcacoes = corpo.get("marcacoes") if corpo else None
    if not isinstance(marcacoes, list) or not 0 < len(marcacoes) <= MAXIMO:
        return nucleo.erro(f"Informe o dia e de 1 a {MAXIMO} marcações.", 400)
    destinos = {}
    for m in marcacoes:
        chave = escopos.chp(m.get("chapa")) if isinstance(m, dict) else ""
        para: date | None = ponto_diario._data(m.get("para")) if chave else None
        if not para or chave in destinos:
            return nucleo.erro("Cada colaborador precisa de uma data de folga válida, e só uma.", 400)
        destinos[chave] = para

    usuario = auth.usuario_logado()
    session = SessionLocal()
    try:
        pessoas, dados, batidas = _situacao(session, usuario, dia, list(destinos), min(destinos.values()), max(destinos.values()))
        achadas = {escopos.chp(p["chapa"]) for p in pessoas}
        erros = {c: nucleo.FORA_DO_ESCOPO + "." for c in destinos if c not in achadas}
        agora = int(time.time() * 1000)
        docs, trocas = [], []
        for chave in achadas:
            para, previstos, dele = destinos[chave], dados["previstos"].get(chave, {}), batidas.get(chave, {})
            motivo = (motivo_da_origem(previstos.get(dia), dele.get(dia), dia, dados["ajustes"].get(chave, {}).get(dia.isoformat()))
                      or motivo_do_destino(previstos.get(para), dele.get(para), para, dia))
            if motivo:
                erros[chave] = motivo
                continue
            emp = escala.emp_no_dia(dados["emps"][chave], dia)
            novos = ajustes_da_troca(emp, dados["ciclos"].get(emp.get("ciclo")), dados["ajustes"].get(chave, {}),
                                     dia, para, previstos[dia]["cod"], dele[dia][0], agora)
            docs.append({"id": str(emp["_id"]), "m": novos})
            trocas.append({"chapa": chave, "de": dia.isoformat(), "para": para.isoformat()})
        if not trocas:
            return nucleo.responder({"erro": "Nenhuma folga foi marcada: veja o motivo em cada linha.", "erros": erros}, 422)
        nucleo.consulta(session, SQL_GRAVAR, docs=nucleo._json(docs), autor=usuario.get("nome"))
        registro_escala.registrar(session, usuario, "folga", [t["chapa"] for t in trocas],
                                  registro_escala.motivos_da_troca([(t["chapa"], dia, destinos[t["chapa"]]) for t in trocas]))
        session.commit()
        nucleo.auditar(usuario, "jornada.trocar_folga", "jornada.aj", "lote", depois={"trocas": trocas})
        return nucleo.responder({"ok": True, "n": len(trocas), "marcadas": [t["chapa"] for t in trocas], "erros": erros})
    finally:
        session.close()
