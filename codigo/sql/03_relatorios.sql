-- =====================================================================
-- 03_relatorios.sql — Relatórios consumidos pelo "usuário final"
-- É aqui que o número estranho aparece. Meses em UTC, como no arquivo.
-- =====================================================================

CREATE SCHEMA relatorio;

CREATE VIEW relatorio.clima_mensal AS
SELECT
    EXTRACT(YEAR  FROM data_hora_utc AT TIME ZONE 'UTC')::INT AS ano,
    EXTRACT(MONTH FROM data_hora_utc AT TIME ZONE 'UTC')::INT AS mes,
    COUNT(*)                                   AS horas_registradas,
    COUNT(temp_c)                              AS horas_com_temperatura,
    ROUND(AVG(temp_c), 1)                      AS temp_media_c,
    MAX(temp_c)                                AS temp_max_c,
    MIN(temp_c)                                AS temp_min_c,
    ROUND(AVG(umid_pct), 1)                    AS umid_media_pct,
    ROUND(SUM(precipitacao_mm), 1)             AS precipitacao_total_mm
FROM inmet_horario
GROUP BY 1, 2;

CREATE VIEW relatorio.selic_mensal AS
SELECT
    EXTRACT(YEAR  FROM data)::INT              AS ano,
    EXTRACT(MONTH FROM data)::INT              AS mes,
    COUNT(*)                                   AS dias_registrados,
    ROUND(AVG(valor), 2)                       AS selic_media,
    MIN(valor)                                 AS selic_min,
    MAX(valor)                                 AS selic_max
FROM bcb_selic
GROUP BY 1, 2;
