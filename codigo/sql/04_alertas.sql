-- =====================================================================
-- 04_alertas.sql — Detecção automática a partir dos metadados (QP3)
-- Cada regra lê só as tabelas de controle, nunca o dado de destino.
-- =====================================================================

CREATE VIEW vw_alertas AS
WITH e AS (
    SELECT x.*, f.codigo AS fonte, f.parametros AS param_fonte
    FROM etl_execucao x JOIN etl_fonte f USING (id_fonte)
)
-- A01: execução terminou em falha
SELECT id_execucao, rotulo, fonte, 'A01' AS regra, 'alta' AS severidade,
       'Execução falhou: ' || COALESCE(mensagem_erro, '?') AS detalhe
FROM e WHERE status = 'falha'

UNION ALL -- A02: precisou de nova tentativa
SELECT id_execucao, rotulo, fonte, 'A02', 'media',
       'Extração precisou de ' || tentativas || ' tentativas: '
       || (SELECT string_agg('t' || (p ->> 'tentativa') || ' ' || (p ->> 'resultado')
                             || COALESCE(' (' || LEFT(p ->> 'erro', 40) || ')', ''), '; ')
           FROM jsonb_array_elements(historico_tentativas) p)
FROM e WHERE tentativas > 1

UNION ALL -- A03: mesmo conteúdo (hash) já carregado por outra execução
SELECT e.id_execucao, e.rotulo, e.fonte, 'A03', 'alta',
       'Conteúdo idêntico ao da execução ' || o.rotulo || ' (hash ' || LEFT(e.hash_sha256, 12) || ')'
FROM e JOIN etl_execucao o
  ON o.hash_sha256 = e.hash_sha256 AND o.id_execucao < e.id_execucao

UNION ALL -- A04: gravou bem menos linhas do que o intervalo pede
SELECT id_execucao, rotulo, fonte, 'A04', 'alta',
       'Gravadas ' || linhas_gravadas || ' de ' || linhas_esperadas || ' linhas esperadas ('
       || ROUND(100.0 * linhas_gravadas / NULLIF(linhas_esperadas, 0), 1) || '%)'
FROM e WHERE status <> 'falha' AND linhas_gravadas < 0.95 * linhas_esperadas

UNION ALL -- A05: leu mais linhas do que o intervalo comporta
SELECT id_execucao, rotulo, fonte, 'A05', 'media',
       'Lidas ' || linhas_lidas || ' linhas para ' || linhas_esperadas || ' esperadas'
FROM e WHERE linhas_lidas > linhas_esperadas

UNION ALL -- A06: período recebido diferente do pedido/declarado
SELECT id_execucao, rotulo, fonte, 'A06', 'alta',
       'Recebido ' || to_char(recebido_inicio AT TIME ZONE 'UTC', 'YYYY-MM-DD') || ' a '
       || to_char(recebido_fim AT TIME ZONE 'UTC', 'YYYY-MM-DD') || ', esperado '
       || to_char(esperado_inicio AT TIME ZONE 'UTC', 'YYYY-MM-DD') || ' a '
       || to_char(esperado_fim AT TIME ZONE 'UTC', 'YYYY-MM-DD')
FROM e
WHERE status <> 'falha' AND recebido_inicio IS NOT NULL
  AND (recebido_inicio::date <> esperado_inicio::date OR recebido_fim::date <> esperado_fim::date)

UNION ALL -- A07: período recebido se sobrepõe ao de outra execução da mesma fonte
SELECT e.id_execucao, e.rotulo, e.fonte, 'A07', 'alta',
       'Período sobreposto ao da execução ' || o.rotulo || ' ('
       || to_char(GREATEST(e.recebido_inicio, o.recebido_inicio) AT TIME ZONE 'UTC', 'YYYY-MM-DD') || ' a '
       || to_char(LEAST(e.recebido_fim, o.recebido_fim) AT TIME ZONE 'UTC', 'YYYY-MM-DD') || ')'
FROM e JOIN etl_execucao o
  ON o.id_fonte = e.id_fonte AND o.id_execucao < e.id_execucao
 AND e.recebido_inicio IS NOT NULL AND o.recebido_inicio IS NOT NULL
 AND tstzrange(e.recebido_inicio, e.recebido_fim, '[]') && tstzrange(o.recebido_inicio, o.recebido_fim, '[]')

UNION ALL -- A08: carimbos de tempo repetidos dentro do mesmo lote
SELECT id_execucao, rotulo, fonte, 'A08', 'alta',
       chaves_duplicadas || ' carimbos de tempo repetidos no lote'
FROM e WHERE chaves_duplicadas > 0

UNION ALL -- A09: houve rejeição (um lote limpo tem zero)
SELECT id_execucao, rotulo, fonte, 'A09',
       CASE WHEN linhas_rejeitadas + campos_anulados > 0.01 * linhas_lidas THEN 'alta' ELSE 'media' END,
       linhas_rejeitadas || ' linhas descartadas e ' || campos_anulados || ' campos anulados'
FROM e WHERE linhas_rejeitadas + campos_anulados > 0

UNION ALL -- A10: colunas com nulos acima do limite (radiação é nula à noite, limite maior)
SELECT q.id_execucao, e.rotulo, e.fonte, 'A10',
       CASE WHEN MAX(q.pct_nulos) >= 99.9 THEN 'alta' ELSE 'media' END,
       COUNT(*) || ' colunas com nulos acima do limite: '
       || string_agg(q.coluna || ' ' || q.pct_nulos || '%', ', ' ORDER BY q.pct_nulos DESC, q.coluna)
FROM etl_qualidade_coluna q JOIN e USING (id_execucao)
WHERE q.pct_nulos > CASE WHEN q.coluna LIKE 'radiacao%' THEN 75 ELSE 50 END
GROUP BY q.id_execucao, e.rotulo, e.fonte

UNION ALL -- A11: valores fisicamente possíveis, mas fora do plausível para a fonte
SELECT q.id_execucao, e.rotulo, e.fonte, 'A11', 'media',
       string_agg(q.coluna || ': ' || q.n_fora_plausivel || ' fora de ' || q.faixa_plausivel
                  || ' (mín ' || q.minimo || ', máx ' || q.maximo || ')', '; '
                  ORDER BY q.n_fora_plausivel DESC, q.coluna)
FROM etl_qualidade_coluna q JOIN e USING (id_execucao)
WHERE q.n_fora_plausivel > 0
GROUP BY q.id_execucao, e.rotulo, e.fonte

UNION ALL -- A12: metadados do cabeçalho do arquivo divergem do cadastro da fonte
SELECT e.id_execucao, e.rotulo, e.fonte, 'A12', 'media',
       'Cabeçalho: ' || k.chave || ' = ' || (e.cabecalho ->> k.chave)
       || ', cadastro = ' || (e.param_fonte ->> k.chave)
FROM e CROSS JOIN LATERAL jsonb_object_keys(e.param_fonte) AS k(chave)
WHERE e.cabecalho ? k.chave
  AND (e.cabecalho ->> k.chave) IS DISTINCT FROM (e.param_fonte ->> k.chave);
