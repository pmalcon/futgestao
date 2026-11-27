-- Índice adicional: a listagem do painel filtra pedidos por status e ordena por data.
CREATE INDEX IF NOT EXISTS idx_pedidos_status_data ON pedidos (status, data DESC);
