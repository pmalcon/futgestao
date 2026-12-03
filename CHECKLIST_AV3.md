# Checklist AV3 - critério por critério

Legenda: ✅ atendido no código (com onde ver) · ⚠️ depende do grupo (não dá para resolver só com código)

## Desenvolvimento Web para IA (seções 6, 7, 9, 10 e 20.1 do documento)

| Critério | Status | Onde ver / como comprovar |
|---|---|---|
| Tema ligado à venda de produto/serviço | ✅ | Venda de planos de matrícula (`templates/index.html`, seção Planos) |
| Formulário (contato/cadastro/inscrição) | ✅ | Formulários de Matrícula e Contato, ambos gravam no banco |
| Cabeçalho + logomarca | ✅ | `<header class="site-header">` com a logomarca (`static/images/logo.png`) e o nome FutGestão; favicon em `static/images/favicon.png` |
| Menu funcional com 4 ou mais itens, cada um com sua seção | ✅ | 5 itens (Início, Sobre, Planos, Matrícula, Contato) ligados às `id` das seções; menu hambúrguer no celular |
| Corpo em seções, com serviços em cards | ✅ | Seção Planos: cards gerados a partir do banco |
| Área com formulário | ✅ | Seções Matrícula e Contato |
| Rodapé organizado | ✅ | `<footer class="site-footer">` com 3 colunas |
| Cores compatíveis com o tema e paleta agradável | ✅ | Verde/azul-escuro/laranja, variáveis em `:root` (`style.css`) |
| Imagens de boa qualidade | ✅ | Imagens próprias do grupo em WebP/PNG (`hero.webp`, `sobre.webp`, `logo.png`). ⚠️ Se o professor exigir fotos reais, substitua em `static/images/` |
| Responsivo | ✅ | Media queries em 960px e 720px; testado em 1280px e 390px, sem rolagem horizontal |
| Cards com `display:grid` ou `flex` | ✅ | `.cards` usa `display: grid` (`style.css`) |
| Integração com IA com API | ✅ | `chatbot.py` chama a API REST do Gemini (`generateContent`) |
| Persona própria (nome e perfil coerentes) | ✅ | "Léo, o Capitão", treinador animado da escolinha (`montar_instrucao`) |
| Contexto e mecanismos para não fugir do tema | ✅ | Prompt de sistema com dados reais do banco + 5 regras, limite de 500 caracteres, histórico de 6 mensagens, limite de 20 msgs/min, `maxOutputTokens` baixo |
| Chatbot funcionando na apresentação | ⚠️ | Precisa de `GEMINI_API_KEY` no `.env`. O cabeçalho do chat mostra "Assistente com IA (Gemini)" ou "(modo offline)". Se aparecer offline, veja o terminal: o erro da API é impresso lá |
| README completo | ✅ | `README.md` (integrantes, tecnologias, instalação, funcionalidades, IA, estrutura) |
| Organização do código | ✅ | `app.py`, `db.py`, `chatbot.py`, `templates/`, `static/`, `tests/`, `docs/` |
| GitHub: único repositório, commits dos 3, mensagens claras | ⚠️ | Criar o repositório e cada integrante fazer commits reais ao longo dos dias |
| Relatório (template, ABNT, referências) | ⚠️ | Escrever no template. Insumos prontos: README, `docs/evidencias_*.txt`, diagrama Mermaid |
| Seminário 8 a 10 min com demonstração real | ⚠️ | Roteiro sugerido abaixo |

## Banco de Dados / Backend (seção 14.2 do documento)

