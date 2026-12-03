-- FutGestão - esquema do banco (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS clientes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nome       TEXT NOT NULL CHECK (length(nome) BETWEEN 3 AND 80),
    email      TEXT NOT NULL UNIQUE,
    telefone   TEXT NOT NULL CHECK (length(telefone) BETWEEN 10 AND 11),
    criado_em  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS planos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    nome           TEXT NOT NULL UNIQUE CHECK (length(nome) BETWEEN 3 AND 60),
    descricao      TEXT NOT NULL,
    categoria      TEXT NOT NULL CHECK (categoria IN ('Sub-7','Sub-9','Sub-11','Sub-13','Sub-15','Geral')),
    preco_mensal   REAL NOT NULL CHECK (preco_mensal > 0),
    vagas          INTEGER NOT NULL CHECK (vagas >= 0),
    disponivel     INTEGER NOT NULL DEFAULT 1 CHECK (disponivel IN (0,1))
);

CREATE TABLE IF NOT EXISTS pedidos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id     INTEGER NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    plano_id       INTEGER NOT NULL REFERENCES planos(id)   ON DELETE RESTRICT,
    nome_atleta    TEXT NOT NULL CHECK (length(nome_atleta) BETWEEN 3 AND 80),
    quantidade     INTEGER NOT NULL CHECK (quantidade BETWEEN 1 AND 12),
    preco_unitario REAL NOT NULL CHECK (preco_unitario > 0),
    valor_total    REAL NOT NULL CHECK (valor_total > 0),
    data           TEXT NOT NULL DEFAULT (datetime('now')),
    status         TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente','pago','cancelado'))
);

CREATE TABLE IF NOT EXISTS pagamentos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id  INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    valor      REAL NOT NULL CHECK (valor > 0),
    metodo     TEXT NOT NULL DEFAULT 'pix' CHECK (metodo IN ('pix','dinheiro','cartao','transferencia')),
    status     TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente','confirmado','estornado')),
    registrado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS contatos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nome       TEXT NOT NULL CHECK (length(nome) BETWEEN 3 AND 80),
    email      TEXT NOT NULL,
    mensagem   TEXT NOT NULL CHECK (length(mensagem) BETWEEN 5 AND 1000),
    criado_em  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS escalacoes (
    plano_id      INTEGER PRIMARY KEY REFERENCES planos(id) ON DELETE CASCADE,
    formacao      TEXT NOT NULL,
    titulares     TEXT NOT NULL DEFAULT '{}',
    atualizado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS presencas (
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    data      TEXT NOT NULL,
    presente  INTEGER NOT NULL CHECK (presente IN (0,1)),
    PRIMARY KEY (pedido_id, data)
);
