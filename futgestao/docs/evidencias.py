"""Gera evidências reais para o relatório: resultado das consultas SQL e exemplos da API.

Executar:  python docs/evidencias.py     (grava docs/evidencias_consultas.txt)
Usa um banco temporário; não altera o futgestao.db.
"""
import json
import os
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ["ADMIN_TOKEN"] = "token-demo"
os.environ["GEMINI_API_KEY"] = ""
import db  # noqa: E402
from app import create_app  # noqa: E402

saida = []


def p(txt=""):
    saida.append(txt)


def tabela(linhas):
    if not linhas:
        return "(sem linhas)"
    cols = list(linhas[0].keys())
    larg = [max(len(str(c)), *(len(str(l[c])) for l in linhas)) for c in cols]
    fmt = " | ".join(f"{{:<{w}}}" for w in larg)
    out = [fmt.format(*cols), "-+-".join("-" * w for w in larg)]
    out += [fmt.format(*(str(l[c]) for c in cols)) for l in linhas]
    return "\n".join(out)


with tempfile.TemporaryDirectory() as tmp:
    caminho = os.path.join(tmp, "demo.db")
    app = create_app(caminho)
    con = db.connect(caminho)
    consultas = db.ler_sql("consultas.sql").split(";")
    p("=== CONSULTA 1 (JOIN) ===")
    p(consultas[0].strip() + ";\n")
    p(tabela([dict(r) for r in con.execute(consultas[0])]))
    p("\n=== CONSULTA 2 (agregação) ===")
    p(consultas[1].strip() + ";\n")
    p(tabela([dict(r) for r in con.execute(consultas[1])]))
    p("\n=== Contagem de linhas por tabela ===")
    p(tabela([{"tabela": t, "linhas": con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]}
              for t in ("clientes", "planos", "pedidos", "contatos")]))
    p("\n=== Integridade: FK impede pedido para cliente inexistente ===")
    try:
        con.execute("INSERT INTO pedidos (cliente_id, plano_id, nome_atleta, quantidade) VALUES (999, 1, 'Teste', 1)")
        p("ERRO: inserção deveria ter falhado")
    except Exception as e:
        p(f"Rejeitado pelo banco: {type(e).__name__}: {e}")
    con.close()

    c = app.test_client()
    H = {"X-Admin-Token": "token-demo"}

    def chamada(titulo, resp, corpo=None):
        p(f"\n=== {titulo} ===")
        if corpo is not None:
            p("Entrada: " + json.dumps(corpo, ensure_ascii=False))
        p(f"Saída ({resp.status_code}): " + json.dumps(resp.get_json(), ensure_ascii=False)[:600])

    ped = {"nome": "Maria Souza", "email": "maria@example.com", "telefone": "(86) 98888-7777",
           "nome_atleta": "João Souza", "plano_id": 2, "quantidade": 2}
    resp = c.post("/api/pedidos", json=ped)
    novo_id = resp.get_json()["id"]
    chamada("POST /api/pedidos (cadastro)", resp, ped)
    ruim = {**ped, "email": "invalido", "quantidade": 99}
    chamada("POST /api/pedidos (validação, 400)", c.post("/api/pedidos", json=ruim), ruim)
    chamada("GET /api/pedidos?status=pendente (consulta com JOIN, admin)", c.get("/api/pedidos?status=pendente", headers=H))
    chamada(f"PATCH /api/pedidos/{novo_id} (atualização)", c.patch(f"/api/pedidos/{novo_id}", json={"status": "cancelado"}, headers=H), {"status": "cancelado"})
    chamada(f"DELETE /api/pedidos/{novo_id} (exclusão controlada)", c.delete(f"/api/pedidos/{novo_id}", headers=H))
    pendente = c.get("/api/pedidos?status=pendente", headers=H).get_json()[0]["id"]
    chamada(f"DELETE /api/pedidos/{pendente} (bloqueado: não está cancelado, 409)", c.delete(f"/api/pedidos/{pendente}", headers=H))
    chamada("GET /api/pedidos sem token (401)", c.get("/api/pedidos"))
    chamada("GET /api/resumo (agregação)", c.get("/api/resumo", headers=H))
    msg = {"mensagem": "Quanto custa o plano Sub-11?", "historico": []}
    chamada("POST /api/chat (IA; sem chave = modo offline)", c.post("/api/chat", json=msg), msg)

texto = "\n".join(saida) + "\n"
print(texto)
with open(os.path.join(RAIZ, "docs", "evidencias_consultas.txt"), "w", encoding="utf-8") as f:
    f.write(texto)
