# Gerenciador de Equipes

Sistema para administrar equipes, vagas, colaboradores e alocações.

- **Backend:** Flask + SQLAlchemy (uma pasta por assunto; o `app.py` só junta tudo), banco Postgres no Supabase.
- **Frontend:** Vue 3 + Quasar (`frontend/`), roteador em modo hash (`/#/...`).
- **Hospedagem:** Vercel. O frontend compilado (`frontend/dist/spa`) é servido
  como site estático e a API (`/api/*`) roda como função serverless em
  `api/index.py`, que só importa o `app` do `app.py`. Detalhes em
  [docs/DEPLOY.md](docs/DEPLOY.md).

## Pastas

| Pasta | O que tem |
|---|---|
| raiz | `app.py` (junta tudo), `web.py` (o Flask) e `auth.py` (login, níveis, permissões e escopo) |
| `api/` | entrada da função na Vercel |
| `rotas/` | rotas de equipes, vagas, alocação, colaboradores, usuários, Indiretos e planilhas |
| `nucleo/` | regras que mais de uma tela usa |
| `jornada/` | Controle de Jornada: Escala, configuração, ciclos e quem cada conta alcança |
| `ponto/` | Ponto Diário: batidas contra o previsto e alertas da CLT |
| `he/` | Horas Extras: análise, cargas, ponto bruto e o vínculo de cada pessoa |
| `ferias/` | Folgas e Férias, com a programação automática |
| `integracoes/` | leitura para outros sistemas, cada um com a própria chave |
| `database/`, `migrations/` | modelos do banco, importação do cadastro e as migrations SQL |
| `frontend/` | as telas (Vue + Quasar) e os testes delas |
| `scripts/` | servidores de teste e a cópia dos dados da Gestão Administrativa |
| `tests/` | testes automáticos do servidor (`pytest`) |
| `docs/` | deploy e identidade visual |
| `docs/notas/`, `dados/` | anotações de trabalho e planilhas com dados reais; ficam só no computador (fora do git) |

## Telas

Os arquivos ficam em `frontend/src/pages/`.

| Tela | Arquivo | Permissão |
|---|---|---|
| Login e senha nova | `login.vue`, `nova-senha.vue` | — |
| Resumo (`/`, `/resumo`) | `index.vue` | `ver_resumo` |
| Banco de Dados | `banco-dados.vue` | `ver_equipes` |
| Indiretos | `alocacao-indiretos.vue` | `ver_indiretos` |
| Vagas | `cadastro-vagas.vue` | `gerenciar_vagas` (o Visualizador só olha) |
| Jornada (Escala e Configuração) | `jornada.vue` | `ver_jornada`; gravar pede `editar_escala` ou `configurar_jornada` |
| Ponto Diário | `ponto-diario.vue` | `ver_jornada` |
| Folgas e Férias | `folgas.vue` | `ver_jornada` |
| Horas Extras | `horas-extras.vue` | `ver_horas_extras`; a aba Carga da base (cargas e metas) é só do Administrador |
| Colaboradores | `cadastro-colaboradores.vue` | `gerenciar_colaboradores` |
| Usuários | `usuarios.vue` | `gerenciar_usuarios` |

## Configuração local

1. Crie um ambiente virtual e instale as dependências:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

2. Copie `.env.example` para `.env` e preencha `DATABASE_URL` e `SECRET_KEY`.

3. Rode as migrations de `migrations/` em ordem numérica (ver abaixo).

4. Suba a API:

```powershell
python app.py
```

A API responde em `http://127.0.0.1:5000`. Ela **não** serve o frontend: para
ver as telas, rode `npm run dev` dentro de `frontend/`, ou use `vercel dev`,
que reproduz o ambiente de produção (build + função da API + redirects do
`vercel.json`).

`AUTO_CREATE_SCHEMA=true` cria as tabelas automaticamente. Use só em bancos
descartáveis.

## Migrations

Não há Alembic nem tabela de controle: cada arquivo é aplicado à mão, em
ordem, e quase todos usam `IF NOT EXISTS`, então rodar de novo não quebra
nada. Cada arquivo traz no cabeçalho o que conferir antes de rodar.

