"""Mecanismo de injeção de falhas na API (o "caos").

Envolve uma sessão HTTP e, conforme um plano por execução, altera a resposta de
uma tentativa específica: simula timeout, troca o separador decimal ou corta a
resposta numa data. O pipeline não sabe que a falha existe: ele só vê a resposta.
O plano em si fica em experimento/segredo/falhas_api.json.
"""
from __future__ import annotations

import json
from datetime import datetime

import requests

from etl.bcb import Resposta


class SessaoComFalhas:
    def __init__(self, base, regras: list[dict]):
        self.base = base
        self.regras = {r["tentativa"]: r for r in regras}
        self.tentativa = 0

    def get(self, url, params=None, timeout=None) -> Resposta:
        self.tentativa += 1
        regra = self.regras.get(self.tentativa)
        if regra and regra["tipo"] == "timeout":
            raise requests.Timeout(f"Read timed out (timeout={timeout})")
        resp = self.base.get(url, params=params, timeout=timeout)
        if not regra or resp.status_code != 200:
            return resp
        dados = resp.json()
        if regra["tipo"] == "virgula_decimal":
            de, ate = (datetime.strptime(regra[k], "%d/%m/%Y").date() for k in ("de", "ate"))
            for x in dados:
                if de <= datetime.strptime(x["data"], "%d/%m/%Y").date() <= ate:
                    x["valor"] = x["valor"].replace(".", ",")
        elif regra["tipo"] == "cortar_apos":
            limite = datetime.strptime(regra["data"], "%d/%m/%Y").date()
            dados = [x for x in dados if datetime.strptime(x["data"], "%d/%m/%Y").date() <= limite]
        return Resposta(200, json.dumps(dados, separators=(",", ":")).encode())
