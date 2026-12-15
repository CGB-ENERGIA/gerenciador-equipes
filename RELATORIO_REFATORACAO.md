# Relatório: refatoração, otimização e busca de bugs — 14/12/2026

Refatorar é reorganizar o código **sem mudar o que o sistema faz**. Sozinho, não deixa o sistema mais rápido; os ganhos de velocidade vieram de correções específicas, listadas no item 2.

## 1. Organização do código

### Servidor

O `app.py` tinha **6.680 linhas** e agora tem **122**. As rotas estão em `rotas/` (um arquivo por assunto) e as regras compartilhadas em `nucleo/`.

### Telas

As janelas (diálogos) saíram das telas grandes e viraram 17 arquivos em `frontend/src/components/`.

| Tela | Antes | Depois |
|---|---|---|
| Indiretos | 5.436 linhas | 1.891 |
| Banco de Dados | 3.443 | 1.973 |
| Cadastro de Vagas | 2.214 | 1.586 |
| Usuários | 1.586 | 896 |
| Colaboradores | 1.013 | 601 |

Também foram unificados a busca sem acento, o formato de data e o que Jornada e Horas Extras tinham igual.

## 2. Velocidade

Tempos medidos no computador local com o banco de teste (cada ida ao banco leva 150 ms daqui).

| Operação | Antes | Depois |
|---|---|---|
| Conferir planilha de alocações | **101 s** (777 consultas) | **2,4 s** (5) |
| Baixar planilha de usuários | **31,6 s** (239) | **1,7 s** (6) |
| Abrir a sessão | 2,2 s (11) | 1,5 s (6) |
| Qualquer chamada | — | 1 consulta a menos |

Na produção os tempos são outros (o servidor fica mais perto do banco) e não foram medidos, mas a redução de consultas vale lá também. A primeira operação da tabela corria risco de estourar o tempo limite da Vercel.

## 3. Bugs

| Bug | Situação |
|---|---|
| Usuários: o contador "sem mudança" da planilha mostrava sempre 0 (já existia) | corrigido |
| Jornada: aviso de "somente consulta" sumia (criado na primeira parte da refatoração) | achado e corrigido antes de qualquer envio |
| Testes automáticos rodavam com o `.env` apontando para a produção | travado em `tests/conftest.py` |

## Como foi conferido

| Conferência | Resultado |
|---|---|
| Testes automáticos | 459 passaram |
| Código antigo × novo sobre o mesmo banco de teste (60 respostas, 3 perfis) | idênticas |
| Conferência de alocações, antiga × nova, com planilha alterada (remover, trocar, erros) | mesmo resultado |
| 10 janelas comparadas antes × depois (conteúdo e visual), inclusive na versão compilada | idênticas |
| Outras janelas abertas no navegador | sem erros |
| Gravações reais no banco de teste: observação, remover e alocar, cadastrar, editar e excluir colaborador, salvar indireto | funcionaram |

**Incidente no teste:** um filtro que não aplicou fez o teste renomear um colaborador do **banco de teste** (chapa 13795). O nome foi restaurado. A produção não foi tocada.

## O que não foi coberto

- A busca de bugs foi dirigida às partes alteradas; **não é uma auditoria do sistema inteiro**.
- Não foram gravadas pela tela: folguista extra, troca de colaborador, organograma, ocupar vaga (o banco de teste não tem vagas do BID), usuários e edição em massa.
- A tela de Resumo e os arquivos `jornada.html` e `horas-extras.html` não foram divididos.

## Situação

Tudo está **só no computador**: sem commit e sem push. A produção e o branch publicado não mudaram.
