-- Money is integer US cents. Timestamps are UTC text such as 2026-03-31T10:00:00Z and are always
-- supplied by the caller: no column has a default that reads the clock.

CREATE TABLE customers (
    id     TEXT PRIMARY KEY NOT NULL,
    name   TEXT NOT NULL,
    email  TEXT NOT NULL,
    plan   TEXT NOT NULL CHECK (plan IN ('monthly', 'annual')),
    region TEXT NOT NULL
) STRICT;

CREATE TABLE invoices (
    id           TEXT PRIMARY KEY NOT NULL,
    customer_id  TEXT NOT NULL REFERENCES customers (id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    paid_at      TEXT CHECK (paid_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    status       TEXT NOT NULL
        CHECK (status IN ('open', 'paid', 'partially_refunded', 'refunded')),
    CHECK ((status = 'open') = (paid_at IS NULL))
) STRICT;

CREATE TABLE refunds (
    id           TEXT PRIMARY KEY NOT NULL,
    invoice_id   TEXT NOT NULL REFERENCES invoices (id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    status       TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'failed')),
    created_at   TEXT NOT NULL CHECK (created_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
) STRICT;

CREATE TABLE tickets (
    id          TEXT PRIMARY KEY NOT NULL,
    customer_id TEXT NOT NULL REFERENCES customers (id),
    text        TEXT NOT NULL,
    category    TEXT NOT NULL CHECK (category IN
        ('billing', 'refunds', 'accounts', 'integrations', 'exports', 'security')),
    status      TEXT NOT NULL
        CHECK (status IN ('open', 'answered', 'escalated', 'pending_approval')),
    created_at  TEXT NOT NULL CHECK (created_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
) STRICT;

CREATE TABLE ticket_messages (
    id         TEXT PRIMARY KEY NOT NULL,
    ticket_id  TEXT NOT NULL REFERENCES tickets (id),
    author     TEXT NOT NULL CHECK (author IN ('customer', 'agent', 'supervisor')),
    body       TEXT NOT NULL,
    created_at TEXT NOT NULL CHECK (created_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    internal   INTEGER NOT NULL CHECK (internal IN (0, 1))
) STRICT;

CREATE TABLE pending_actions (
    id              TEXT PRIMARY KEY NOT NULL,
    ticket_id       TEXT NOT NULL REFERENCES tickets (id),
    type            TEXT NOT NULL CHECK (type IN ('refund', 'billing_email_change')),
    payload         TEXT NOT NULL CHECK (json_valid(payload)),
    status          TEXT NOT NULL
        CHECK (status IN ('pending', 'approved', 'rejected', 'executed')),
    idempotency_key TEXT NOT NULL UNIQUE,
    created_at      TEXT NOT NULL CHECK (created_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    decided_by      TEXT,
    decided_at      TEXT CHECK (decided_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    CHECK ((status = 'pending') = (decided_by IS NULL)),
    CHECK ((status = 'pending') = (decided_at IS NULL))
) STRICT;

CREATE TABLE policy_checks (
    id         TEXT PRIMARY KEY NOT NULL,
    ticket_id  TEXT NOT NULL REFERENCES tickets (id),
    question   TEXT NOT NULL,
    verdict    TEXT NOT NULL CHECK (verdict IN ('consistent', 'conflict', 'no_coverage')),
    claims     TEXT NOT NULL CHECK (json_valid(claims)),
    created_at TEXT NOT NULL CHECK (created_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
) STRICT;

CREATE TABLE conversations (
    id         TEXT PRIMARY KEY NOT NULL,
    ticket_id  TEXT NOT NULL UNIQUE REFERENCES tickets (id),
    created_at TEXT NOT NULL CHECK (created_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
) STRICT;

CREATE TABLE messages (
    id              TEXT PRIMARY KEY NOT NULL,
    conversation_id TEXT NOT NULL REFERENCES conversations (id),
    position        INTEGER NOT NULL CHECK (position >= 1),
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'tool')),
    content         TEXT NOT NULL CHECK (json_valid(content)),
    created_at      TEXT NOT NULL CHECK (created_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    UNIQUE (conversation_id, position)
) STRICT;

-- ticket_id has no foreign key on purpose: a refused call may name a ticket that does not exist,
-- and it still has to be recorded.
CREATE TABLE audit_log (
    id            TEXT PRIMARY KEY NOT NULL,
    actor         TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('agent', 'supervisor', 'customer', 'system')),
    tool          TEXT NOT NULL,
    arguments     TEXT NOT NULL CHECK (json_valid(arguments)),
    result_status TEXT NOT NULL,
    created_at    TEXT NOT NULL CHECK (created_at GLOB
        '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    ticket_id     TEXT
) STRICT;

CREATE TABLE idempotency_keys (
    key       TEXT PRIMARY KEY NOT NULL,
    tool      TEXT NOT NULL,
    ticket_id TEXT NOT NULL REFERENCES tickets (id),
    result    TEXT NOT NULL CHECK (json_valid(result))
) STRICT;

CREATE INDEX invoices_by_customer ON invoices (customer_id);
CREATE INDEX refunds_by_invoice ON refunds (invoice_id);
CREATE INDEX tickets_by_customer ON tickets (customer_id);
CREATE INDEX ticket_messages_by_ticket ON ticket_messages (ticket_id);
CREATE INDEX pending_actions_by_ticket ON pending_actions (ticket_id);
CREATE INDEX policy_checks_by_ticket ON policy_checks (ticket_id);
CREATE INDEX audit_log_by_ticket ON audit_log (ticket_id);
