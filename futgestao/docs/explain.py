"""Gera o EXPLAIN QUERY PLAN da consulta do painel ANTES e DEPOIS do índice adicional.

Executar:  python docs/explain.py
Saída também gravada em docs/evidencias_explain.txt (use nos prints do relatório).
"""
import os
import sqlite3
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import db  # noqa: E402

CONSULTA = """
SELECT p.id, c.nome, pl.nome, p.status, p.data
FROM pedidos p
JOIN clientes c ON c.id = p.cliente_id
JOIN planos pl ON pl.id = p.plano_id
WHERE p.status = 'pendente'
ORDER BY p.data DESC
"""


def plano(con):
    return [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + CONSULTA)]


def main():
    con = sqlite3.connect(":memory:")
    con.executescript(db.ler_sql("schema.sql"))
    con.executescript(db.ler_sql("seed.sql"))
    saida = ["Consulta analisada:", CONSULTA.strip(), "", "== ANTES do índice idx_pedidos_status_data =="]
    saida += plano(con)
    con.executescript(db.ler_sql("indice.sql"))
    saida += ["", "== DEPOIS do índice idx_pedidos_status_data =="] + plano(con)
    texto = "\n".join(saida)
    print(texto)
    with open(os.path.join(RAIZ, "docs", "evidencias_explain.txt"), "w", encoding="utf-8") as f:
        f.write(texto + "\n")


if __name__ == "__main__":
    main()
