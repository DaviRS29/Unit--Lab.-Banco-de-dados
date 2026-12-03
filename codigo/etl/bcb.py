"""Extração da série SGS 432 (meta Selic) pela API do Banco Central."""
from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

import requests

import config
from .registro import PerfilColuna, Registro

FONTE = "BCB_SGS_432"
SERIE = 432
FAIXA_FISICA = (0, 100)
FAIXA_PLAUSIVEL = (1, 30)


@dataclass
class Resposta:
    status_code: int
    content: bytes

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.content)


class SessaoOnline:
    """Chama a API real."""
    def get(self, url, params=None, timeout=None) -> Resposta:
        r = requests.get(url, params=params, timeout=timeout)
        return Resposta(r.status_code, r.content)


class SessaoOffline:
    """Imita a API a partir de uma cópia local da série, inclusive o limite de 10 anos (HTTP 406).
    Serve para reproduzir o experimento sem internet e para medir custo sem a variação da rede."""
    def __init__(self, arquivo: Path = config.FIXTURE_BCB):
        self.dados = json.loads(Path(arquivo).read_text(encoding="utf-8"))

    def get(self, url, params=None, timeout=None) -> Resposta:
        ini = datetime.strptime(params["dataInicial"], "%d/%m/%Y").date()
        fim = datetime.strptime(params.get("dataFinal") or date.today().strftime("%d/%m/%Y"), "%d/%m/%Y").date()
        try:
            limite = ini.replace(year=ini.year + 10)
        except ValueError:          # 29/02
            limite = ini.replace(year=ini.year + 10, day=28)
        if fim > limite:
            corpo = {"error": "O sistema aceita uma janela de consulta de, no máximo, 10 anos em séries "
                              "de periodicidade diária"}
            return Resposta(406, json.dumps(corpo, ensure_ascii=False).encode())
        sel = [x for x in self.dados
               if ini <= datetime.strptime(x["data"], "%d/%m/%Y").date() <= fim]
        return Resposta(200, json.dumps(sel, separators=(",", ":")).encode())


def _dia_utc(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


def carregar(conn, reg: Registro, sessao, rotulo: str, data_inicial: str, data_final: str) -> dict:
    params = {"formato": "json", "dataInicial": data_inicial, "dataFinal": data_final}
    url = config.BCB_URL.format(serie=SERIE)
    esp_ini = datetime.strptime(data_inicial, "%d/%m/%Y").date()
    esp_fim = datetime.strptime(data_final, "%d/%m/%Y").date()
    reg.abrir(rotulo, FONTE, {"url": url, **params}, _dia_utc(esp_ini), _dia_utc(esp_fim),
              (esp_fim - esp_ini).days + 1)

    # --- extração com novas tentativas para falhas transitórias
    dados = resp = None
    ultimo_erro = "sem resposta"
    tentativa = 0
    brutos = []
    historico = []   # o que aconteceu em cada tentativa, inclusive as que falharam
    for tentativa in range(1, config.BCB_MAX_TENTATIVAS + 1):
        t0 = time.perf_counter()
        passo = {"tentativa": tentativa, "http_status": None, "bytes": None}
        resp = None
        try:
            resp = sessao.get(url, params=params, timeout=config.BCB_TIMEOUT_S)
        except (requests.Timeout, requests.ConnectionError) as erro:
            ultimo_erro = f"tentativa {tentativa}: {type(erro).__name__}: {erro}"
            passo.update(resultado="erro_de_rede", erro=f"{type(erro).__name__}: {erro}")
        else:
            passo.update(http_status=resp.status_code, bytes=len(resp.content))
            if reg.ativo:
                config.BRUTO.mkdir(parents=True, exist_ok=True)
                destino = config.BRUTO / f"bcb_exec{reg.id_execucao:03d}_{rotulo}_tent{tentativa}.json"
                destino.write_bytes(resp.content)
                brutos.append(str(destino))
            if 400 <= resp.status_code < 500:      # erro do pedido: repetir não adianta
                try:
                    ultimo_erro = f"HTTP {resp.status_code}: {resp.json().get('error', resp.text[:200])}"
                except ValueError:
                    ultimo_erro = f"HTTP {resp.status_code}: {resp.text[:200]}"
                passo.update(resultado="erro_do_pedido", erro=ultimo_erro)
            elif resp.status_code >= 500:
                ultimo_erro = f"tentativa {tentativa}: HTTP {resp.status_code}"
                passo.update(resultado="erro_do_servidor", erro=ultimo_erro)
            else:
                try:
                    dados = resp.json()
                    passo.update(resultado="ok", registros=len(dados))
                except ValueError as erro:
                    ultimo_erro = f"tentativa {tentativa}: JSON inválido ({erro})"
                    passo.update(resultado="json_invalido", erro=str(erro))
        passo["ms"] = round((time.perf_counter() - t0) * 1000, 1)
        historico.append(passo)
        if dados is not None or passo["resultado"] == "erro_do_pedido":
            break
        if tentativa < config.BCB_MAX_TENTATIVAS:
            time.sleep(config.BCB_ESPERA_ENTRE_TENTATIVAS_S * tentativa)

    extra = dict(tentativas=tentativa, http_status=resp.status_code if resp else None,
                 bytes_lidos=len(resp.content) if resp else None,
                 hash_sha256=hashlib.sha256(resp.content).hexdigest() if resp else None,
                 caminho_bruto="; ".join(brutos) or None,
                 historico_tentativas=historico)
    if dados is None:
        reg.falhar(ultimo_erro, **extra)
        return {"status": "falha", "linhas_gravadas": 0, "erro": ultimo_erro}

    # --- validação
    perfil = PerfilColuna("valor", FAIXA_PLAUSIVEL)
    registros, carimbos = [], Counter()
    for pos, item in enumerate(dados, start=1):
        bruto = json.dumps(item, ensure_ascii=False)
        texto_data, texto_valor = str(item.get("data", "")), str(item.get("valor", ""))
        try:
            d = datetime.strptime(texto_data, "%d/%m/%Y").date()
        except ValueError:
            reg.rejeitar(pos, "data_invalida", "linha_descartada", chave_bruta=texto_data, linha_bruta=bruto)
            continue
        try:
            v = float(texto_valor)
        except ValueError:
            reg.rejeitar(pos, "valor_nao_numerico", "linha_descartada", chave_bruta=texto_data,
                         coluna="valor", valor_bruto=texto_valor, linha_bruta=bruto)
            continue
        if not FAIXA_FISICA[0] <= v <= FAIXA_FISICA[1]:
            reg.rejeitar(pos, "fora_faixa_fisica", "linha_descartada", chave_bruta=texto_data,
                         coluna="valor", valor_bruto=texto_valor, linha_bruta=bruto)
            continue
        perfil.add(v)
        carimbos[d] += 1
        registros.append((SERIE, d, v, reg.id_execucao))

    with conn.cursor() as cur:
        with cur.copy("COPY bcb_selic (serie, data, valor, id_execucao) FROM STDIN") as cp:
            for r in registros:
                cp.write_row(r)

    reg.perfil([perfil])
    reg.fechar(
        **extra,
        recebido_inicio=_dia_utc(min(carimbos)) if carimbos else None,
        recebido_fim=_dia_utc(max(carimbos)) if carimbos else None,
        linhas_lidas=len(dados), linhas_gravadas=len(registros), linhas_vazias=0,
        chaves_duplicadas=sum(n - 1 for n in carimbos.values() if n > 1),
    )
    return {"status": "ok", "linhas_gravadas": len(registros)}
