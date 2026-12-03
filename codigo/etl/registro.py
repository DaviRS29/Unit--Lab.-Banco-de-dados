"""Registro de metadados da extração.

Cada carga abre uma linha em etl_execucao, acumula rejeições e o perfil das
colunas durante a leitura e, ao final, fecha a execução com contagens, hash,
intervalos e status. Com ativo=False tudo vira no-op: é o modo "sem registro"
usado para medir o custo do próprio registro (QP4).
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from psycopg.types.range import Range

import config


@dataclass
class PerfilColuna:
    """Estatísticas de uma coluna sobre os valores efetivamente gravados."""
    nome: str
    faixa_plausivel: tuple[float, float] | None = None
    n_total: int = 0
    n_nulos: int = 0
    soma: float = 0.0
    minimo: float | None = None
    maximo: float | None = None
    n_fora_plausivel: int = 0

    def add(self, v: float | None) -> None:
        self.n_total += 1
        if v is None:
            self.n_nulos += 1
            return
        self.soma += v
        self.minimo = v if self.minimo is None else min(self.minimo, v)
        self.maximo = v if self.maximo is None else max(self.maximo, v)
        if self.faixa_plausivel and not (self.faixa_plausivel[0] <= v <= self.faixa_plausivel[1]):
            self.n_fora_plausivel += 1

    def linha(self, id_execucao: int) -> tuple:
        validos = self.n_total - self.n_nulos
        pct = round(100.0 * self.n_nulos / self.n_total, 1) if self.n_total else 100.0
        media = round(self.soma / validos, 2) if validos else None
        faixa = Range(self.faixa_plausivel[0], self.faixa_plausivel[1], "[]") if self.faixa_plausivel else None
        return (id_execucao, self.nome, self.n_total, self.n_nulos, pct,
                self.minimo, self.maximo, media, self.n_fora_plausivel, faixa)


@dataclass
class Registro:
    conn: object
    ativo: bool = True
    id_execucao: int | None = None
    _rejeicoes: list = field(default_factory=list)
    _perfis: list = field(default_factory=list)
    _t0: float = 0.0

    # ------------------------------------------------------------------
    def abrir(self, rotulo: str, codigo_fonte: str, parametros: dict,
              esperado_inicio, esperado_fim, linhas_esperadas: int) -> int | None:
        self._rejeicoes, self._perfis = [], []
        self._t0 = time.perf_counter()
        if not self.ativo:
            self.id_execucao = None
            return None
        with self.conn.cursor() as cur:
            cur.execute(
                """INSERT INTO etl_execucao (rotulo, id_fonte, versao_script, parametros,
                                             esperado_inicio, esperado_fim, linhas_esperadas)
                   SELECT %s, id_fonte, %s, %s, %s, %s, %s FROM etl_fonte WHERE codigo = %s
                   RETURNING id_execucao""",
                (rotulo, config.VERSAO_SCRIPT, json.dumps(parametros, ensure_ascii=False),
                 esperado_inicio, esperado_fim, linhas_esperadas, codigo_fonte))
            row = cur.fetchone()
            if row is None:
                raise ValueError(f"Fonte não cadastrada: {codigo_fonte}")
            self.id_execucao = row[0]
        self.conn.commit()   # a execução fica visível mesmo se a carga cair no meio
        return self.id_execucao

    def rejeitar(self, numero_linha: int | None, motivo: str, acao: str, *, chave_bruta: str | None = None,
                 coluna: str | None = None, valor_bruto: str | None = None, linha_bruta: str | None = None) -> None:
        if self.ativo:
            self._rejeicoes.append((self.id_execucao, numero_linha, chave_bruta, coluna,
                                    valor_bruto, motivo, acao, linha_bruta))

    def perfil(self, perfis: list[PerfilColuna]) -> None:
        if self.ativo:
            self._perfis = perfis

    # ------------------------------------------------------------------
    def fechar(self, status: str | None = None, mensagem_erro: str | None = None, **campos) -> None:
        """Grava rejeições, perfil e o resumo da execução. Faz o commit da carga."""
        if not self.ativo:
            self.conn.commit()
            return
        n_linhas = sum(1 for r in self._rejeicoes if r[6] == "linha_descartada")
        n_campos = sum(1 for r in self._rejeicoes if r[6] == "campo_anulado")
        if status is None:
            status = "sucesso_com_rejeicoes" if self._rejeicoes else "sucesso"
        campos.update(status=status, mensagem_erro=mensagem_erro,
                      linhas_rejeitadas=n_linhas, campos_anulados=n_campos,
                      duracao_ms=round((time.perf_counter() - self._t0) * 1000, 1))
        for chave in ("cabecalho", "historico_tentativas"):
            if campos.get(chave) is not None:
                campos[chave] = json.dumps(campos[chave], ensure_ascii=False)
        with self.conn.cursor() as cur:
            if self._rejeicoes:
                with cur.copy("""COPY etl_rejeicao (id_execucao, numero_linha, chave_bruta, coluna,
                                 valor_bruto, motivo, acao, linha_bruta) FROM STDIN""") as cp:
                    for r in self._rejeicoes:
                        cp.write_row(r)
            if self._perfis:
                cur.executemany(
                    """INSERT INTO etl_qualidade_coluna (id_execucao, coluna, n_total, n_nulos, pct_nulos,
                           minimo, maximo, media, n_fora_plausivel, faixa_plausivel)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    [p.linha(self.id_execucao) for p in self._perfis])
            sets = ", ".join(f"{k} = %s" for k in campos)
            cur.execute(f"UPDATE etl_execucao SET {sets}, fim = now() WHERE id_execucao = %s",
                        (*campos.values(), self.id_execucao))
        self.conn.commit()

    def falhar(self, mensagem: str, **campos) -> None:
        """Desfaz a carga parcial e marca a execução como falha (rejeições não são gravadas)."""
        self.conn.rollback()
        self._rejeicoes, self._perfis = [], []
        self.fechar(status="falha", mensagem_erro=mensagem,
                    linhas_gravadas=0, **campos)
