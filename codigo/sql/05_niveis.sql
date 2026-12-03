-- =====================================================================
-- 05_niveis.sql — O que cada rastreador enxerga em cada nível (QP2)
--   nivel0: só dados finais e relatórios (sem registro)
--   nivel1: + etl_fonte e etl_execucao (registro por execução)
--   nivel2: + rejeições, qualidade por coluna, alertas e linhagem por linha
-- Os papéis rastreador_n0/n1/n2 só conseguem ler o próprio esquema.
-- =====================================================================

-- ---------- nível 0 ----------
CREATE SCHEMA nivel0;
CREATE VIEW nivel0.inmet_horario AS
    SELECT id, estacao, data_hora_utc, precipitacao_mm, pressao_mb, pressao_max_mb, pressao_min_mb,
           radiacao_kjm2, temp_c, temp_orvalho_c, temp_max_c, temp_min_c, orvalho_max_c, orvalho_min_c,
           umid_max_pct, umid_min_pct, umid_pct, vento_dir_graus, vento_rajada_ms, vento_vel_ms
    FROM inmet_horario;
CREATE VIEW nivel0.bcb_selic AS SELECT id, serie, data, valor FROM bcb_selic;
CREATE VIEW nivel0.clima_mensal AS SELECT * FROM relatorio.clima_mensal;
CREATE VIEW nivel0.selic_mensal AS SELECT * FROM relatorio.selic_mensal;

-- ---------- nível 1 ----------
CREATE SCHEMA nivel1;
CREATE VIEW nivel1.inmet_horario AS SELECT * FROM nivel0.inmet_horario;
CREATE VIEW nivel1.bcb_selic     AS SELECT * FROM nivel0.bcb_selic;
CREATE VIEW nivel1.clima_mensal  AS SELECT * FROM relatorio.clima_mensal;
CREATE VIEW nivel1.selic_mensal  AS SELECT * FROM relatorio.selic_mensal;
CREATE VIEW nivel1.etl_fonte     AS SELECT * FROM etl_fonte;
CREATE VIEW nivel1.etl_execucao  AS SELECT * FROM etl_execucao;

-- ---------- nível 2 ----------
CREATE SCHEMA nivel2;
CREATE VIEW nivel2.inmet_horario        AS SELECT * FROM inmet_horario;
CREATE VIEW nivel2.bcb_selic            AS SELECT * FROM bcb_selic;
CREATE VIEW nivel2.clima_mensal         AS SELECT * FROM relatorio.clima_mensal;
CREATE VIEW nivel2.selic_mensal         AS SELECT * FROM relatorio.selic_mensal;
CREATE VIEW nivel2.etl_fonte            AS SELECT * FROM etl_fonte;
CREATE VIEW nivel2.etl_execucao         AS SELECT * FROM etl_execucao;
CREATE VIEW nivel2.etl_rejeicao         AS SELECT * FROM etl_rejeicao;
CREATE VIEW nivel2.etl_qualidade_coluna AS SELECT * FROM etl_qualidade_coluna;
CREATE VIEW nivel2.alertas              AS SELECT * FROM vw_alertas;

-- Rastreamento reverso: de qual execução vieram as linhas de um mês?
CREATE FUNCTION nivel2.origem_clima_mes(p_ano INT, p_mes INT)
RETURNS TABLE (id_execucao INT, rotulo TEXT, arquivo TEXT, linhas BIGINT,
               horas_com_temperatura BIGINT, primeira TIMESTAMPTZ, ultima TIMESTAMPTZ)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT h.id_execucao, x.rotulo, x.parametros ->> 'arquivo', COUNT(*), COUNT(h.temp_c),
           MIN(h.data_hora_utc), MAX(h.data_hora_utc)
    FROM inmet_horario h LEFT JOIN etl_execucao x USING (id_execucao)
    WHERE EXTRACT(YEAR FROM h.data_hora_utc AT TIME ZONE 'UTC') = p_ano
      AND EXTRACT(MONTH FROM h.data_hora_utc AT TIME ZONE 'UTC') = p_mes
    GROUP BY 1, 2, 3 ORDER BY 1;
$$;

CREATE FUNCTION nivel2.origem_selic_mes(p_ano INT, p_mes INT)
RETURNS TABLE (id_execucao INT, rotulo TEXT, requisicao TEXT, dias BIGINT, primeiro DATE, ultimo DATE)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    SELECT s.id_execucao, x.rotulo,
           (x.parametros ->> 'dataInicial') || ' a ' || (x.parametros ->> 'dataFinal'),
           COUNT(*), MIN(s.data), MAX(s.data)
    FROM bcb_selic s LEFT JOIN etl_execucao x USING (id_execucao)
    WHERE EXTRACT(YEAR FROM s.data) = p_ano AND EXTRACT(MONTH FROM s.data) = p_mes
    GROUP BY 1, 2, 3 ORDER BY 1;
$$;

-- O que foi descartado ou anulado num período? (útil quando o dado simplesmente não está lá)
-- A data vem de chave_bruta, aceitando AAAA/MM/DD e DD/MM/AAAA.
CREATE FUNCTION nivel2.rejeicoes_por_periodo(p_inicio DATE, p_fim DATE)
RETURNS TABLE (id_execucao INT, rotulo TEXT, motivo TEXT, acao TEXT, coluna TEXT,
               quantidade BIGINT, primeira_data DATE, ultima_data DATE, exemplo_valor TEXT)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
    WITH r AS (
        SELECT r.*, CASE
                   WHEN r.chave_bruta ~ '^\d{4}/\d{2}/\d{2}' THEN to_date(LEFT(r.chave_bruta, 10), 'YYYY/MM/DD')
                   WHEN r.chave_bruta ~ '^\d{2}/\d{2}/\d{4}' THEN to_date(LEFT(r.chave_bruta, 10), 'DD/MM/YYYY')
               END AS dia
        FROM etl_rejeicao r
    )
    SELECT r.id_execucao, x.rotulo, r.motivo, r.acao, r.coluna, COUNT(*), MIN(r.dia), MAX(r.dia),
           MIN(COALESCE(r.valor_bruto, LEFT(r.linha_bruta, 60)))
    FROM r JOIN etl_execucao x USING (id_execucao)
    WHERE r.dia BETWEEN p_inicio AND p_fim
    GROUP BY 1, 2, 3, 4, 5 ORDER BY 1, 6 DESC;
$$;

-- ---------- papéis dos rastreadores ----------
DO $$
DECLARE n INT;
BEGIN
    FOR n IN 0..2 LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rastreador_n' || n) THEN
            EXECUTE format('CREATE ROLE rastreador_n%s LOGIN PASSWORD %L', n, 'nivel' || n);
        END IF;
        EXECUTE format('GRANT USAGE ON SCHEMA nivel%s TO rastreador_n%s', n, n);
        EXECUTE format('GRANT SELECT ON ALL TABLES IN SCHEMA nivel%s TO rastreador_n%s', n, n);
        EXECUTE format('ALTER ROLE rastreador_n%s SET search_path = nivel%s', n, n);
        EXECUTE format('ALTER ROLE rastreador_n%s SET timezone = %L', n, 'UTC');  -- igual ao arquivo
    END LOOP;
END $$;
GRANT EXECUTE ON FUNCTION nivel2.origem_clima_mes(INT, INT) TO rastreador_n2;
GRANT EXECUTE ON FUNCTION nivel2.origem_selic_mes(INT, INT) TO rastreador_n2;
GRANT EXECUTE ON FUNCTION nivel2.rejeicoes_por_periodo(DATE, DATE) TO rastreador_n2;
