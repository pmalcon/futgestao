"""FutGestão - backend Flask + SQLite.

Executar:  python app.py
"""
import hmac
import json
import os
import re
import time
from collections import defaultdict, deque

from flask import Flask, g, jsonify, request, send_from_directory

import db
from chatbot import responder

BASE = os.path.dirname(os.path.abspath(__file__))
FORMACAO_RE = re.compile(r"^[1-5](-[1-5]){1,3}$")
DATA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
CATEGORIAS = ("Sub-7", "Sub-9", "Sub-11", "Sub-13", "Sub-15", "Geral")
STATUS = ("pendente", "pago", "cancelado")
# transições permitidas de status (cancelado é final, para manter as vagas consistentes)
TRANSICOES = {"pendente": {"pago", "cancelado"}, "pago": {"cancelado"}, "cancelado": set()}

SQL_PEDIDOS = """
SELECT p.id, c.nome AS responsavel, c.email, c.telefone, p.nome_atleta, pl.nome AS plano,
       p.quantidade,
       COALESCE(p.valor_total, ROUND(p.quantidade * COALESCE(p.preco_unitario, pl.preco_mensal), 2)) AS total,
       p.status, p.data
FROM pedidos p
JOIN clientes c ON c.id  = p.cliente_id
JOIN planos  pl ON pl.id = p.plano_id
{where}
ORDER BY p.data DESC
"""

SQL_RESUMO = """
SELECT pl.nome AS plano, COUNT(p.id) AS pedidos_pagos,
       ROUND(COALESCE(SUM(
           COALESCE(p.valor_total, ROUND(p.quantidade * COALESCE(p.preco_unitario, pl.preco_mensal), 2))
       ), 0), 2) AS receita
FROM planos pl
LEFT JOIN pedidos p ON p.plano_id = pl.id AND p.status = 'pago'
GROUP BY pl.id, pl.nome
ORDER BY receita DESC
"""


def carregar_env(caminho=os.path.join(BASE, ".env")):
    """Leitor mínimo de .env (não sobrescreve variáveis já definidas)."""
    if not os.path.exists(caminho):
        return
    with open(caminho, encoding="utf-8-sig") as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            k, v = linha.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def limpar(valor, multilinha=False):
    if not isinstance(valor, str):
        return None
    if multilinha:
        return valor.strip()
    return " ".join(valor.split())


def campo_texto(dados, nome, minimo, maximo, erros, multilinha=False):
    v = limpar(dados.get(nome), multilinha)
    if v is None or not (minimo <= len(v) <= maximo):
        erros[nome] = f"Informe de {minimo} a {maximo} caracteres."
        return None
    return v


def campo_email(dados, erros):
    v = limpar(dados.get("email"))
    if v is None or len(v) > 120 or not EMAIL_RE.match(v):
        erros["email"] = "Informe um e-mail válido."
        return None
    return v.lower()


def campo_telefone(dados, erros):
    v = limpar(dados.get("telefone"))
    digitos = re.sub(r"\D", "", v) if v else ""
    if len(digitos) not in (10, 11):
        erros["telefone"] = "Informe DDD + número (10 ou 11 dígitos)."
        return None
    return digitos


def campo_inteiro(dados, nome, minimo, maximo, erros):
    v = dados.get(nome)
    if isinstance(v, bool) or not isinstance(v, (int, str)):
        erros[nome] = "Número inválido."
        return None
    try:
        n = int(v)
    except ValueError:
        erros[nome] = "Número inválido."
        return None
    if not (minimo <= n <= maximo):
        erros[nome] = f"Use um valor entre {minimo} e {maximo}."
        return None
    return n


def campo_preco(dados, erros):
    v = dados.get("preco_mensal")
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        erros["preco_mensal"] = "Preço inválido."
        return None
    try:
        n = round(float(str(v).replace(",", ".")), 2)
    except ValueError:
        erros["preco_mensal"] = "Preço inválido."
        return None
    if not (0 < n <= 5000):
        erros["preco_mensal"] = "Use um valor entre 0,01 e 5000."
        return None
    return n


