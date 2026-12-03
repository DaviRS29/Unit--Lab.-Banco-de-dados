"""Extração dos CSV anuais das estações automáticas do INMET."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .registro import PerfilColuna, Registro

FONTE = "INMET_A409"

# (coluna de destino, posição no CSV, faixa física = rejeita, faixa plausível em Aracaju = só alerta)
COLUNAS = [
    ("precipitacao_mm",  2, (0, 200),      (0, 100)),
    ("pressao_mb",       3, (850, 1100),   (990, 1035)),
    ("pressao_max_mb",   4, (850, 1100),   (990, 1035)),
    ("pressao_min_mb",   5, (850, 1100),   (990, 1035)),
    ("radiacao_kjm2",    6, (0, 6000),     (0, 4500)),
    ("temp_c",           7, (-10, 50),     (18, 36)),
    ("temp_orvalho_c",   8, (-20, 40),     (10, 30)),
    ("temp_max_c",       9, (-10, 50),     (18, 36)),
    ("temp_min_c",      10, (-10, 50),     (18, 36)),
    ("orvalho_max_c",   11, (-20, 40),     (10, 30)),
    ("orvalho_min_c",   12, (-20, 40),     (10, 30)),
    ("umid_max_pct",    13, (0, 100),      (30, 100)),
    ("umid_min_pct",    14, (0, 100),      (30, 100)),
    ("umid_pct",        15, (0, 100),      (30, 100)),
    ("vento_dir_graus", 16, (0, 360),      (0, 360)),
    ("vento_rajada_ms", 17, (0, 60),       (0, 30)),
    ("vento_vel_ms",    18, (0, 50),       (0, 20)),
]
N_CAMPOS = 20  # 19 campos + vazio final (a linha termina em ';')

CHAVES_CABECALHO = {
    "REGIAO": "regiao", "UF": "uf", "ESTACAO": "estacao", "CODIGO (WMO)": "codigo",
    "LATITUDE": "latitude", "LONGITUDE": "longitude", "ALTITUDE": "altitude",
    "DATA DE FUNDACAO": "data_fundacao",
}
PERIODO_NO_NOME = re.compile(r"(\d{2}-\d{2}-\d{4})_A_(\d{2}-\d{2}-\d{4})", re.I)


def _periodo_declarado(nome: str):
    m = PERIODO_NO_NOME.search(nome)
    if not m:
        return None, None, None
    ini = datetime.strptime(m.group(1), "%d-%m-%Y").replace(tzinfo=timezone.utc)
    fim = datetime.strptime(m.group(2), "%d-%m-%Y").replace(tzinfo=timezone.utc) + timedelta(hours=23)
    horas = int((fim - ini).total_seconds() // 3600) + 1
    return ini, fim, horas


def _numero(texto: str) -> float:
    return float(texto.replace(",", "."))


def carregar(conn, reg: Registro, caminho: Path, rotulo: str) -> dict:
    """Lê um CSV do INMET, valida e grava em inmet_horario. Devolve um resumo."""
    esp_ini, esp_fim, esp_linhas = _periodo_declarado(caminho.name)
    reg.abrir(rotulo, FONTE, {"arquivo": caminho.name}, esp_ini, esp_fim, esp_linhas)
    base = dict(bytes_lidos=None, hash_sha256=None, caminho_bruto=str(caminho))
    try:
        bruto = caminho.read_bytes()
    except OSError as erro:
        reg.falhar(f"Arquivo ilegível: {erro}", **base)
        return {"status": "falha", "linhas_gravadas": 0}
    base.update(bytes_lidos=len(bruto), hash_sha256=hashlib.sha256(bruto).hexdigest())

    linhas = bruto.decode("latin-1").split("\n")
    if linhas and linhas[-1] == "":
        linhas.pop()
    linhas = [l.rstrip("\r") for l in linhas]

    # --- cabeçalho: 8 linhas "CHAVE:;valor" e a linha de nomes de coluna
    cabecalho = {}
    for l in linhas[:8]:
        chave, _, valor = l.partition(";")
        chave = chave.rstrip(":").strip()
        if chave in CHAVES_CABECALHO:
            cabecalho[CHAVES_CABECALHO[chave]] = valor.strip()
    if len(linhas) < 9 or not linhas[8].startswith("Data;Hora UTC"):
        reg.falhar("Cabeçalho de colunas não encontrado na linha 9", cabecalho=cabecalho, **base)
        return {"status": "falha", "linhas_gravadas": 0}
    estacao = cabecalho.get("codigo", "?")

    perfis = [PerfilColuna(nome, plaus) for nome, _, _, plaus in COLUNAS]
    registros, carimbos = [], Counter()
    lidas = vazias = 0
    for numero, linha in enumerate(linhas[9:], start=10):
        lidas += 1
        campos = linha.split(";")
        chave = ";".join(campos[:2])
        if len(campos) != N_CAMPOS:
            reg.rejeitar(numero, "numero_de_colunas", "linha_descartada", chave_bruta=chave, linha_bruta=linha)
            continue
        try:
            ts = datetime.strptime(f"{campos[0]} {campos[1]}", "%Y/%m/%d %H%M UTC").replace(tzinfo=timezone.utc)
        except ValueError:
            reg.rejeitar(numero, "data_hora_invalida", "linha_descartada", chave_bruta=chave, linha_bruta=linha)
            continue
        valores = []
        for (nome, pos, (fmin, fmax), _), perfil in zip(COLUNAS, perfis):
            texto = campos[pos].strip()
            v = None
            if texto:
                try:
                    v = _numero(texto)
                except ValueError:
                    reg.rejeitar(numero, "valor_nao_numerico", "campo_anulado", chave_bruta=chave,
                                 coluna=nome, valor_bruto=texto)
                else:
                    if not fmin <= v <= fmax:
                        reg.rejeitar(numero, "fora_faixa_fisica", "campo_anulado", chave_bruta=chave,
                                     coluna=nome, valor_bruto=texto)
                        v = None
            perfil.add(v)
            valores.append(v)
        if all(v is None for v in valores):
            vazias += 1
        carimbos[ts] += 1
        registros.append((estacao, ts, *valores, reg.id_execucao))

    with conn.cursor() as cur:
        cols = ", ".join(["estacao", "data_hora_utc", *(c[0] for c in COLUNAS), "id_execucao"])
        with cur.copy(f"COPY inmet_horario ({cols}) FROM STDIN") as cp:
            for r in registros:
                cp.write_row(r)

    reg.perfil(perfis)
    reg.fechar(
        cabecalho=cabecalho, **base,
        recebido_inicio=min(carimbos) if carimbos else None,
        recebido_fim=max(carimbos) if carimbos else None,
        linhas_lidas=lidas, linhas_gravadas=len(registros), linhas_vazias=vazias,
        chaves_duplicadas=sum(n - 1 for n in carimbos.values() if n > 1),
    )
    return {"status": "ok", "linhas_gravadas": len(registros)}
