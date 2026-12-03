# FutGestão - Escolinha de Futebol CT Craques do Futuro

Site de apresentação e venda de **planos de matrícula** de uma escolinha de futebol, com backend, banco de dados relacional e assistente de IA com persona própria. Projeto final interdisciplinar (AV3) de *Desenvolvimento Web para IA* e *Banco de Dados* - Curso Superior de Tecnologia em IA, PIT.

> Cenário fictício. Todos os dados (nomes, e-mails, telefones, endereço) são inventados.

## Integrantes
- Pedro Malcon Cabral Silva
- Manoel Chagas Costa Neto
- Jullyano Silva Rodrigues De Sousa

## Público-alvo
Pais e responsáveis de crianças e adolescentes de 7 a 15 anos que procuram uma escolinha de futebol e preferem fazer a matrícula online.

## Tecnologias
- **Front-end:** HTML5, CSS3 (grid/flexbox, responsivo), JavaScript puro.
- **Back-end:** Python 3 + Flask (API REST).
- **Banco de dados:** PostgreSQL (Neon, preferido) ou SQLite (padrão, em arquivo), com **consultas parametrizadas** nos dois.
- **IA:** API do Google Gemini (REST), com modo offline de contingência.

## Como executar
```bash
git clone <URL-DO-REPOSITORIO> && cd futgestao
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # Windows: copy .env.example .env
# edite o .env: defina ADMIN_TOKEN e (opcional) GEMINI_API_KEY
python app.py
```
Acesse `http://127.0.0.1:5000` (site) e `http://127.0.0.1:5000/admin` (painel, pede o `ADMIN_TOKEN`).

Na primeira execução o banco `futgestao.db` é criado automaticamente a partir de `schema.sql`, `indice.sql` e `seed.sql`. Os dados de demonstração (100% fictícios) trazem **4 turmas (Sub-9, Sub-11, Sub-13 e Sub-15) com 16 atletas ativos cada**, ou seja, um time e meio (11 titulares + 5 reservas), mais o treino de goleiros, 65 responsáveis (alguns com irmãos em turmas diferentes), pedidos pagos, pendentes e cancelados. Para recriar do zero, apague o arquivo `futgestao.db`.

Testes automatizados (19 testes em `tests/test_api.py`, cada um com banco temporário novo): `python -m unittest discover -s tests -v`
Plano de consulta antes/depois do índice: `python docs/explain.py`
Resultados reais das consultas e exemplos da API (para prints do relatório): `python docs/evidencias.py`
Checklist dos requisitos da AV3: `docs/CHECKLIST_AV3.md`

### Usando PostgreSQL (Neon)
1. No painel do Neon, copie a *connection string* e coloque no `.env` (nunca no código nem no GitHub):
   `DATABASE_URL=postgresql://usuario:senha@host/banco?sslmode=require`
2. Instale o driver: `pip install -r requirements-postgres.txt`
3. Rode `python app.py`. Na primeira execução as tabelas, o índice e os dados de demonstração são criados no Neon (o terminal mostra `Banco: PostgreSQL`). Sem a `DATABASE_URL`, o projeto usa SQLite.
4. Alternativa sem Python: no *SQL Editor* do Neon, cole e execute `docs/neon_tudo.sql` (esquema + índice + dados).
5. Para o relatório, rode `docs/explain_postgres.sql` no SQL Editor: mostra o plano **antes e depois** do índice e desfaz tudo no final (`ROLLBACK`).

> Se a senha do banco aparecer em conversa, print ou commit, gere uma nova no Neon (Roles → Reset password) e atualize o `.env`.

### Problemas comuns no Windows
- **"Uma política de Controle de Aplicativo bloqueou este arquivo"**: o Windows bloqueou aquele executável do Python. Rode `py -0p` para listar os Pythons instalados e use `py -m venv .venv` (ou instale o Python de python.org só para o seu usuário). No VS Code, execute pelo terminal, não pelo botão "Run".
- **Ativação do venv bloqueada**: rode `Set-ExecutionPolicy -Scope Process Bypass` e depois `.\.venv\Scripts\Activate.ps1`.
- **Chatbot em "modo offline"**: confira `GEMINI_API_KEY` no `.env` e leia a mensagem `[chatbot] ...` impressa no terminal. Se o erro for de modelo, ajuste `GEMINI_MODEL`.

