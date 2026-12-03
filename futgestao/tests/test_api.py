"""Testes da API. Executar:  python -m unittest discover -s tests -v"""
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402

H = {"X-Admin-Token": "token-de-teste"}
PEDIDO = {
    "nome": "Maria Teste",
    "email": "maria@example.com",
    "telefone": "(86) 99999-0000",
    "nome_atleta": "Joãozinho Teste",
    "plano_id": 2,
    "quantidade": 2,
}


class ApiTest(unittest.TestCase):
    def setUp(self):
        self._old_admin = os.environ.get("ADMIN_TOKEN")
        self._old_gemini = os.environ.get("GEMINI_API_KEY")
        os.environ["ADMIN_TOKEN"] = "token-de-teste"
        os.environ["GEMINI_API_KEY"] = ""
        self.addCleanup(self._restaurar_env)

        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "t.db")
        self.app = create_app(self.db_path)
        self.c = self.app.test_client()

    def _restaurar_env(self):
        if self._old_admin is None:
            os.environ.pop("ADMIN_TOKEN", None)
        else:
            os.environ["ADMIN_TOKEN"] = self._old_admin
        if self._old_gemini is None:
            os.environ.pop("GEMINI_API_KEY", None)
        else:
            os.environ["GEMINI_API_KEY"] = self._old_gemini

    def tearDown(self):
        self.tmp.cleanup()

    def vagas(self, pid=2):
        return next(p["vagas"] for p in self.c.get("/api/planos").get_json() if p["id"] == pid)

    def test_01_planos_publicos(self):
        r = self.c.get("/api/planos")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.get_json()), 5)

    def test_02_pedido_persiste_e_baixa_vaga(self):
        antes = self.vagas()
        r = self.c.post("/api/pedidos", json=PEDIDO)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["total"], 199.8)
        self.assertEqual(self.vagas(), antes - 1)
        c2 = create_app(self.db_path).test_client()
        nomes = [p["nome_atleta"] for p in c2.get("/api/pedidos", headers=H).get_json()]
        self.assertIn("Joãozinho Teste", nomes)

    def test_03_validacoes(self):
        r = self.c.post("/api/pedidos", json={**PEDIDO, "email": "invalido", "quantidade": 99, "telefone": "123"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.get_json()["erros"]), {"email", "quantidade", "telefone"})
        self.assertEqual(self.c.post("/api/pedidos", data="nao-json").status_code, 400)
        self.assertEqual(self.c.post("/api/pedidos", json={**PEDIDO, "plano_id": 999}).status_code, 404)

    def test_04_sql_injection_e_tratada_como_texto(self):
        r = self.c.post("/api/contatos", json={"nome": "x'); DROP TABLE planos;--", "email": "a@b.co",
                        "mensagem": "mensagem qualquer"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(self.c.get("/api/planos").get_json()), 5)
        nomes = [c["nome"] for c in self.c.get("/api/contatos", headers=H).get_json()]
        self.assertIn("x'); DROP TABLE planos;--", nomes)

    def test_05_admin_exige_token(self):
        self.assertEqual(self.c.get("/api/pedidos").status_code, 401)
        self.assertEqual(self.c.get("/api/pedidos", headers={"X-Admin-Token": "errado"}).status_code, 401)
        self.assertEqual(self.c.get("/api/pedidos", headers=H).status_code, 200)

    def test_06_sem_vagas(self):
        self.c.put("/api/planos/2", json={"preco_mensal": 99.9, "vagas": 0, "disponivel": 1}, headers=H)
        self.assertEqual(self.c.post("/api/pedidos", json=PEDIDO).status_code, 409)

    def test_07_status_cancelar_devolve_vaga_e_exclusao_controlada(self):
        pid = self.c.post("/api/pedidos", json=PEDIDO).get_json()["id"]
        v = self.vagas()
        self.assertEqual(self.c.delete(f"/api/pedidos/{pid}", headers=H).status_code, 409)
        self.assertEqual(self.c.patch(f"/api/pedidos/{pid}", json={"status": "cancelado"}, headers=H).status_code, 200)
        self.assertEqual(self.vagas(), v + 1)
        self.assertEqual(self.c.patch(f"/api/pedidos/{pid}", json={"status": "pago"}, headers=H).status_code, 409)
        self.assertEqual(self.c.delete(f"/api/pedidos/{pid}", headers=H).status_code, 200)

    def test_08_plano_com_pedido_nao_exclui_e_cadastro_de_plano(self):
        self.assertEqual(self.c.delete("/api/planos/2", headers=H).status_code, 409)
        novo = {"nome": "Plano Novo", "descricao": "Descrição do plano novo", "categoria": "Geral",
                "preco_mensal": "59,90", "vagas": 5}
        r = self.c.post("/api/planos", json=novo, headers=H)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.c.post("/api/planos", json=novo, headers=H).status_code, 409)
        self.assertEqual(self.c.delete(f"/api/planos/{r.get_json()['id']}", headers=H).status_code, 200)

    def test_09_resumo_agregacao(self):
        r = self.c.get("/api/resumo", headers=H).get_json()
        todos = self.c.get("/api/pedidos", headers=H).get_json()
        self.assertEqual(r["pedidos"], len(todos))
        self.assertEqual(r["pagos"], sum(p["status"] == "pago" for p in todos))
        receitas = [x["receita"] for x in r["por_plano"]]
        self.assertEqual(receitas, sorted(receitas, reverse=True))

    def test_10_dados_de_demonstracao_quatro_turmas_com_time_e_meio(self):
        for plano in (1, 2, 3, 4):
            ped = self.c.get(f"/api/pedidos?plano_id={plano}", headers=H).get_json()
            ativos = [p for p in ped if p["status"] != "cancelado"]
            self.assertEqual(len(ativos), 16, f"turma {plano}")
        self.assertEqual(self.c.get("/api/pedidos?plano_id=abc", headers=H).status_code, 400)

    def test_11_escalacao_e_chamada(self):
        r = self.c.get("/api/escalacao/1")
        self.assertEqual(r.status_code, 401)
        d = self.c.get("/api/escalacao/1", headers=H).get_json()
        self.assertEqual(d["formacao"], "4-3-3")
        ids = [a["id"] for a in d["atletas"]]
        self.assertGreaterEqual(len(ids), 11)
        tit = {str(i): ids[i] for i in range(11)}
        ok = self.c.put("/api/escalacao/1", json={"formacao": "4-4-2", "titulares": tit}, headers=H)
        self.assertEqual(ok.status_code, 200)
        d = self.c.get("/api/escalacao/1", headers=H).get_json()
        self.assertEqual((d["formacao"], len(d["titulares"])), ("4-4-2", 11))
        for ruim in ({"formacao": "9-9", "titulares": {}}, {"formacao": "4-4-2", "titulares": {"0": ids[0], "1": ids[0]}},
                     {"formacao": "4-4-2", "titulares": {"0": 999999}}, {"formacao": "4-4-2", "titulares": {"11": ids[0]}}):
            self.assertEqual(self.c.put("/api/escalacao/1", json=ruim, headers=H).status_code, 400)
        marcas = {str(ids[0]): True, str(ids[1]): False}
        for _ in range(2):
            self.assertEqual(self.c.put("/api/presencas", json={"data": "2026-11-22", "marcas": marcas}, headers=H).status_code, 200)
        self.assertEqual(self.c.get("/api/presencas?data=2026-11-22", headers=H).get_json(),
                         {str(ids[0]): True, str(ids[1]): False})
        self.assertEqual(self.c.put("/api/presencas", json={"data": "x", "marcas": marcas}, headers=H).status_code, 400)

    def test_12_chat_offline(self):
        r = self.c.post("/api/chat", json={"mensagem": "Quanto custa o plano?"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["origem"], "offline")
        self.assertIn("R$", r.get_json()["resposta"])
        fora = self.c.post("/api/chat", json={"mensagem": "Quem ganhou a eleição?"}).get_json()["resposta"]
        self.assertIn("escolinha", fora.lower())
        self.assertEqual(self.c.post("/api/chat", json={"mensagem": "x" * 501}).status_code, 400)
        sub = self.c.post("/api/chat", json={"mensagem": "Quanto custa o Sub-11?"}).get_json()["resposta"]
        self.assertIn("Futsal Sub-11", sub)
        self.assertNotIn("Sub-13", sub)

    def test_13_receita_sem_ruido_de_ponto_flutuante(self):
        r = self.c.get("/api/resumo", headers=H).get_json()
        for x in r["por_plano"]:
            self.assertEqual(x["receita"], round(x["receita"], 2))

    def test_14_env_com_bom_e_banco_relativo(self):
        from app import carregar_env
        env = os.path.join(self.tmp.name, ".env")
        with open(env, "w", encoding="utf-8-sig") as f:
            f.write("CHAVE_TESTE_BOM=ok\r\n")
        os.environ.pop("CHAVE_TESTE_BOM", None)
        carregar_env(env)
        self.assertEqual(os.environ.get("CHAVE_TESTE_BOM"), "ok")
        os.environ.pop("CHAVE_TESTE_BOM", None)

    def test_15_valor_historico_preservado_apos_alterar_preco_do_plano(self):
        criado = self.c.post("/api/pedidos", json=PEDIDO)
        self.assertEqual(criado.status_code, 201)
        pid = criado.get_json()["id"]
        self.c.patch(f"/api/pedidos/{pid}", json={"status": "pago"}, headers=H)

        # Altera preço atual do plano 2
        att = self.c.put("/api/planos/2", json={"preco_mensal": 250.00, "vagas": 5, "disponivel": 1}, headers=H)
        self.assertEqual(att.status_code, 200)

        pedidos = self.c.get("/api/pedidos", headers=H).get_json()
        alvo = next(p for p in pedidos if p["id"] == pid)
        self.assertEqual(alvo["total"], 199.8)

    def test_16_integridade_fk_restricao_exclusao_cliente_com_pedido(self):
        self.c.post("/api/pedidos", json=PEDIDO)
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM clientes WHERE email = ?", ("maria@example.com",))
        conn.close()

    def test_17_tabela_pagamentos_e_cascata_ao_excluir_pedido_cancelado(self):
        pid = self.c.post("/api/pedidos", json=PEDIDO).get_json()["id"]
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        qtd_antes = conn.execute("SELECT COUNT(*) FROM pagamentos WHERE pedido_id = ?", (pid,)).fetchone()[0]
        conn.close()
        self.assertEqual(qtd_antes, 1)

        self.assertEqual(self.c.patch(f"/api/pedidos/{pid}", json={"status": "cancelado"}, headers=H).status_code, 200)
        self.assertEqual(self.c.delete(f"/api/pedidos/{pid}", headers=H).status_code, 200)

        conn = sqlite3.connect(self.db_path)
        qtd_depois = conn.execute("SELECT COUNT(*) FROM pagamentos WHERE pedido_id = ?", (pid,)).fetchone()[0]
        conn.close()
        self.assertEqual(qtd_depois, 0)

    def test_18_esquema_possui_sete_tabelas(self):
        conn = sqlite3.connect(self.db_path)
        tabelas = {
            r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        conn.close()
        self.assertEqual(
            tabelas,
            {"clientes", "planos", "pedidos", "pagamentos", "contatos", "escalacoes", "presencas"},
        )

    def test_19_reproducao_em_novo_banco_isolado(self):
        db2 = os.path.join(self.tmp.name, "reproducao.db")
        app2 = create_app(db2)
        c2 = app2.test_client()
        self.assertEqual(len(c2.get("/api/planos").get_json()), 5)
        resumo = c2.get("/api/resumo", headers=H).get_json()
        self.assertEqual(resumo["clientes"], 65)


if __name__ == "__main__":
    unittest.main()
