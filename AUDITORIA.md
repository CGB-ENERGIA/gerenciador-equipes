# Auditoria do Gerenciador de Equipes — 14/12/2026

Feita sobre o branch `jornada-he-folgas` (commit eeab677) e o banco de **teste**. Nada foi gravado na produção.

## Resumo

| Área | Resultado |
|---|---|
| Acesso e permissões (83 rotas) | ok, **1 bug, corrigido** |
| Segurança (senhas, planilhas, telas) | ok |
| Dados no banco de teste (19 verificações) | ok |
| Telas (10 abertas no navegador) | sem erros |
| Bibliotecas | 4 avisos, **corrigidos** (0 agora) |

## Bug encontrado e corrigido

**A planilha de alocações aloca gente em equipe inativa.** Pela tela, o sistema recusa ("Esta equipe está inativa"). Pela planilha, aceita e grava. Testado: a mesma alocação deu erro na tela e foi gravada pela planilha.

Correção: a planilha agora recusa a linha com o mesmo aviso da tela ("Esta equipe está inativa"). Remover alguém de equipe inativa continua permitido, como na tela. Dois testes automáticos novos cobrem os dois casos.

## O que foi conferido

### Acesso

- Todas as 83 rotas do servidor: cada uma exige login e a permissão certa. As 6 abertas (login, sair, sessão, pedido de cadastro, status e integração) não expõem dados; a integração exige chave.
- Visualizador: o bloqueio de gravação fica num ponto só e vale para todas as rotas.
- Justificativa, desligamento e observação somem para quem não pode vê-los, inclusive nas exportações.
- Alocar, remover, trocar, afastar e reativar conferem a base e o tipo de equipe de quem faz. Folgas, Cadastros e Jornada conferem se a pessoa está no escopo de quem grava.

### Segurança

- Senhas guardadas com hash; limite de tentativas de login gravado no banco.
- Planilhas exportadas: texto começando com "=" sai como texto, não como fórmula (evita fórmula maliciosa num nome ou observação).
- Jornada e Horas Extras: nomes e textos são tratados antes de aparecer na tela, não executam código.
- Testes automáticos travados para nunca usar o banco real.

### Dados (banco de teste)

Zero ocorrências de: pessoa em duas vagas, vaga com duas pessoas, alocado em equipe inativa, indireto em vaga de direto, alocado e afastado ao mesmo tempo, vagas ou equipes órfãs, equipes repetidas, indireto com responsável inexistente, usuários repetidos ou sem senha. As 2 pessoas afastadas sem justificativa são desligamentos, que por regra não pedem justificativa.

### Telas

Resumo, Banco de Dados, Indiretos, Vagas, Colaboradores, Usuários, Jornada, Horas Extras e Folgas abriram sem nenhum erro. As consultas mais lentas daqui levam cerca de 3 s (Banco de Dados e Folgas); na produção tendem a ser mais rápidas.

### Bibliotecas

Havia 4 avisos de vulnerabilidade, em ferramentas usadas só para montar o site (Vite, Terser) e num recurso do Quasar para celular que o sistema não usa. As bibliotecas foram atualizadas dentro das versões já permitidas (Quasar 2.36, Vite 8.4): o verificador agora acusa 0. O site compilou e as 9 telas abriram sem erro.

## Limites

- Os tempos de carga das telas não são confiáveis: o navegador de teste estava em segundo plano.
- Bibliotecas do servidor (Python) não passaram por verificador de vulnerabilidades; as versões são recentes.
- Folguista extra, organograma e ocupar vaga de indireto não foram gravados pela tela.
