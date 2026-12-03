-- Apaga tudo para começar o experimento do zero (os papéis rastreador_n* são mantidos).
DROP SCHEMA IF EXISTS nivel2, nivel1, nivel0, relatorio CASCADE;
DROP VIEW  IF EXISTS vw_alertas CASCADE;
DROP TABLE IF EXISTS inmet_horario, bcb_selic, etl_qualidade_coluna, etl_rejeicao, etl_execucao, etl_fonte CASCADE;
