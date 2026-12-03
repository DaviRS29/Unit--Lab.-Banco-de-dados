"""Configuração geral do projeto. Ajuste PG_DSN e BASE_INMET por variável de ambiente se precisar."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# Arquivos originais do INMET, como baixados do portal (pasta "base" ao lado de "codigo")
BASE_INMET = Path(os.environ.get("BASE_INMET", RAIZ.parent / "base"))

DADOS = RAIZ / "dados"
ENTRADA_INMET = DADOS / "entrada"          # arquivos que o pipeline lê (após a injeção de erros)
BRUTO = DADOS / "bruto"                    # respostas brutas da API guardadas pelo registro
FIXTURE_BCB = DADOS / "bcb_offline" / "sgs432_2020-01-01_2026-10-31.json"
RESULTADOS = RAIZ / "resultados"

CONFIG = RAIZ / "config"
SQL = RAIZ / "sql"
SEGREDO = RAIZ / "experimento" / "segredo"

PG_DSN = os.environ.get("PG_DSN", "postgresql://postgres:postgres@localhost:5432/lab_metadados")

VERSAO_SCRIPT = "1.0.0"

BCB_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados"
BCB_MAX_TENTATIVAS = 3
BCB_TIMEOUT_S = 30
BCB_ESPERA_ENTRE_TENTATIVAS_S = float(os.environ.get("BCB_ESPERA", "1.0"))
