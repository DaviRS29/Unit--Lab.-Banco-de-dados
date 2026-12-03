"""Recria o banco e roda as 10 execuções do plano (config/execucoes.json).

Exemplos:
  python rodar_experimento.py                 # experimento: arquivos com erros + API real com falhas
  python rodar_experimento.py --offline       # idem, sem internet (cópia local da série Selic)
  python rodar_experimento.py --originais --sem-falhas   # linha de base: só as anomalias naturais
  python rodar_experimento.py --sem-registro  # carga sem metadados (para medir custo)
"""
from __future__ import annotations

import argparse
import json
import time

import psycopg

import config
from etl import bcb, inmet
from etl.registro import Registro

SQLS = ["00_reset.sql", "01_controle.sql", "02_destino.sql", "03_relatorios.sql",
        "04_alertas.sql", "05_niveis.sql"]


def recriar_banco(conn) -> None:
    # as respostas brutas pertencem às execuções antigas, que serão apagadas
    if config.BRUTO.exists():
        for p in config.BRUTO.glob("bcb_exec*.json"):
            p.unlink()
    with conn.cursor() as cur:
        for nome in SQLS:
            cur.execute((config.SQL / nome).read_text(encoding="utf-8"))
        for f in json.loads((config.CONFIG / "fontes.json").read_text(encoding="utf-8")):
            cur.execute(
                """INSERT INTO etl_fonte (codigo, descricao, tipo_extracao, url, granularidade, parametros)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (f["codigo"], f["descricao"], f["tipo_extracao"], f["url"], f["granularidade"],
                 json.dumps(f["parametros"], ensure_ascii=False)))
    conn.commit()


def executar(conn, *, registro: bool = True, offline: bool = False, falhas: bool = True,
             originais: bool = False, silencioso: bool = False) -> list[dict]:
    # Linha de base: arquivos originais e o plano sem os erros de configuração
    arq_plano = config.SEGREDO / "execucoes_corretas.json" if originais else config.CONFIG / "execucoes.json"
    plano = json.loads(arq_plano.read_text(encoding="utf-8"))
    regras = {}
    if falhas:
        from experimento.falhas_api import SessaoComFalhas
        regras = json.loads((config.SEGREDO / "falhas_api.json").read_text(encoding="utf-8"))
    pasta = config.BASE_INMET if originais else config.ENTRADA_INMET
    if not originais and not pasta.exists():
        raise SystemExit("Pasta dados/entrada não existe. Rode antes: python -m experimento.segredo.injetar_erros")

    resultados = []
    for e in plano:
        reg = Registro(conn, ativo=registro)
        t0 = time.perf_counter()
        if e["fonte"] == inmet.FONTE:
            r = inmet.carregar(conn, reg, pasta / e["arquivo"], e["rotulo"])
        else:
            sessao = bcb.SessaoOffline() if offline else bcb.SessaoOnline()
            if e["rotulo"] in regras:
                sessao = SessaoComFalhas(sessao, regras[e["rotulo"]])
            r = bcb.carregar(conn, reg, sessao, e["rotulo"], e["dataInicial"], e["dataFinal"])
        r.update(rotulo=e["rotulo"], ms=round((time.perf_counter() - t0) * 1000, 1))
        resultados.append(r)
        if not silencioso:
            print(f"{e['rotulo']}  {r['status']:6}  {r['linhas_gravadas']:6} linhas  {r['ms']:8.1f} ms"
                  + (f"  {r['erro']}" if r.get("erro") else ""))
    return resultados


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="usa a cópia local da série Selic em vez da API")
    ap.add_argument("--sem-registro", action="store_true", help="carrega sem gravar metadados")
    ap.add_argument("--sem-falhas", action="store_true", help="não injeta as falhas de API")
    ap.add_argument("--originais", action="store_true",
                    help="linha de base: CSV originais (pasta base) e plano sem erros de configuração")
    a = ap.parse_args()

    with psycopg.connect(config.PG_DSN) as conn:
        recriar_banco(conn)
        executar(conn, registro=not a.sem_registro, offline=a.offline,
                 falhas=not a.sem_falhas, originais=a.originais)
        if not a.sem_registro:
            with conn.cursor() as cur:
                cur.execute("SELECT rotulo, regra, severidade, detalhe FROM vw_alertas ORDER BY rotulo, regra")
                linhas = cur.fetchall()
            print(f"\n{len(linhas)} alertas gerados (veja SELECT * FROM vw_alertas)")


if __name__ == "__main__":
    main()