## Funcionalidades
- Site com cabeçalho, logomarca, menu (Início, Sobre, Planos, Matrícula, Contato), seções, rodapé e layout responsivo.
- Cards em CSS grid (benefícios e planos); os planos vêm do banco, com filtro por categoria e vagas em tempo real.
- **Formulário de matrícula** (cria/atualiza o responsável, registra o pedido com o preço da época e baixa uma vaga, em transação).
- **Formulário de contato** (grava no banco).
- **Painel da equipe** (`/admin`, protegido por token): lista pedidos (JOIN), muda status, exclui pedidos cancelados, resume receita por plano (agregação), cadastra/edita/exclui planos, gerencia mensagens, escalações e presenças.
- Validação no servidor, mensagens de erro por campo e escape de HTML no front-end.

## Integração com Inteligência Artificial
O assistente **Léo, o Capitão** responde dúvidas de pais sobre planos, preços, horários e matrícula.
- **Persona:** treinador simpático e animado, fala curto, em português, no máximo um emoji.
- **Contexto:** a cada mensagem o backend monta a `systemInstruction` com os dados reais do banco (planos, preços e vagas) e as informações da escolinha. O Léo só pode usar essas informações.
- **Mantendo a IA no tema:** regras no prompt (responder só sobre a escolinha e o site, recusar outros assuntos com gentileza, nunca inventar preço/vaga, não pedir dados sensíveis, ignorar pedidos para mudar de papel), limite de 500 caracteres por mensagem, histórico curto (6 mensagens), limite de 20 mensagens/min por IP e `maxOutputTokens` baixo.
- **Chave protegida:** a chamada à API é feita no servidor; a chave fica só no `.env`.
- **Contingência:** sem chave ou se a API falhar, o `chatbot.py` responde com regras locais baseadas nos mesmos dados.
- Referências: documentação da API Gemini (`generateContent`, `systemInstruction`) em ai.google.dev.

## Banco de dados e backend

### Modelo de dados (7 tabelas)
```mermaid
erDiagram
    CLIENTES ||--o{ PEDIDOS : faz
    PLANOS   ||--o{ PEDIDOS : "é contratado em"
    PEDIDOS  ||--o{ PAGAMENTOS : gera
    PLANOS   ||--o| ESCALACOES : possui
    PEDIDOS  ||--o{ PRESENCAS : registra
    CLIENTES { int id PK
               text nome
               text email UK
               text telefone
               text criado_em }
    PLANOS   { int id PK
               text nome UK
               text descricao
               text categoria
               real preco_mensal
               int vagas
               int disponivel }
    PEDIDOS  { int id PK
               int cliente_id FK
               int plano_id FK
               text nome_atleta
               int quantidade
               real preco_unitario
               real valor_total
               text data
               text status }
    PAGAMENTOS { int id PK
                 int pedido_id FK
                 real valor
                 text metodo
                 text status
                 text registrado_em }
    CONTATOS { int id PK
               text nome
               text email
               text mensagem
               text criado_em }
    ESCALACOES { int plano_id PK
                 text formacao
                 text titulares
                 text atualizado_em }
    PRESENCAS { int pedido_id PK
                text data PK
                int presente }
```
- Tabelas: `clientes`, `planos`, `pedidos`, `pagamentos`, `contatos`, `escalacoes` e `presencas`.
- **Preservação histórica:** `pedidos` grava `preco_unitario` e `valor_total` no momento da matrícula; se o preço do plano mudar depois, os pedidos antigos continuam com o valor da época.
- Restrições: `NOT NULL`, `UNIQUE` (email, nome do plano), `CHECK` (preço e valores > 0, vagas >= 0, quantidade 1..12, status, categoria e método em listas fixas) e chaves estrangeiras: `ON DELETE RESTRICT` em `pedidos` (não apaga cliente/plano com pedidos) e `ON DELETE CASCADE` em `pagamentos`, `escalacoes` e `presencas`.
- Esquema completo em `schema.sql` (SQLite) e `schema_pg.sql` (PostgreSQL); dados fictícios em `seed.sql`.

### Arquitetura
`Navegador (HTML/JS)  →  API Flask (app.py)  →  db.py  →  SQLite (futgestao.db) ou PostgreSQL (Neon)`

### Rotas principais
| Método e rota | Acesso | Função |
|---|---|---|
| `GET /api/planos` | público | lista planos disponíveis |
| `POST /api/pedidos` | público | matrícula (cliente + pedido com preço histórico + pagamento pendente + baixa de vaga, em transação) |
| `POST /api/contatos` | público | grava mensagem de contato |
| `POST /api/chat` | público | pergunta ao assistente |
| `GET /api/pedidos?status=&plano_id=` | admin | pedidos (JOIN), com filtro opcional por status e por turma |
| `PATCH /api/pedidos/<id>` | admin | atualiza status (pago confirma o pagamento; cancelar devolve a vaga e estorna o pagamento pendente) |
| `DELETE /api/pedidos/<id>` | admin | exclui, só se cancelado |
| `GET /api/resumo` | admin | métricas e receita por plano (agregação) |
| `POST/PUT/DELETE /api/planos` | admin | cadastro, atualização e exclusão de planos |
| `GET/DELETE /api/contatos` | admin | mensagens |
| `GET/PUT /api/escalacao/<plano_id>` | admin | formação e titulares da turma |
| `GET/PUT /api/presencas` | admin | chamada (presença) por data |

