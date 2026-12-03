-- =====================================================================
-- 01_controle.sql — Tabelas de controle (metadados da extração)
-- Tema 12: Registro de metadados da extração
-- =====================================================================
-- Modelo inspirado no W3C PROV:
--   etl_fonte            -> prov:Entity  (de onde o dado vem)
--   etl_execucao         -> prov:Activity (cada carga), com o script como prov:Agent
--   etl_rejeicao         -> o que a atividade recusou ou anulou
--   etl_qualidade_coluna -> perfil de cada coluna produzido pela atividade
--   id_execucao no destino -> prov:wasGeneratedBy (linhagem por linha)
-- =====================================================================

CREATE TABLE etl_fonte (
    id_fonte        SERIAL PRIMARY KEY,
    codigo          TEXT NOT NULL UNIQUE,          -- ex.: INMET_A409, BCB_SGS_432
    descricao       TEXT NOT NULL,
    tipo_extracao   TEXT NOT NULL CHECK (tipo_extracao IN ('arquivo_csv', 'api_json')),
    url             TEXT,
    parametros      JSONB NOT NULL DEFAULT '{}',   -- valores esperados (estação, série, coordenadas)
    granularidade   TEXT NOT NULL CHECK (granularidade IN ('hora', 'dia')),
    criado_em       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE etl_execucao (
    id_execucao           SERIAL PRIMARY KEY,
    rotulo                TEXT NOT NULL,           -- ex.: E01 (rótulo do plano de execuções)
    id_fonte              INT NOT NULL REFERENCES etl_fonte(id_fonte),
    versao_script         TEXT NOT NULL,
    parametros            JSONB NOT NULL DEFAULT '{}',  -- arquivo lido ou parâmetros da requisição
    inicio                TIMESTAMPTZ NOT NULL DEFAULT now(),
    fim                   TIMESTAMPTZ,
    duracao_ms            NUMERIC(12,1),
    status                TEXT NOT NULL DEFAULT 'em_andamento'
                          CHECK (status IN ('em_andamento', 'sucesso', 'sucesso_com_rejeicoes', 'falha')),
    mensagem_erro         TEXT,
    -- extração
    tentativas            INT NOT NULL DEFAULT 1,
    historico_tentativas  JSONB,                   -- resultado, erro e tempo de cada tentativa
    http_status           INT,
    bytes_lidos           BIGINT,
    hash_sha256           TEXT,
    cabecalho             JSONB,                   -- metadados que vieram dentro do próprio arquivo
    caminho_bruto         TEXT,                    -- cópia bruta guardada (staging)
    -- intervalos
    esperado_inicio       TIMESTAMPTZ,
    esperado_fim          TIMESTAMPTZ,
    recebido_inicio       TIMESTAMPTZ,
    recebido_fim          TIMESTAMPTZ,
    -- contagens
    linhas_esperadas      INT,
    linhas_lidas          INT,
    linhas_gravadas       INT,
    linhas_rejeitadas     INT,                     -- linhas inteiras descartadas
    campos_anulados       INT,                     -- valores isolados recusados e gravados como NULL
    linhas_vazias         INT,                     -- linhas sem nenhuma medição
    chaves_duplicadas     INT                      -- carimbos de tempo repetidos dentro do lote
);

CREATE INDEX ix_execucao_fonte ON etl_execucao(id_fonte);

CREATE TABLE etl_rejeicao (
    id_rejeicao     BIGSERIAL PRIMARY KEY,
    id_execucao     INT NOT NULL REFERENCES etl_execucao(id_execucao),
    numero_linha    INT,                           -- linha no arquivo ou posição no JSON
    chave_bruta     TEXT,                          -- data/hora como veio, para busca
    coluna          TEXT,                          -- NULL quando a linha inteira foi descartada
    valor_bruto     TEXT,
    motivo          TEXT NOT NULL,
    acao            TEXT NOT NULL CHECK (acao IN ('linha_descartada', 'campo_anulado')),
    linha_bruta     TEXT
);

CREATE INDEX ix_rejeicao_execucao ON etl_rejeicao(id_execucao);

CREATE TABLE etl_qualidade_coluna (
    id_execucao          INT NOT NULL REFERENCES etl_execucao(id_execucao),
    coluna               TEXT NOT NULL,
    n_total              INT NOT NULL,
    n_nulos              INT NOT NULL,
    pct_nulos            NUMERIC(5,1) NOT NULL,
    minimo               NUMERIC(10,2),
    maximo               NUMERIC(10,2),
    media                NUMERIC(10,2),
    n_fora_plausivel     INT NOT NULL,             -- passou na faixa física, mas é improvável
    faixa_plausivel      NUMRANGE,
    PRIMARY KEY (id_execucao, coluna)
);
