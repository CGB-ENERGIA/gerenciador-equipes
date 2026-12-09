-- Gerente da vaga (disciplina da equipe), ao lado de supervisor e coordenador.
-- GERENTE = nome mostrado nas telas, filtros e planilhas; GERENTE_ID = conta
-- do gerente quando o nome bate com uma conta de nivel Gerente (preenchido
-- sozinho, como SUPERVISOR_ID/COORDENADOR_ID). Vazio = o sistema usa o gerente
-- que vem da hierarquia do coordenador.
--
-- IMPORTANTE: rodar ANTES de publicar o codigo que usa estas colunas. O modelo
-- ComposicaoEquipe passa a le-las, e sem elas no banco toda consulta de vagas falha.

ALTER TABLE composicoes_equipes
    ADD COLUMN IF NOT EXISTS "GERENTE" VARCHAR;

ALTER TABLE composicoes_equipes
    ADD COLUMN IF NOT EXISTS "GERENTE_ID" INTEGER REFERENCES usuarios(id) ON DELETE SET NULL;