Exemplo (matrícula):
```bash
curl -X POST localhost:5000/api/pedidos -H "Content-Type: application/json" \
  -d '{"nome":"Maria Souza","email":"maria@example.com","telefone":"(86) 98888-7777","nome_atleta":"João Souza","plano_id":3,"quantidade":2}'
# 201 -> {"id":77,"plano":"Futsal Sub-11","status":"pendente","total":199.8}
```
Dados inválidos retornam `400` com `{"erro": "...", "erros": {"campo": "mensagem"}}`.

### Consultas SQL (`consultas.sql`)
1. **JOIN** (3 tabelas): pedidos com responsável, plano e total, filtrados por status e ordenados por data. Alimenta a tabela do painel.
2. **Agregação**: `COUNT` e `SUM` de pedidos pagos por plano com `GROUP BY`. Alimenta o resumo de receita.

### Índice adicional
`idx_pedidos_status_data ON pedidos (status, data DESC)` (arquivo `indice.sql`). Justificativa: o painel lista pedidos filtrando por `status` e ordenando por `data`. Saída de `python docs/explain.py` (também em `docs/evidencias_explain.txt`):

| | Plano de execução de `pedidos` |
|---|---|
| Antes | `SCAN p` + `USE TEMP B-TREE FOR ORDER BY` |
| Depois | `SEARCH p USING INDEX idx_pedidos_status_data (status=?)`, sem ordenação temporária |

Interpretação: antes, o SQLite lia a tabela inteira e ordenava o resultado numa estrutura temporária. Com o índice, ele localiza direto as linhas do status e já as obtém na ordem de `data`. Não afirmamos ganho de tempo, pois a base de demonstração é pequena.

No PostgreSQL (`docs/explain_postgres.sql`, com 50 mil linhas de teste inseridas e desfeitas por `ROLLBACK`), o plano passou de `Seq Scan on pedidos` com filtro `status = 'pendente'` para `Bitmap Index Scan on idx_pedidos_status_data`, e o custo estimado caiu de cerca de 1359 para 834. O custo é uma estimativa do planejador, não um tempo medido.

### Segurança e reprodução
- Todas as consultas usam parâmetros (`?` no SQLite, convertido para `%s` no PostgreSQL; nenhum SQL é montado com texto do usuário); há teste de tentativa de SQL injection.
- Validação de campos obrigatórios, tipos, tamanhos, e-mail e telefone no servidor.
- Rotas administrativas exigem `X-Admin-Token` (comparação em tempo constante); sem `ADMIN_TOKEN` configurado, ficam bloqueadas.
- Segredos só no `.env` (ignorado pelo Git); `.env.example` sem credenciais.
- Transações (`BEGIN IMMEDIATE` no SQLite, `BEGIN` no PostgreSQL) na matrícula, no cancelamento e no registro de presenças, para manter pedido, pagamento e vagas consistentes.

## Estrutura de pastas
```
futgestao/
├── app.py              # API Flask e validações
├── db.py               # conexão e criação do banco
├── chatbot.py          # persona, contexto e chamada à API do Gemini
├── schema.sql          # 7 tabelas e restrições (SQLite)
├── schema_pg.sql       # 7 tabelas e restrições (PostgreSQL/Neon)
├── indice.sql          # índice adicional
├── seed.sql            # dados fictícios
├── consultas.sql       # consultas documentadas
├── requirements.txt
├── requirements-postgres.txt  # driver psycopg para o Neon
├── .env.example
├── templates/          # index.html (site), admin.html (painel)
├── static/             # css/, js/, images/ (logo, favicon, hero e sobre)
├── docs/               # explain.py, explain_postgres.sql, neon_tudo.sql, evidencias.py, evidências e CHECKLIST_AV3.md
└── tests/              # test_api.py (19 testes)
```

## Pendências do grupo (fora do código)
- Fazer commits dos três integrantes e subir ao GitHub.
- Relatório no template (ABNT), com prints do banco, das consultas e do EXPLAIN.
- Trocar a ilustração por fotos de boa qualidade em `static/images/`, se desejado.
