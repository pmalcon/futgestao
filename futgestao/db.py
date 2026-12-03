"""Acesso ao banco: SQLite (padrão) ou PostgreSQL/Neon (quando DATABASE_URL está definida).

As duas conexões expõem a mesma interface mínima, então o app.py não depende do banco:
    con.execute(sql, params) -> resultado com fetchone()/fetchall()/rowcount
    con.begin() / con.commit() / con.rollback()
    con.for_update  -> "" (SQLite) ou " FOR UPDATE" (PostgreSQL)
Os SQLs são escritos com "?" como parâmetro; no PostgreSQL ele vira "%s" (sempre parametrizado).
"""
import datetime
import decimal
import os
import re
import sqlite3

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # driver só é necessário se DATABASE_URL for usada
    psycopg = None

BASE = os.path.dirname(os.path.abspath(__file__))
ERROS_INTEGRIDADE = (sqlite3.IntegrityError,) + ((psycopg.IntegrityError,) if psycopg else ())


def ler_sql(nome):
    with open(os.path.join(BASE, nome), encoding="utf-8") as f:
        return f.read()


def eh_postgres(destino):
    return isinstance(destino, str) and destino.startswith(("postgresql://", "postgres://"))


def _norm(v):
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    return v


class _Resultado:
    def __init__(self, cur):
        self._cur = cur

    @property
    def rowcount(self):
        return self._cur.rowcount

    def fetchone(self):
        r = self._cur.fetchone()
        return None if r is None else {k: _norm(v) for k, v in dict(r).items()}

    def fetchall(self):
        return [{k: _norm(v) for k, v in dict(r).items()} for r in self._cur.fetchall()]


class SqliteConexao:
    nome = "SQLite"
    for_update = ""

    def __init__(self, caminho):
        self.con = sqlite3.connect(caminho, isolation_level=None)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")

    def execute(self, sql, params=()):
        return _Resultado(self.con.execute(sql, params))

    def begin(self):
        self.con.execute("BEGIN IMMEDIATE")

    def commit(self):
        self.con.execute("COMMIT")

    def rollback(self):
        self.con.execute("ROLLBACK")

    def script(self, texto):
        self.con.executescript(texto)

    def close(self):
        self.con.close()


def _dividir(texto):
    """Separa um arquivo .sql em comandos (nossos arquivos não têm ';' dentro de textos)."""
    partes = re.split(r";\s*\n", texto)
    return [p.strip().rstrip(";") for p in partes
            if any(l.strip() and not l.strip().startswith("--") for l in p.splitlines())]


class PgConexao:
    nome = "PostgreSQL"
    for_update = " FOR UPDATE"

    def __init__(self, url):
        if psycopg is None:
            raise RuntimeError("DATABASE_URL definida, mas o driver não está instalado. "
                               "Rode: pip install -r requirements-postgres.txt")
        self.con = psycopg.connect(url, autocommit=True, row_factory=dict_row,
                                   prepare_threshold=None, connect_timeout=15)

    def execute(self, sql, params=()):
        cur = self.con.cursor()
        cur.execute(sql.replace("?", "%s"), params)
        return _Resultado(cur)

    def begin(self):
        self.con.execute("BEGIN")

    def commit(self):
        self.con.execute("COMMIT")

    def rollback(self):
        self.con.execute("ROLLBACK")

    def script(self, texto):
        for comando in _dividir(texto):
            self.con.execute(comando)

    def close(self):
        self.con.close()


def connect(destino):
    return PgConexao(destino) if eh_postgres(destino) else SqliteConexao(destino)


def _garantir_colunas_historicas(con, pg):
    """Garante preco_unitario e valor_total em pedidos e preenche registros antigos."""
    if pg:
        con.execute("ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS preco_unitario NUMERIC(8,2)")
        con.execute("ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS valor_total NUMERIC(10,2)")
    else:
        cols = {r["name"] for r in con.execute("PRAGMA table_info(pedidos)").fetchall()}
        if "preco_unitario" not in cols:
            con.execute("ALTER TABLE pedidos ADD COLUMN preco_unitario REAL")
        if "valor_total" not in cols:
            con.execute("ALTER TABLE pedidos ADD COLUMN valor_total REAL")

    con.execute("""
        UPDATE pedidos
        SET preco_unitario = COALESCE(
            preco_unitario,
            (SELECT pl.preco_mensal FROM planos pl WHERE pl.id = pedidos.plano_id)
        )
        WHERE preco_unitario IS NULL
    """)
    con.execute("""
        UPDATE pedidos
        SET valor_total = COALESCE(
            valor_total,
            ROUND(quantidade * preco_unitario, 2)
        )
        WHERE valor_total IS NULL
    """)


def init_db(destino, com_dados=True):
    """Cria o esquema (e os dados fictícios, se o banco estiver vazio)."""
    con = connect(destino)
    try:
        pg = isinstance(con, PgConexao)
        con.script(ler_sql("schema_pg.sql" if pg else "schema.sql"))
        _garantir_colunas_historicas(con, pg)
        con.script(ler_sql("indice.sql"))
        vazio = con.execute("SELECT COUNT(*) AS n FROM planos").fetchone()["n"] == 0
        if com_dados and vazio:
            if not pg:
                con.script(ler_sql("seed.sql"))
            else:
                con.begin()
                try:
                    con.script(ler_sql("seed.sql"))
                    for t in ("clientes", "planos", "pedidos", "pagamentos", "contatos"):
                        con.execute(f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
                                    f"(SELECT COALESCE(MAX(id), 1) FROM {t}))")
                    con.commit()
                except Exception:
                    con.rollback()
                    raise
    finally:
        con.close()
