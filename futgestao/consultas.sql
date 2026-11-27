-- Consulta 1 (JOIN): pedidos com responsável, plano e total. Usada na tabela do painel.
SELECT p.id, c.nome AS responsavel, p.nome_atleta, pl.nome AS plano,
       p.quantidade, ROUND(p.quantidade * pl.preco_mensal, 2) AS total,
       p.status, p.data
FROM pedidos p
JOIN clientes c ON c.id  = p.cliente_id
JOIN planos  pl ON pl.id = p.plano_id
WHERE p.status = 'pendente'
ORDER BY p.data DESC;

-- Consulta 2 (agregação): receita e quantidade de pedidos pagos por plano. Usada no resumo do painel.
SELECT pl.nome AS plano, COUNT(p.id) AS pedidos_pagos,
       ROUND(COALESCE(SUM(p.quantidade * pl.preco_mensal), 0), 2) AS receita
FROM planos pl
LEFT JOIN pedidos p ON p.plano_id = pl.id AND p.status = 'pago'
GROUP BY pl.id
ORDER BY receita DESC;
