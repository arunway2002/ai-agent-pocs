-- One database with one schema per topic. Safe to run again.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE SCHEMA IF NOT EXISTS expense;
CREATE SCHEMA IF NOT EXISTS budget;
CREATE SCHEMA IF NOT EXISTS supply;
CREATE SCHEMA IF NOT EXISTS rag;
CREATE SCHEMA IF NOT EXISTS agents;

-- Expense audit
CREATE TABLE IF NOT EXISTS expense.exchange_rates (
    currency    char(3) PRIMARY KEY,
    rate_to_eur numeric(10, 4) NOT NULL CHECK (rate_to_eur > 0)
);

CREATE TABLE IF NOT EXISTS expense.hotel_limits (
    city      text PRIMARY KEY,
    limit_eur integer NOT NULL
);

CREATE TABLE IF NOT EXISTS expense.claims (
    id           text PRIMARY KEY,
    employee     text NOT NULL,
    date         date NOT NULL,
    submitted    date NOT NULL,
    category     text NOT NULL,
    city         text NOT NULL,
    amount       numeric(10, 2) NOT NULL CHECK (amount > 0),
    currency     char(3) NOT NULL REFERENCES expense.exchange_rates,
    nights       integer NOT NULL DEFAULT 0,
    receipt      boolean NOT NULL,
    pre_approval boolean NOT NULL,
    guests       text[] NOT NULL DEFAULT '{}',
    description  text NOT NULL,
    status       text NOT NULL CHECK (status IN ('open', 'paid'))
);

-- Budget variance, in whole EUR
CREATE TABLE IF NOT EXISTS budget.accounts (
    account        text PRIMARY KEY,
    name           text NOT NULL,
    owner          text NOT NULL,
    monthly_budget integer NOT NULL CHECK (monthly_budget > 0)
);

CREATE TABLE IF NOT EXISTS budget.postings (
    month   text NOT NULL,
    account text NOT NULL REFERENCES budget.accounts,
    vendor  text NOT NULL,
    amount  integer NOT NULL,
    PRIMARY KEY (month, account, vendor)
);

-- Late shipments, in whole EUR
CREATE TABLE IF NOT EXISTS supply.shipments (
    id                  text PRIMARY KEY,
    material            text NOT NULL,
    supplier            text NOT NULL,
    days_late           integer NOT NULL,
    dangerous_goods     boolean NOT NULL,
    air_freight_cost    integer NOT NULL,
    local_supplier_cost integer NOT NULL
);

CREATE TABLE IF NOT EXISTS supply.orders (
    id              text PRIMARY KEY,
    shipment_id     text NOT NULL REFERENCES supply.shipments,
    customer        text NOT NULL,
    key_account     boolean NOT NULL,
    days_late       integer NOT NULL,
    penalty_per_day integer NOT NULL
);

-- Document search. The vector column has no fixed length, so that another embedding model can be
-- used. An exact search is fast for small documents. Many documents need a fixed length and an index.
CREATE TABLE IF NOT EXISTS rag.sections (
    use_case     text NOT NULL,
    id           text NOT NULL,
    title        text NOT NULL,
    text         text NOT NULL,
    fingerprint  text NOT NULL,   -- Changes with the text or the model, so only new text is embedded
    embedding    vector NOT NULL,
    PRIMARY KEY (use_case, id)
);

-- Audit log
CREATE TABLE IF NOT EXISTS agents.runs (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    use_case       text NOT NULL,
    item_id        text NOT NULL,
    model          text NOT NULL,
    status         text NOT NULL CHECK (status IN ('running', 'waiting', 'decided', 'failed')),
    started_at     timestamptz NOT NULL DEFAULT now(),
    finished_at    timestamptz,
    recommendation text,
    human_decision text CHECK (human_decision IN ('accepted', 'declined')),
    comment        text,
    decided_at     timestamptz
);

CREATE TABLE IF NOT EXISTS agents.run_steps (
    run_id bigint NOT NULL REFERENCES agents.runs ON DELETE CASCADE,
    step   integer NOT NULL,
    agent  text NOT NULL,
    text   text NOT NULL,
    data   jsonb NOT NULL,
    PRIMARY KEY (run_id, step)
);