| Requisito obrigatório | Status | Onde ver / como comprovar |
|---|---|---|
| 3 ou mais tabelas, PK em todas | ✅ | 7 tabelas em `schema.sql`: `clientes`, `planos`, `pedidos`, `pagamentos`, `contatos`, `escalacoes`, `presencas` (todas com PK; `escalacoes` usa `plano_id` e `presencas` usa `pedido_id + data`) |
| Pelo menos 2 relacionamentos por FK | ✅ | `pedidos.cliente_id → clientes.id`, `pedidos.plano_id → planos.id`, `pagamentos.pedido_id → pedidos.id`, `escalacoes.plano_id → planos.id` e `presencas.pedido_id → pedidos.id`. Prova: `docs/evidencias_consultas.txt` mostra o banco rejeitando FK inválida |
| Persistência real (sobrevive a atualizar/reiniciar) | ✅ | SQLite em arquivo. Teste `test_02_pedido_persiste_e_baixa_vaga` reinicia a aplicação e relê o dado |
| Cadastro e consulta de produtos | ✅ | `POST /api/planos` (painel) e `GET /api/planos` |
| Cadastro e consulta de contato/pedido | ✅ | `POST /api/pedidos`, `POST /api/contatos`, `GET /api/pedidos`, `GET /api/contatos` |
| Formulário obrigatório salva no banco | ✅ | Matrícula e Contato (conferir no painel `/admin`) |
| PostgreSQL (preferência do professor) | ⚠️ | Código e SQL prontos e validados em PostgreSQL 16 local. **A conexão com o Neon precisa ser testada por vocês** (`DATABASE_URL` no `.env` + `requirements-postgres.txt`) |
| Pelo menos 1 atualização ou exclusão controlada | ✅ | `PATCH /api/pedidos/<id>` (transições válidas), `PUT /api/planos/<id>`, `DELETE /api/pedidos/<id>` só se cancelado, `DELETE /api/planos/<id>` bloqueado se houver pedidos |
| 2 consultas SQL: JOIN e filtro/ordenação/agregação, com uso real | ✅ | `consultas.sql`: (1) JOIN de 3 tabelas + filtro + ORDER BY, usada no painel; (2) COUNT/SUM/GROUP BY, usada no resumo. Resultados reais em `docs/evidencias_consultas.txt` |
| 1 índice adicional justificado | ✅ | `indice.sql`: `idx_pedidos_status_data (status, data DESC)`, justificado pela listagem do painel |
| EXPLAIN antes/depois interpretado | ✅ | SQLite: `python docs/explain.py`. PostgreSQL: `docs/explain_postgres.sql` (Seq Scan → Bitmap Index Scan, validado em PostgreSQL 16). Interpretação no README |
| Validar campos obrigatórios e tipos | ✅ | Funções `campo_*` em `app.py`; retorno 400 com erro por campo; `CHECK` no banco |
| Consultas parametrizadas / ORM | ✅ | Todas usam `?`; teste de SQL injection |
| Sem senhas/chaves/dados reais no GitHub | ✅ | `.env` no `.gitignore`; `.env.example` sem segredos; dados 100% fictícios (`@example.com`). ⚠️ Antes do push, confira `git status` para garantir que `.env` e `*.db` não foram |
| Script SQL/migrações + dados de demonstração | ✅ | `schema.sql` (SQLite) ou `schema_pg.sql` (PostgreSQL), `indice.sql`, `seed.sql`; o banco é criado sozinho na primeira execução. Para o Neon: `docs/neon_tudo.sql` |
| Relatório: ER, tabelas, rotas, validações, consultas, plano antes/depois, prints | ⚠️ | Diagrama ER (Mermaid) e textos no README; **os prints precisam ser tirados por vocês** rodando o projeto |
| Seminário: gravar e ler dado real; explicar modelo, JOIN e índice | ⚠️ | Roteiro abaixo; os 3 integrantes precisam ensaiar |

## Roteiro sugerido para o seminário (8 a 10 min)
1. (1 min) Problema e público-alvo; navegação pelo site.
2. (2 min) Preencher o formulário de matrícula ao vivo.
3. (2 min) Abrir `/admin`, mostrar o pedido recém-criado, mudar status, cancelar e excluir.
4. (2 min) Mostrar `schema.sql`, o diagrama ER e executar a consulta com JOIN; explicar o índice e o EXPLAIN antes/depois.
5. (2 min) Chatbot: perguntar sobre planos e tentar uma pergunta fora do tema; explicar persona, contexto e regras.
6. (1 min) Dificuldades, soluções e conclusão.

Dividam as partes: cada um precisa saber responder perguntas técnicas sobre qualquer item acima.