- `001_add_unique_team.sql`: impede duas equipes com a mesma BASE + PREFIXO.
- `002_add_unique_membro_chapa.sql`: impede o mesmo colaborador em duas vagas.
- `003_add_setor_supervisor_coordenador.sql`: SETOR, SUPERVISOR e COORDENADOR por vaga.
- `004_add_usuarios.sql`: usuários do sistema e os vínculos de cada um.
- `005_add_origem_vaga.sql`: marca a vaga como PADRAO ou EXTRA (Folguista Extra).
- `006_renomear_mestre_para_administrador.sql`: nível MESTRE vira ADMINISTRADOR.
- `007_add_niveis_permissoes.sql`: permissões por nível, personalizáveis pelo Administrador.
- `008_add_hierarquia_usuarios.sql`: hierarquia Gerente → Coordenador → Supervisor (`RESPONSAVEL_ID`).
- `009_add_indice_equipe_id.sql`: índice em `composicoes_equipes.equipe_id`.
- `010_add_secao_tratada_tipo_ccusto.sql`: SEÇÃO_TRATADA e TIPO_CCUSTO em colaboradores (ver `database/depara.py`). Depois de aplicar, rode `python -m database.importacao.recalcular_secao_tipo_ccusto`.
- `011_add_afastado.sql`: status de afastado do colaborador, com justificativa.
- `012_add_tipo_funcao.sql`: TIPO_FUNÇÃO (DIRETO/INDIRETO). Só colaboradores DIRETO aparecem como disponíveis para alocação.
- `013_add_tentativas_login.sql`: registra tentativas de login que falharam, para o limite contra força bruta.
- `014_add_afastado_por.sql`: quem marcou o colaborador como afastado e quando (coluna "Afastado por" nas tabelas). **Rode antes de publicar o código**: sem essas colunas, as consultas de colaboradores falham.
- `015_add_tipo_funcao_alterado.sql`: quem trocou o colaborador entre DIRETO e INDIRETO pela tela, e quando.
- `016_padronizar_funcao_vaga.sql`: deixa a função das vagas em maiúsculas e unifica "Munqueiro/Motorista" em "MOTORISTA". O app grava sempre nesse formato (`funcao_da_vaga` em `nucleo/comum.py`).
- `017_corrigir_grpccusto_zero_final.sql`: devolve o zero final do GRPCCUSTO ("2.17" → "2.170"), perdido quando o Excel guardava o código como número. O app grava sempre com 3 casas (`codigo_grupo_ccusto` em `database/importacao/importar_colaboradores.py`).
- `018_add_alocacoes_indiretos.sql`: tabela da página Indiretos (setor, base e responsável de cada indireto). **Rode antes de usar a página**; sem ela a página mostra erro e a aba Indiretos da exportação do Resumo sai vazia.
- `019_add_observacao_colaborador.sql`: observação livre do colaborador (ex.: férias), com quem escreveu e quando — editada no Banco de Dados, sem mudar status nem vaga. **Rode antes de publicar o código**: o modelo lê as colunas novas e, sem elas, toda consulta de colaboradores falha.
- `020_add_funcao_alocacao_indireto.sql`: função mostrada para o indireto na página Indiretos (uma das que já existem no cadastro), guardada na alocação — o cadastro não muda. **Rode antes de publicar o código**: sem a coluna, a página Indiretos e a aba Indiretos do Resumo falham.
- `021` a `030`: a descrição está no cabeçalho de cada arquivo.
- `031_jornada_horas_extras.sql`: tabelas do Controle de Jornada e das Horas Extras (`he_*`, `jornada_docs`, `jornada_auditoria`). Só estrutura; não altera o que já existe.
- `032_controle_de_folgas.sql`: tabela `folgas_docs` de Folgas e Férias e da configuração da Jornada (rode depois da 031, que cria o histórico).
- `033_sexo_e_limite_de_ferias.sql`: colunas SEXO e DATA_LIMITE_FERIAS no cadastro (rode antes de publicar).
- `034_ponto_bruto.sql`: tabelas do ponto bruto (arquivo do relógio) nas Horas Extras (rode antes de publicar).
- `035_troca_de_chapa_no_ponto_bruto.sql`: guarda as chapas anteriores de cada CPF no ponto bruto (rode antes de publicar).
- `036_reler_ponto_bruto.sql`: apaga as marcações do relógio lidas com os horários trocados (rode uma vez, depois de publicar, e importe o arquivo de novo).
- `038_mudancas_da_escala.sql`: tabelas da tela Mudanças da Escala (o previsto congelado de cada mês e o que mudou depois). Só cria; rode antes de publicar.

