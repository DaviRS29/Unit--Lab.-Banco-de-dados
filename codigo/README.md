# Registro de metadados da extração — código do experimento

Tema 12 do Laboratório de Banco de Dados. Duas fontes, dez execuções, dez erros injetados
e um registro de metadados em PostgreSQL que permite rastrear de onde veio cada número.

## Estrutura

```
codigo/
├── config.py                 caminhos, conexão (PG_DSN) e versão do script
├── rodar_experimento.py      recria o banco e roda as 10 execuções
├── config/
│   ├── fontes.json           cadastro das fontes (INMET A409 e BCB SGS 432)
│   └── execucoes.json        plano das 10 execuções, como a "equipe" configurou
├── etl/
│   ├── registro.py           abre/fecha execução, rejeições e perfil das colunas
│   ├── inmet.py              leitura e validação dos CSV do INMET
│   └── bcb.py                API do Banco Central, com novas tentativas e modo offline
├── sql/                      00_reset … 05_niveis (controle, destino, relatórios, alertas, níveis)
├── experimento/
│   ├── sintomas.md           os 10 sintomas entregues aos rastreadores
│   ├── protocolo_rastreamento.md
│   ├── ficha_rastreamento.csv
│   ├── resumir_ficha.py      QP1: tempos sem x com registro a partir da ficha
│   ├── avaliar_deteccao.py   QP3: alertas automáticos x gabarito
│   ├── medir_custo.py        QP4: tempo e espaço com e sem registro
│   ├── falhas_api.py         mecanismo que injeta falhas na resposta da API
│   └── segredo/              NÃO mostrar aos rastreadores
│       ├── injetar_erros.py  gera dados/entrada/ com os erros nos CSV
│       ├── falhas_api.json   falhas de API por execução
│       ├── gabarito_erros.csv
│       └── execucoes_corretas.json
└── dados/
    ├── bcb_offline/          cópia da série Selic 2020–2026 (para rodar sem internet)
    ├── entrada/              criada pelo injetor
    └── bruto/                respostas brutas da API guardadas pelo registro
```

Os CSV originais do INMET ficam em `../base` (ao lado desta pasta) e nunca são alterados.

## Instalação (Windows)

1. Instale o PostgreSQL (16 ou mais novo) e o Python 3.10 ou mais novo.
2. Crie o banco, no pgAdmin ou no terminal:
   ```
   createdb -U postgres lab_metadados
   ```
3. Nesta pasta, no PowerShell:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   $env:PG_DSN = "postgresql://postgres:SUA_SENHA@localhost:5432/lab_metadados"
   ```

## Como rodar

```
# 1) linha de base: só as anomalias naturais dos dados
python rodar_experimento.py --originais --sem-falhas

# 2) experimento: injeta os erros e roda as 10 execuções
python -m experimento.segredo.injetar_erros
python rodar_experimento.py

# 3) QP3: quantos erros os alertas pegaram sozinhos
python -m experimento.avaliar_deteccao

# 4) rastreamento: rodada sem registro e rodada com registro (ver experimento/protocolo_rastreamento.md)
#    depois de preencher a ficha:
python -m experimento.resumir_ficha

# 5) QP4: custo do registro (recria o banco; rode depois do rastreamento)
python -m experimento.medir_custo --repeticoes 10
```

Sem internet, acrescente `--offline` em `rodar_experimento.py`: a API é imitada a partir da
cópia local, inclusive o erro HTTP 406 da janela acima de 10 anos.

Os resultados ficam em `resultados/` (deteccao.csv, custo_tempo.csv, custo_espaco.csv).

## Consultas úteis

```sql
SELECT * FROM relatorio.clima_mensal ORDER BY ano, mes;
SELECT * FROM relatorio.selic_mensal ORDER BY ano, mes;
SELECT * FROM etl_execucao ORDER BY id_execucao;
SELECT * FROM vw_alertas ORDER BY rotulo, regra;
SELECT * FROM nivel2.origem_clima_mes(2024, 7);
SELECT * FROM nivel2.rejeicoes_por_periodo('2021-03-01', '2021-06-30');
```

## Regras de alerta (vw_alertas)

| Regra | Dispara quando |
|---|---|
| A01 | a execução falhou |
| A02 | a extração precisou de mais de uma tentativa |
| A03 | o conteúdo (hash SHA-256) é idêntico ao de outra execução |
| A04 | gravou menos de 95% das linhas que o período pede |
| A05 | leu mais linhas do que o período comporta |
| A06 | o período recebido é diferente do declarado ou pedido |
| A07 | o período recebido se sobrepõe ao de outra execução da mesma fonte |
| A08 | há carimbos de tempo repetidos no lote |
| A09 | houve linha descartada ou campo anulado |
| A10 | colunas com nulos acima do limite (50%, ou 75% para radiação) |
| A11 | valores possíveis, mas fora da faixa plausível para a fonte |
| A12 | o cabeçalho do arquivo diverge do cadastro da fonte |