def create_app(database=None):
    carregar_env()
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    # database=... (testes) força SQLite; senão usa DATABASE_URL (PostgreSQL/Neon) ou o arquivo SQLite.
    destino = database or os.environ.get("DATABASE_URL", "").strip() or os.environ.get("DATABASE_PATH", "futgestao.db")
    if not db.eh_postgres(destino) and not os.path.isabs(destino):  # relativo à pasta do projeto
        destino = os.path.join(BASE, destino)
    app.config["DATABASE"] = destino
    app.config["MAX_CONTENT_LENGTH"] = 32 * 1024
    tipo = "PostgreSQL" if db.eh_postgres(destino) else "SQLite"
    try:
        db.init_db(destino)
    except Exception as e:  # a mensagem do driver não inclui a senha
        raise RuntimeError(f"Não foi possível preparar o banco {tipo}: {type(e).__name__}: {e}") from e
    print(f"[FutGestão] Banco de dados: {tipo}")

    # ---------- infraestrutura ----------
    def conexao():
        if "db" not in g:
            g.db = db.connect(app.config["DATABASE"])
        return g.db

    @app.teardown_appcontext
    def fechar(_exc):
        con = g.pop("db", None)
        if con is not None:
            con.close()

    def erro(codigo, msg, **extra):
        return jsonify({"erro": msg, **extra}), codigo

    def corpo_json():
        dados = request.get_json(silent=True)
        return dados if isinstance(dados, dict) else None

    def admin(fn):
        from functools import wraps

        @wraps(fn)
        def wrapper(*a, **kw):
            esperado = os.environ.get("ADMIN_TOKEN", "")
            if not esperado:
                return erro(503, "ADMIN_TOKEN não configurado no .env.")
            enviado = request.headers.get("X-Admin-Token", "")
            if not hmac.compare_digest(enviado.encode(), esperado.encode()):
                return erro(401, "Token de administrador inválido.")
            return fn(*a, **kw)

        return wrapper

    @app.after_request
    def cabecalhos(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        return resp

    @app.errorhandler(404)
    def nao_encontrado(_e):
        if request.path.startswith("/api/"):
            return erro(404, "Rota não encontrada.")
        return "Página não encontrada.", 404

    @app.errorhandler(413)
    def grande(_e):
        return erro(413, "Requisição grande demais.")

    # ---------- páginas ----------
    @app.get("/")
    def home():
        return send_from_directory(os.path.join(BASE, "templates"), "index.html")

    @app.get("/admin")
    def pagina_admin():
        return send_from_directory(os.path.join(BASE, "templates"), "admin.html")

    # ---------- planos (produtos) ----------
    @app.get("/api/planos")
    def listar_planos():
        linhas = conexao().execute(
            "SELECT id, nome, descricao, categoria, preco_mensal, vagas FROM planos "
            "WHERE disponivel = 1 ORDER BY preco_mensal"
        ).fetchall()
        return jsonify([dict(r) for r in linhas])

    @app.get("/api/admin/planos")
    @admin
    def listar_planos_admin():
        linhas = conexao().execute("SELECT * FROM planos ORDER BY id").fetchall()
        return jsonify([dict(r) for r in linhas])

    @app.post("/api/planos")
    @admin
    def criar_plano():
        d = corpo_json()
        if d is None:
            return erro(400, "JSON inválido.")
        erros = {}
        nome = campo_texto(d, "nome", 3, 60, erros)
        desc = campo_texto(d, "descricao", 10, 300, erros)
        preco = campo_preco(d, erros)
        vagas = campo_inteiro(d, "vagas", 0, 500, erros)
        cat = limpar(d.get("categoria"))
        if cat not in CATEGORIAS:
            erros["categoria"] = "Categoria inválida."
        if erros:
            return erro(400, "Dados inválidos.", erros=erros)
        try:
            cur = conexao().execute(
                "INSERT INTO planos (nome, descricao, categoria, preco_mensal, vagas) VALUES (?,?,?,?,?) RETURNING id",
                (nome, desc, cat, preco, vagas),
            )
        except db.ERROS_INTEGRIDADE:
            return erro(409, "Já existe um plano com esse nome.", erros={"nome": "Nome já usado."})
        return jsonify({"id": cur.fetchone()["id"]}), 201

    @app.put("/api/planos/<int:pid>")
    @admin
    def atualizar_plano(pid):
        d = corpo_json()
        if d is None:
            return erro(400, "JSON inválido.")
        erros = {}
        preco = campo_preco(d, erros)
        vagas = campo_inteiro(d, "vagas", 0, 500, erros)
        disp = campo_inteiro(d, "disponivel", 0, 1, erros)
        if erros:
            return erro(400, "Dados inválidos.", erros=erros)
        cur = conexao().execute(
            "UPDATE planos SET preco_mensal = ?, vagas = ?, disponivel = ? WHERE id = ?",
            (preco, vagas, disp, pid),
        )
        if cur.rowcount == 0:
            return erro(404, "Plano não encontrado.")
        return jsonify({"ok": True})

    @app.delete("/api/planos/<int:pid>")
    @admin
    def excluir_plano(pid):
        con = conexao()
        if con.execute("SELECT 1 FROM pedidos WHERE plano_id = ? LIMIT 1", (pid,)).fetchone():
            return erro(409, "Plano com pedidos não pode ser excluído. Marque como indisponível.")
        cur = con.execute("DELETE FROM planos WHERE id = ?", (pid,))
        if cur.rowcount == 0:
            return erro(404, "Plano não encontrado.")
        return jsonify({"ok": True})

    # ---------- pedidos (matrículas) ----------
    @app.post("/api/pedidos")
    def criar_pedido():
        d = corpo_json()
        if d is None:
            return erro(400, "JSON inválido.")
        erros = {}
        nome = campo_texto(d, "nome", 3, 80, erros)
        email = campo_email(d, erros)
        telefone = campo_telefone(d, erros)
        atleta = campo_texto(d, "nome_atleta", 3, 80, erros)
        plano_id = campo_inteiro(d, "plano_id", 1, 10**9, erros)
        qtd = campo_inteiro(d, "quantidade", 1, 12, erros)
        if erros:
            return erro(400, "Dados inválidos.", erros=erros)

        con = conexao()
        con.begin()
        try:
            plano = con.execute(
                "SELECT id, nome, preco_mensal, vagas, disponivel FROM planos WHERE id = ?" + con.for_update, (plano_id,)
            ).fetchone()
            if plano is None or not plano["disponivel"]:
                con.rollback()
                return erro(404, "Plano indisponível.", erros={"plano_id": "Plano indisponível."})
            if plano["vagas"] < 1:
                con.rollback()
                return erro(409, "Não há mais vagas neste plano.", erros={"plano_id": "Sem vagas."})
            cli = con.execute("SELECT id FROM clientes WHERE email = ?", (email,)).fetchone()
            if cli is None:
                cid = con.execute(
                    "INSERT INTO clientes (nome, email, telefone) VALUES (?,?,?) RETURNING id", (nome, email, telefone)
                ).fetchone()["id"]
            else:
                cid = cli["id"]
                con.execute("UPDATE clientes SET nome = ?, telefone = ? WHERE id = ?", (nome, telefone, cid))
            preco_unit = round(float(plano["preco_mensal"]), 2)
            total = round(preco_unit * qtd, 2)
            pid = con.execute(
                "INSERT INTO pedidos (cliente_id, plano_id, nome_atleta, quantidade, preco_unitario, valor_total) "
                "VALUES (?,?,?,?,?,?) RETURNING id",
                (cid, plano_id, atleta, qtd, preco_unit, total),
            ).fetchone()["id"]
            con.execute(
                "INSERT INTO pagamentos (pedido_id, valor, metodo, status) VALUES (?,?,?,?)",
                (pid, total, "pix", "pendente"),
            )
            con.execute("UPDATE planos SET vagas = vagas - 1 WHERE id = ?", (plano_id,))
            con.commit()
        except Exception:
            con.rollback()
            raise
        return jsonify({"id": pid, "plano": plano["nome"], "total": total, "status": "pendente"}), 201

    @app.get("/api/pedidos")
    @admin
    def listar_pedidos():
        filtros, params = [], []
        status = request.args.get("status")
        if status:
            if status not in STATUS:
                return erro(400, "Status inválido.")
            filtros.append("p.status = ?")
            params.append(status)
        plano = request.args.get("plano_id")
        if plano:
            if not plano.isdigit():
                return erro(400, "plano_id inválido.")
            filtros.append("p.plano_id = ?")
            params.append(int(plano))
        where = ("WHERE " + " AND ".join(filtros)) if filtros else ""
        linhas = conexao().execute(SQL_PEDIDOS.format(where=where), params).fetchall()
        return jsonify([dict(r) for r in linhas])

    @app.patch("/api/pedidos/<int:pid>")
    @admin
    def atualizar_pedido(pid):
        d = corpo_json()
        novo = d.get("status") if d else None
        if novo not in STATUS:
            return erro(400, "Status inválido.")
        con = conexao()
        con.begin()
        try:
            ped = con.execute("SELECT status, plano_id FROM pedidos WHERE id = ?" + con.for_update, (pid,)).fetchone()
            if ped is None:
                con.rollback()
                return erro(404, "Pedido não encontrado.")
            if novo not in TRANSICOES[ped["status"]]:
                con.rollback()
                return erro(409, f"Não é possível mudar de '{ped['status']}' para '{novo}'.")
            con.execute("UPDATE pedidos SET status = ? WHERE id = ?", (novo, pid))
            if novo == "pago":
                con.execute(
                    "UPDATE pagamentos SET status = 'confirmado' WHERE pedido_id = ? AND status = 'pendente'",
                    (pid,),
                )
            elif novo == "cancelado":  # devolve a vaga e estorna pagamento pendente
                con.execute("UPDATE planos SET vagas = vagas + 1 WHERE id = ?", (ped["plano_id"],))
                con.execute(
                    "UPDATE pagamentos SET status = 'estornado' WHERE pedido_id = ? AND status <> 'confirmado'",
                    (pid,),
                )
            con.commit()
        except Exception:
            con.rollback()
            raise
        return jsonify({"ok": True})

    @app.delete("/api/pedidos/<int:pid>")
    @admin
    def excluir_pedido(pid):
        con = conexao()
        ped = con.execute("SELECT status FROM pedidos WHERE id = ?", (pid,)).fetchone()
        if ped is None:
            return erro(404, "Pedido não encontrado.")
        if ped["status"] != "cancelado":
            return erro(409, "Só é possível excluir pedidos cancelados.")
        con.execute("DELETE FROM pedidos WHERE id = ?", (pid,))
        return jsonify({"ok": True})

    # ---------- contatos ----------
    @app.post("/api/contatos")
    def criar_contato():
        d = corpo_json()
        if d is None:
            return erro(400, "JSON inválido.")
        erros = {}
        nome = campo_texto(d, "nome", 3, 80, erros)
        email = campo_email(d, erros)
        msg = campo_texto(d, "mensagem", 5, 1000, erros, multilinha=True)
        if erros:
            return erro(400, "Dados inválidos.", erros=erros)
        cur = conexao().execute(
            "INSERT INTO contatos (nome, email, mensagem) VALUES (?,?,?) RETURNING id", (nome, email, msg)
        )
        return jsonify({"id": cur.fetchone()["id"]}), 201

    @app.get("/api/contatos")
    @admin
    def listar_contatos():
        linhas = conexao().execute("SELECT * FROM contatos ORDER BY criado_em DESC, id DESC").fetchall()
        return jsonify([dict(r) for r in linhas])

    @app.delete("/api/contatos/<int:cid>")
    @admin
    def excluir_contato(cid):
        cur = conexao().execute("DELETE FROM contatos WHERE id = ?", (cid,))
        if cur.rowcount == 0:
            return erro(404, "Contato não encontrado.")
        return jsonify({"ok": True})

    # ---------- resumo (agregação) ----------
    @app.get("/api/resumo")
    @admin
    def resumo():
        con = conexao()
        por_plano = [dict(r) for r in con.execute(SQL_RESUMO).fetchall()]
        tot = con.execute(
            "SELECT COUNT(*) AS pedidos, "
            "COUNT(*) FILTER (WHERE status = 'pendente') AS pendentes, "
            "COUNT(*) FILTER (WHERE status = 'pago') AS pagos "
            "FROM pedidos"
        ).fetchone()
        return jsonify({
            "por_plano": por_plano,
            "pedidos": tot["pedidos"], "pendentes": tot["pendentes"], "pagos": tot["pagos"],
            "receita": round(sum(r["receita"] for r in por_plano), 2),
            "clientes": con.execute("SELECT COUNT(*) AS n FROM clientes").fetchone()["n"],
            "contatos": con.execute("SELECT COUNT(*) AS n FROM contatos").fetchone()["n"],
        })

    # ---------- formação do time (escalação) ----------
    def atletas_do_plano(con, plano_id):
        return [dict(r) for r in con.execute(
            "SELECT id, nome_atleta AS nome, status FROM pedidos "
            "WHERE plano_id = ? AND status <> 'cancelado' ORDER BY nome_atleta", (plano_id,)).fetchall()]

    @app.get("/api/escalacao/<int:plano_id>")
    @admin
    def ver_escalacao(plano_id):
        con = conexao()
        atletas = atletas_do_plano(con, plano_id)
        linha = con.execute("SELECT formacao, titulares FROM escalacoes WHERE plano_id = ?", (plano_id,)).fetchone()
        ids = {a["id"] for a in atletas}
        formacao, tit = "4-3-3", {}
        if linha:
            formacao = linha["formacao"]
            tit = {k: v for k, v in json.loads(linha["titulares"]).items() if v in ids}
        return jsonify({"formacao": formacao, "titulares": tit, "atletas": atletas})

    @app.put("/api/escalacao/<int:plano_id>")
    @admin
    def salvar_escalacao(plano_id):
        d = corpo_json() or {}
        formacao, tit = d.get("formacao"), d.get("titulares")
        if not isinstance(formacao, str) or not FORMACAO_RE.match(formacao) \
                or sum(map(int, formacao.split("-"))) != 10:
            return erro(400, "Formação inválida.")
        if not isinstance(tit, dict):
            return erro(400, "Titulares inválidos.")
        con = conexao()
        validos = {a["id"] for a in atletas_do_plano(con, plano_id)}
        usados = list(tit.values())
        if (len(usados) != len(set(usados)) or len(tit) > 11
                or any(not (k.isdigit() and int(k) <= 10) for k in tit)
                or any(isinstance(v, bool) or v not in validos for v in usados)):
            return erro(400, "Escalação inválida: atleta repetido ou fora da turma.")
        con.execute(
            "INSERT INTO escalacoes (plano_id, formacao, titulares) VALUES (?,?,?) "
            "ON CONFLICT (plano_id) DO UPDATE SET formacao = excluded.formacao, "
            "titulares = excluded.titulares", (plano_id, formacao, json.dumps(tit)))
        return jsonify({"ok": True})

    # ---------- chamada (presença) ----------
    @app.get("/api/presencas")
    @admin
    def ver_presencas():
        data = request.args.get("data", "")
        if not DATA_RE.match(data):
            return erro(400, "Data inválida (AAAA-MM-DD).")
        linhas = conexao().execute("SELECT pedido_id, presente FROM presencas WHERE data = ?", (data,)).fetchall()
        return jsonify({str(r["pedido_id"]): bool(r["presente"]) for r in linhas})

    @app.put("/api/presencas")
    @admin
    def salvar_presencas():
        d = corpo_json() or {}
        data, marcas = d.get("data", ""), d.get("marcas")
        if not isinstance(data, str) or not DATA_RE.match(data) or not isinstance(marcas, dict):
            return erro(400, "Dados inválidos.")
        con = conexao()
        con.begin()
        try:
            for pid, pres in marcas.items():
                if not pid.isdigit() or not isinstance(pres, bool):
                    raise ValueError("marca inválida")
                if con.execute("SELECT 1 AS x FROM pedidos WHERE id = ?", (int(pid),)).fetchone() is None:
                    continue
                con.execute(
                    "INSERT INTO presencas (pedido_id, data, presente) VALUES (?,?,?) "
                    "ON CONFLICT (pedido_id, data) DO UPDATE SET presente = excluded.presente",
                    (int(pid), data, int(pres)))
            con.commit()
        except ValueError:
            con.rollback()
            return erro(400, "Marcas inválidas.")
        except Exception:
            con.rollback()
            raise
        return jsonify({"ok": True})

    # ---------- chatbot ----------
    acessos = defaultdict(deque)

    @app.post("/api/chat")
    def chat():
        agora = time.time()
        fila = acessos[request.remote_addr]
        while fila and agora - fila[0] > 60:
            fila.popleft()
        if len(fila) >= 20:
            return erro(429, "Muitas mensagens. Aguarde um instante.")
        fila.append(agora)

        d = corpo_json()
        if d is None:
            return erro(400, "JSON inválido.")
        msg = limpar(d.get("mensagem"))
        if not msg or len(msg) > 500:
            return erro(400, "Envie uma mensagem de até 500 caracteres.")
        hist = []
        bruto = d.get("historico")
        if isinstance(bruto, list):
            for h in bruto[-6:]:
                if isinstance(h, dict) and h.get("papel") in ("user", "bot") and isinstance(h.get("texto"), str):
                    hist.append({"papel": h["papel"], "texto": h["texto"][:500]})
        planos = [dict(r) for r in conexao().execute(
            "SELECT nome, descricao, categoria, preco_mensal, vagas FROM planos WHERE disponivel = 1 ORDER BY preco_mensal"
        ).fetchall()]
        texto, origem = responder(msg, hist, planos)
        return jsonify({"resposta": texto, "origem": origem})

    return app


if __name__ == "__main__":
    carregar_env()
    aplicacao = create_app()
    print("Banco: " + ("PostgreSQL (DATABASE_URL)" if db.eh_postgres(aplicacao.config["DATABASE"]) else "SQLite (" + aplicacao.config["DATABASE"] + ")"))
    aplicacao.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
