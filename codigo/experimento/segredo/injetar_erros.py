"""Gera dados/entrada/ a partir dos CSV originais do INMET, inserindo os erros planejados.

Uso:  python -m experimento.segredo.injetar_erros

Os originais (pasta base) nunca são alterados. Cada erro é determinístico, então
rodar de novo gera exatamente os mesmos arquivos. NÃO mostre esta pasta aos rastreadores.
Os erros de API (E08, E09) ficam em falhas_api.json; os de configuração (E09, E10)
estão no próprio config/execucoes.json, como estariam numa equipe real.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import config  # noqa: E402

NOME = "INMET_NE_SE_A409_ARACAJU_01-01-{a}_A_31-12-{a}.CSV"
NOME_2026 = "INMET_NE_SE_A409_ARACAJU_01-01-2026_A_31-10-2026.CSV"
TEMP, UMID = 7, 15


def _ler(nome: str) -> list[str]:
    return (config.BASE_INMET / nome).read_bytes().decode("latin-1").split("\n")


def _gravar(nome: str, linhas: list[str]) -> None:
    (config.ENTRADA_INMET / nome).write_bytes("\n".join(linhas).encode("latin-1"))


def _mapear(linhas, cond, func):
    """Aplica func(campos) às linhas de dados cujo campo de data satisfaz cond(data)."""
    n = 0
    for i in range(9, len(linhas)):
        campos = linhas[i].split(";")
        if len(campos) > 2 and cond(campos[0]):
            func(campos)
            linhas[i] = ";".join(campos)
            n += 1
    return n


def main() -> None:
    config.ENTRADA_INMET.mkdir(parents=True, exist_ok=True)

    # ERRO 1 (E01, 2020): temperatura exportada em °F por 3 dias (10 a 12/07/2020)
    l = _ler(NOME.format(a=2020))
    def para_f(c):
        if c[TEMP].strip():
            c[TEMP] = f"{float(c[TEMP].replace(',', '.')) * 9 / 5 + 32:.1f}".replace(".", ",")
    n = _mapear(l, lambda d: "2020/07/10" <= d <= "2020/07/12", para_f)
    _gravar(NOME.format(a=2020), l)
    print(f"E01: {n} linhas com temperatura em °F")

    # ERRO 2 (E02, 2021): o dia 15/03/2021 reenviado no fim do arquivo (24 linhas duplicadas)
    l = _ler(NOME.format(a=2021))
    fim = l.pop() if l[-1] == "" else None
    bloco = [x for x in l[9:] if x.startswith("2021/03/15;")]
    l += bloco
    if fim is not None:
        l.append(fim)
    _gravar(NOME.format(a=2021), l)
    print(f"E02: {len(bloco)} linhas duplicadas no fim do arquivo")

    # ERRO 3 (E03, 2022): download interrompido em 20/11/2022 13h UTC, no meio da linha
    l = _ler(NOME.format(a=2022))
    corte = next(i for i, x in enumerate(l) if x.startswith("2022/11/20;1300 UTC"))
    l = l[:corte] + [l[corte][:28]]
    _gravar(NOME.format(a=2022), l)
    print(f"E03: arquivo cortado na linha {corte + 1}")

    # ERRO 4 (E04, 2023): colunas de temperatura e umidade trocadas em dezembro/2023
    l = _ler(NOME.format(a=2023))
    def trocar(c):
        c[TEMP], c[UMID] = c[UMID], c[TEMP]
    n = _mapear(l, lambda d: d.startswith("2023/12/"), trocar)
    _gravar(NOME.format(a=2023), l)
    print(f"E04: {n} linhas com temperatura e umidade trocadas")

    # ERRO 5 (E05, 2024): agosto/2024 com data no formato DD/MM/AAAA
    l = _ler(NOME.format(a=2024))
    def data_br(c):
        a, m, d = c[0].split("/")
        c[0] = f"{d}/{m}/{a}"
    n = _mapear(l, lambda d: d.startswith("2024/08/"), data_br)
    _gravar(NOME.format(a=2024), l)
    print(f"E05: {n} linhas com data DD/MM/AAAA")

    # ERRO 6 (E06, 2025): o arquivo de 2024 (já com o erro 5) entregue com o nome de 2025
    shutil.copyfile(config.ENTRADA_INMET / NOME.format(a=2024), config.ENTRADA_INMET / NOME.format(a=2025))
    print("E06: arquivo de 2024 salvo com o nome de 2025")

    # E07 (2026): sem erro injetado (o arquivo original já vem 100% vazio)
    shutil.copyfile(config.BASE_INMET / NOME_2026, config.ENTRADA_INMET / NOME_2026)
    print("E07: cópia sem alteração")


if __name__ == "__main__":
    main()