Para ensaiar num segundo projeto do Supabase (nunca na produção), crie `.env.teste`
só com a `DATABASE_URL` desse projeto e use:

```powershell
.\.venv\Scripts\python.exe scripts\ambiente_teste.py migration migrations\031_jornada_horas_extras.sql
.\.venv\Scripts\python.exe scripts\ambiente_teste.py servidor
```

### Virada de Jornada e Horas Extras

Com `GESTAO_DATABASE_URL` apontando para o banco da Gestão (só leitura). Sem
`--gravar` os dois primeiros comandos apenas contam:

```powershell
.\.venv\Scripts\python.exe scripts\migrar_jornada_he.py
.\.venv\Scripts\python.exe scripts\migrar_jornada_he.py --destino producao --gravar
.\.venv\Scripts\python.exe scripts\depara_usuarios.py --destino producao
```

## Acesso

O nível **Visualizador** é só de consulta: vê Resumo, Banco de Dados, Indiretos, Jornada, Folgas e Férias e Horas Extras e exporta, dentro do vínculo da conta. Não grava nada (o servidor recusa) e não recebe observações, justificativas nem desligamentos; na Jornada vale a regra que a tela já tinha.

Toda a API exige login, exceto `/api/login`, `/api/logout`, `/api/sessao` e `/api/status`.
Para criar o primeiro usuário, ou recuperar o acesso se ninguém mais consegue
entrar:

```powershell
.\.venv\Scripts\python.exe -m database.criar_usuario_administrador
```

A senha vai para o banco só como hash (scrypt), nunca em texto puro.

### Níveis

Definidos em `auth.py`, em `NIVEIS`. A tela de Usuários lê essa tabela, então
um nível novo aparece no formulário sem mexer no frontend.

| Nível | Permissões padrão | Escopo |
|---|---|---|
| `ADMINISTRADOR` | todas (fixas, não editáveis) | ignora vínculos: vê tudo |
| `GERENTE` | ver resumo/equipes, alocar, editar e remover alocação | herda o escopo dos Coordenadores e Supervisores abaixo dele |
| `COORDENADOR` | idem | herda o escopo dos Supervisores abaixo dele |
| `SUPERVISOR` | idem | só os próprios vínculos |

As permissões de Gerente, Coordenador e Supervisor podem ser personalizadas
em **Usuários > Níveis de acesso** (tabela `niveis_permissoes`). Sem
personalização, valem as do código. O nível `ANALISTA` foi descontinuado
(migration 008).

### Vínculos e hierarquia

- Os **vínculos** dizem quais equipes o usuário enxerga. São pares TIPO/VALOR:
  `BASE`, `TIPO_EQUIPE`, `SETOR` e `EQUIPE` (id de uma equipe específica).
- Cada tipo de vínculo só restringe se estiver cadastrado. Quem tem apenas
  `SETOR=GSTC` vê todo o GSTC, em qualquer base. Quem tem `BASE=BACABAL` +
  `TIPO_EQUIPE=CONSTRUÇÃO` vê só a construção de Bacabal. Os filtros
  presentes valem todos ao mesmo tempo (`auth._escopo_cobre`).
- **Sem nenhum vínculo, o usuário não vê nada.** A regra falha fechada, para
  que uma conta sem escopo nunca vire um curinga.
