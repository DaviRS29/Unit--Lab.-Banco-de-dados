-- =====================================================================
-- 02_destino.sql — Tabelas de destino
-- =====================================================================
-- As tabelas de destino não impõem unicidade de data/hora. Isso imita uma
-- carga por acréscimo comum e é proposital: duplicações passam sem erro, e
-- cabe ao registro de metadados mostrar de onde vieram.
-- id_execucao é a linhagem por linha (fica NULL quando o registro está desligado).
-- =====================================================================

CREATE TABLE inmet_horario (
    id                  BIGSERIAL PRIMARY KEY,
    estacao             TEXT NOT NULL,
    data_hora_utc       TIMESTAMPTZ NOT NULL,
    precipitacao_mm     NUMERIC(7,2),
    pressao_mb          NUMERIC(7,2),
    pressao_max_mb      NUMERIC(7,2),
    pressao_min_mb      NUMERIC(7,2),
    radiacao_kjm2       NUMERIC(8,2),
    temp_c              NUMERIC(5,2),
    temp_orvalho_c      NUMERIC(5,2),
    temp_max_c          NUMERIC(5,2),
    temp_min_c          NUMERIC(5,2),
    orvalho_max_c       NUMERIC(5,2),
    orvalho_min_c       NUMERIC(5,2),
    umid_max_pct        NUMERIC(5,1),
    umid_min_pct        NUMERIC(5,1),
    umid_pct            NUMERIC(5,1),
    vento_dir_graus     NUMERIC(5,1),
    vento_rajada_ms     NUMERIC(5,1),
    vento_vel_ms        NUMERIC(5,1),
    id_execucao         INT REFERENCES etl_execucao(id_execucao)
);

CREATE INDEX ix_inmet_data ON inmet_horario(data_hora_utc);
CREATE INDEX ix_inmet_execucao ON inmet_horario(id_execucao);

CREATE TABLE bcb_selic (
    id                  BIGSERIAL PRIMARY KEY,
    serie               INT NOT NULL,
    data                DATE NOT NULL,
    valor               NUMERIC(6,2) NOT NULL,
    id_execucao         INT REFERENCES etl_execucao(id_execucao)
);

CREATE INDEX ix_selic_data ON bcb_selic(data);
CREATE INDEX ix_selic_execucao ON bcb_selic(id_execucao);
