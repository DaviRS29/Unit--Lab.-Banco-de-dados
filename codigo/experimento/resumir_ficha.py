"""QP1: resume a ficha de rastreamento (tempo sem x com registro).

Uso:  python -m experimento.resumir_ficha
Lê experimento/ficha_rastreamento.csv e grava resultados/rastreamento.csv com uma linha por sintoma.
Só usa as linhas que já têm "segundos" preenchido.
"""
from __future__ import annotations

import csv
import statistics
from datetime import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

FICHA = Path(__file__).resolve().parent / "ficha_rastreamento.csv"


def main() -> None:
    with open(FICHA, encoding="utf-8-sig") as f:
        texto = f.read()
    sep = ";" if texto.splitlines()[0].count(";") > texto.splitlines()[0].count(",") else ","  # Excel pt-BR salva com ;
    linhas = []
    for l in csv.DictReader(texto.splitlines(), delimiter=sep):
        seg = (l.get("segundos") or "").strip()
        if not seg and (l.get("inicio") or "").strip() and (l.get("fim") or "").strip():
            # calcula a partir de inicio/fim no formato HH:MM:SS
            h0, h1 = (datetime.strptime(l[k].strip(), "%H:%M:%S") for k in ("inicio", "fim"))
            seg = str(int((h1 - h0).total_seconds()) % 86400)
        if seg:
            l["segundos"] = seg.replace(",", ".")
            linhas.append(l)
    if not linhas:
        raise SystemExit("Nenhuma linha com inicio/fim (ou segundos) preenchidos na ficha.")

    por = {}
    for l in linhas:
        por.setdefault(l["sintoma"], {})[l["condicao"]] = l
    condicoes = sorted({l["condicao"] for l in linhas}, key=lambda c: {"sem": 0, "n1": 1, "com": 2}.get(c, 9))

    tabela = []
    for s in sorted(por):
        linha = {"sintoma": s}
        for c in condicoes:
            x = por[s].get(c)
            linha[f"seg_{c}"] = float(x["segundos"]) if x else None
            linha[f"acerto_{c}"] = (x.get("acertou_execucao", "") + "/" + x.get("acertou_causa", "")) if x else ""
        if linha.get("seg_sem") and linha.get("seg_com"):
            linha["reducao_pct"] = round(100 * (1 - linha["seg_com"] / linha["seg_sem"]), 1)
        tabela.append(linha)

    config.RESULTADOS.mkdir(exist_ok=True)
    campos = ["sintoma"] + [f"{p}_{c}" for c in condicoes for p in ("seg", "acerto")] + ["reducao_pct"]
    with open(config.RESULTADOS / "rastreamento.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        w.writerows(tabela)

    print(f"{'sintoma':8}" + "".join(f"{c:>10}" for c in condicoes) + "   redução")
    for t in tabela:
        print(f"{t['sintoma']:8}" + "".join(
            f"{t[f'seg_{c}']:>9.0f}s" if t.get(f"seg_{c}") is not None else f"{'-':>10}" for c in condicoes)
            + (f"   {t['reducao_pct']:+.0f}%" if "reducao_pct" in t else ""))
    print()
    for c in condicoes:
        v = [t[f"seg_{c}"] for t in tabela if t.get(f"seg_{c}") is not None]
        ac = sum(1 for l in linhas if l["condicao"] == c and l.get("acertou_execucao", "").lower() == "sim"
                 and l.get("acertou_causa", "").lower() == "sim")
        print(f"{c:4}: n={len(v)}  média {statistics.mean(v) / 60:5.1f} min  mediana {statistics.median(v) / 60:5.1f} min"
              f"  acertos completos {ac}/{len(v)}")
    print(f"\n-> {config.RESULTADOS / 'rastreamento.csv'}")


if __name__ == "__main__":
    main()