- A hierarquia é o campo **"Responde a"** (`RESPONSAVEL_ID`): um Supervisor
  responde a um Coordenador, e um Coordenador a um Gerente. Gerente e
  Coordenador enxergam o que **cada** Supervisor abaixo deles enxerga, avaliado
  pessoa a pessoa, mais o vínculo da própria conta. A soma não é misturada,
  para não liberar combinações de base e tipo que nenhum Supervisor tem
  sozinho (`auth.escopos_efetivos`).
- Os vínculos decidem o que o usuário **vê** no Resumo, no Banco de Dados e no
  Cadastro de Vagas (`auth.equipe_visivel`). Já **alocar, editar e remover**
  dependem só da permissão do nível (`auth.pode_realizar_operacao`). Assim um
  Supervisor consegue transferir um colaborador que está numa vaga de outra
  disciplina: a tela mostra de onde ele sai e pede confirmação antes de mover.

### Sessão e login

- `SECRET_KEY` assina o cookie de sessão, que dura 12 horas e é `HttpOnly`,
  `SameSite=Lax` e `Secure` na Vercel. Trocar a chave desloga todo mundo; sem
  ela, cada instância gera a própria chave e as sessões caem de forma
  imprevisível.
- **Limite de tentativas:** 5 falhas por login ou 100 por IP em 15 minutos
  bloqueiam novas tentativas (HTTP 429) até a janela passar. As falhas ficam no
  banco (`tentativas_login`), porque na Vercel cada requisição pode cair numa
  instância diferente. Um login bem-sucedido zera o contador daquele usuário.
  Quem tem `gerenciar_usuarios` vê o selo **bloqueado** na tela de Usuários e
  pode liberar a conta na hora pelo cadeado (`POST /api/usuarios/<id>/desbloquear`).
  O limite por IP não é liberado por conta: ele cai sozinho quando a janela passa.
  A troca da própria senha (`/api/minha-senha`) tem o mesmo limite para a
  senha atual. Se a migration 013 não tiver sido aplicada, o limite
  simplesmente não atua, e o login continua funcionando.
- O filtro de base das telas Resumo e Banco de Dados fica salvo no navegador,
  separado por usuário, e é apagado ao sair.
- Depois do login, a tela volta para a página que a pessoa tentou abrir
  (parâmetro `destino`). Só são aceitos caminhos internos do sistema.

## Testes

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

Os testes não tocam o banco: as regras são exercitadas com objetos de
mentira, então podem rodar com o `.env` apontando para produção.

No frontend, dentro de `frontend/`:

```powershell
node --test tests/*.test.js
npx --no-install oxlint src tests
```

## Vínculo na Jornada e nas Horas Extras

Vem sempre do Gerenciador: inclusão e exclusão na aba Colaboradores, vínculo na
alocação. Não há sincronização manual; `he/vinculo.py` atualiza a `he_base` quando
a tela é aberta e algo mudou (tabela `he_vinculo`, na migration 031).

## Folgas e Férias

Não tem relação com as regras de repouso da Jornada (`ferias/folgas.py`).

- **Baixada:** vence 60 dias corridos depois do último retorno (ou o regime
  informado; 7 dias fora), com saída programada, saída realizada e painel de
  alertas (vencido, crítico, atenção, planejar, em dia, em folga, sem dados).
  Só entra quem o superior marcar.
- **Férias:** a data limite é a do cadastro de colaboradores (planilha, tela ou
  planilha do DP); crítico com menos de 90 dias, próximo de 90 a 180.
- **Gráficos de férias:** saídas por mês do ano escolhido (detalhe por tipo de
  função) e, por tipo de função, a programação (total do grupo ÷ 12) e o
  vencimento (data limite). O tipo de função segue o vínculo de equipe.

Férias e afastamentos lançados aqui já aparecem preenchidos na Jornada.

## Configuração da Jornada

Em Jornada › Configuração: feriados, início das equipes, tipos, horários, ciclos
e os colaboradores na escala. Férias e afastamentos ficam em Folgas e Férias.
As gravações passam por `jornada/cadastros.py` (feriados e ausências ficam na
`folgas_docs` da migration 032).
