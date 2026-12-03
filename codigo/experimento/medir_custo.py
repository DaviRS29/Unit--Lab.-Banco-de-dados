"""QP4: quanto custa o registro de metadados?

Uso:  python -m experimento.medir_custo --repeticoes 5

Roda as 10 execuções várias vezes com e sem registro, sempre no modo offline (a variação
da rede esconderia o custo do registro), alternando a ordem dos modos a cada repetição.
Grava resultados/custo_tempo.csv, resultados/custo_espaco.csv e imprime o resumo.
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from rodar_experimento import executar, recriar_banco  # noqa: E402

CONTROLE = ["etl_fonte", "etl_execucao", "etl_rejeicao", "etl_qualidade_coluna"]
DESTINO = ["inmet_horario", "bcb_selic"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeticoes", type=int, default=5)
    a = ap.parse_args()

    tempos = []
    with psycopg.connect(config.PG_DSN) as conn:
        for rep in range(1, a.repeticoes + 1):
            ordem = [True, False] if rep % 2 else [False, True]
            for com in ordem:
                recriar_banco(conn)
                for r in executar(conn, registro=com, offline=True, silencioso=True):
                    tempos.append({"repeticao": rep, "registro": "com" if com else "sem",
                                   "execucao": r["rotulo"], "ms": r["ms"]})
            print(f"repetição {rep} concluída")

        # espaço: última carga com registro
        recriar_banco(conn)
        executar(conn, registro=True, offline=True, silencioso=True)
        conn.commit()
        conn.autocommit = True   # VACUUM não roda dentro de transação
        with conn.cursor() as cur:
            cur.execute("VACUUM ANALYZE")
            espaco = []
            for t in CONTROLE + DESTINO:
                cur.execute("SELECT pg_total_relation_size(%s), (SELECT COUNT(*) FROM " + t + ")", (t,))
                b, n = cur.fetchone()
                espaco.append({"tabela": t, "grupo": "controle" if t in CONTROLE else "destino",
                               "linhas": n, "bytes": b})
            # a coluna id_execucao no destino também é custo do registro
            cur.execute("""SELECT SUM(pg_column_size(id_execucao)) FROM inmet_horario""")
            b_inmet = cur.fetchone()[0] or 0
            cur.execute("""SELECT SUM(pg_column_size(id_execucao)) FROM bcb_selic""")
            b_bcb = cur.fetchone()[0] or 0
    brutos = sum(p.stat().st_size for p in config.BRUTO.glob("*.json")) if config.BRUTO.exists() else 0

    config.RESULTADOS.mkdir(exist_ok=True)
    with open(config.RESULTADOS / "custo_tempo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(tempos[0]))
        w.writeheader()
        w.writerows(tempos)
    with open(config.RESULTADOS / "custo_espaco.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(espaco[0]))
        w.writeheader()
        w.writerows(espaco)

    # --- resumo
    def total(modo):
        por_rep = {}
        for t in tempos:
            if t["registro"] == modo:
                por_rep[t["repeticao"]] = por_rep.get(t["repeticao"], 0) + t["ms"]
        return list(por_rep.values())
    com, sem = total("com"), total("sem")
    print(f"\nTempo total das 10 execuções ({a.repeticoes} repetições)")
    print(f"  com registro: média {statistics.mean(com):8.1f} ms  mediana {statistics.median(com):8.1f} ms")
    print(f"  sem registro: média {statistics.mean(sem):8.1f} ms  mediana {statistics.median(sem):8.1f} ms")
    print(f"  acréscimo   : {100 * (statistics.median(com) / statistics.median(sem) - 1):+.1f}% (pela mediana)")
    ctrl = sum(e["bytes"] for e in espaco if e["grupo"] == "controle")
    dest = sum(e["bytes"] for e in espaco if e["grupo"] == "destino")
    print("\nEspaço")
    print(f"  tabelas de controle : {ctrl / 1024:8.1f} KiB")
    print(f"  tabelas de destino  : {dest / 1024:8.1f} KiB  (id_execucao ocupa {(b_inmet + b_bcb) / 1024:.1f} KiB)")
    print(f"  respostas brutas API: {brutos / 1024:8.1f} KiB")
    print(f"  controle / destino  : {100 * ctrl / dest:.1f}%")


if __name__ == "__main__":
    main()
