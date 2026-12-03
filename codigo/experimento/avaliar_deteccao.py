"""QP3: quantos erros injetados os alertas detectaram sozinhos?

Uso (depois de rodar_experimento.py):  python -m experimento.avaliar_deteccao

Um erro conta como detectado quando a vw_alertas tem ao menos um alerta, na execução
certa, de uma das regras esperadas no gabarito. Os demais alertas são listados como
anomalias naturais (já existiam nos dados originais) ou não explicadas.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402


def main() -> None:
    with open(config.SEGREDO / "gabarito_erros.csv", encoding="utf-8") as f:
        gabarito = list(csv.DictReader(f))
    with psycopg.connect(config.PG_DSN) as conn, conn.cursor() as cur:
        cur.execute("SELECT rotulo, regra, severidade, detalhe FROM vw_alertas ORDER BY rotulo, regra")
        alertas = cur.fetchall()

    usados = set()
    linhas = []
    for g in gabarito:
        esperadas = set(g["alertas_esperados"].split(";"))
        achados = [a for a in alertas if a[0] == g["execucao"] and a[1] in esperadas]
        usados.update(achados)
        linhas.append({
            "id_erro": g["id_erro"], "execucao": g["execucao"], "tipo": g["tipo"], "categoria": g["categoria"],
            "detectado": "sim" if achados else "nao",
            "regras_disparadas": ";".join(sorted({a[1] for a in achados})),
            "regras_esperadas": g["alertas_esperados"],
        })

    config.RESULTADOS.mkdir(exist_ok=True)
    saida = config.RESULTADOS / "deteccao.csv"
    with open(saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)

    det = sum(l["detectado"] == "sim" for l in linhas)
    print(f"{'erro':>4}  {'exec':4}  {'tipo':24} {'detectado':9} regras")
    for l in linhas:
        print(f"{l['id_erro']:>4}  {l['execucao']:4}  {l['tipo']:24} {l['detectado']:9} {l['regras_disparadas']}")
    print(f"\nDetectados: {det} de {len(linhas)} ({100 * det / len(linhas):.0f}%)  ->  {saida}")

    outros = [a for a in alertas if a not in usados]
    print(f"\nOutros {len(outros)} alertas (anomalias naturais ou efeitos colaterais dos erros):")
    for a in outros:
        print(f"  {a[0]} {a[1]} [{a[2]}] {a[3][:110]}")


if __name__ == "__main__":
    main()
