-- EXPLAIN antes/depois do índice no PostgreSQL (Neon ou local).
-- Como usar: cole no SQL Editor do Neon (ou psql -f) e copie o resultado para o relatório.
-- Tudo roda dentro de uma transação que termina em ROLLBACK: nenhum dado ou índice fica alterado.
-- Com poucas linhas o PostgreSQL ignora índices; por isso a transação gera 20.000 pedidos de teste.

BEGIN;

DROP INDEX IF EXISTS idx_pedidos_status_data;

INSERT INTO pedidos (cliente_id, plano_id, nome_atleta, quantidade, data, status)
SELECT (SELECT MIN(id) FROM clientes), (SELECT MIN(id) FROM planos), 'Atleta de teste', 1,
       now() - (g || ' minutes')::interval,
       (ARRAY['pago','pago','pago','cancelado','pendente'])[1 + g % 5]
FROM generate_series(1, 20000) AS g;
-- Deixa o status 'cancelado' raro (como na vida real): o índice só compensa quando o filtro é seletivo.
UPDATE pedidos SET status = 'pago' WHERE nome_atleta = 'Atleta de teste' AND status = 'cancelado' AND id % 50 <> 0;
ANALYZE pedidos;

-- ANTES do índice
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF)
SELECT p.id, c.nome, pl.nome, p.status, p.data
FROM pedidos p JOIN clientes c ON c.id = p.cliente_id JOIN planos pl ON pl.id = p.plano_id
WHERE p.status = 'cancelado'
ORDER BY p.data DESC;

CREATE INDEX idx_pedidos_status_data ON pedidos (status, data DESC);
ANALYZE pedidos;

-- DEPOIS do índice
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF)
SELECT p.id, c.nome, pl.nome, p.status, p.data
FROM pedidos p JOIN clientes c ON c.id = p.cliente_id JOIN planos pl ON pl.id = p.plano_id
WHERE p.status = 'cancelado'
ORDER BY p.data DESC;

ROLLBACK;
