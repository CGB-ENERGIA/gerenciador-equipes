"""Ponto de entrada da API: configura o Flask e junta as rotas.

O código está dividido por assunto: `rotas/` (um arquivo por tela ou planilha) e
`nucleo/` (regras usadas por mais de uma).
"""

import os
import secrets
from datetime import timedelta

from flask import jsonify

from web import app

# liga supervisor/coordenador das vagas às contas a cada gravação
import database.responsaveis_vaga  # noqa: E402,F401

# rotas da página Indiretos (alocação nominal do pessoal indireto)
from rotas.indiretos import bp as bp_indiretos  # noqa: E402

app.register_blueprint(bp_indiretos)

# integração de leitura com outros sistemas (chave própria, sem login de usuário)
from integracoes.integracao import bp as bp_integracao  # noqa: E402

app.register_blueprint(bp_integracao)
from integracoes.integracao_ponto import bp as bp_integracao_ponto  # noqa: E402
app.register_blueprint(bp_integracao_ponto)

# cada import registra as rotas daquele assunto
from rotas import (  # noqa: E402,F401
    acesso,
    alocacao,
    colaboradores,
    equipes,
    planilha_alocacoes,
    planilha_equipes,
    planilha_usuarios,
    resumo,
    usuarios,
)
from nucleo.comum import base_da_secao, funcao_da_vaga, normalizar, padronizar_funcao  # noqa: E402,F401
from nucleo.equipes import gerente_da_vaga  # noqa: E402,F401
from rotas.acesso import CONSULTAS_POR_POST, ROTAS_LIVRES  # noqa: E402,F401
from rotas.colaboradores import validar_cadastro_colaborador, validar_edicao_massa  # noqa: E402,F401
from rotas.planilha_equipes import analisar_planilha_equipes  # noqa: E402,F401

# Controle de Jornada (rotas que a tela da Jornada chama)
from jornada.jornada_he import bp as bp_jornada_he  # noqa: E402
from he.horas_extras import bp as bp_horas_extras  # noqa: E402
from ferias.folgas import bp as bp_folgas  # noqa: E402
from ponto.ponto_diario import bp as bp_ponto_diario  # noqa: E402
from ponto.marcacao_folga import bp as bp_marcacao_folga  # noqa: E402
from jornada.cadastros import bp as bp_cadastros  # noqa: E402
from jornada.mudancas_escala import bp as bp_mudancas_escala  # noqa: E402

app.register_blueprint(bp_jornada_he)
app.register_blueprint(bp_horas_extras)
app.register_blueprint(bp_folgas)
app.register_blueprint(bp_ponto_diario)
app.register_blueprint(bp_marcacao_folga)
app.register_blueprint(bp_cadastros)
app.register_blueprint(bp_mudancas_escala)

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
