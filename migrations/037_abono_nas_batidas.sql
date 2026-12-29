-- Abono do dia nas batidas (atestado, abono do gestor, meta cumprida...), em minutos.
--
-- Só ACRESCENTA uma coluna em he_batidas, com 0 em todos os dias que já existem. Não altera
-- nem apaga dado. Pode rodar de novo. Rodar ANTES de publicar o código que a usa.
-- Depois de publicar, reenviar a planilha de batidas em Horas Extras > Carga da base:
-- é ela que preenche o abono (colunas HABONO1 e HABONO2).
--
-- CONFERIR ANTES:  select current_database();
-- DEPOIS:          select count(*), sum(abono) from he_batidas;   -- soma 0 até reenviar a planilha

ALTER TABLE he_batidas ADD COLUMN IF NOT EXISTS abono integer NOT NULL DEFAULT 0;
