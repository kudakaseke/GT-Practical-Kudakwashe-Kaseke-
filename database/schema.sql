-- Amounts are stored as whole US cents so sums and comparisons are exact.
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS recipients (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    UNIQUE (customer_id, id)
) STRICT;

CREATE TABLE IF NOT EXISTS transfers (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    recipient_id INTEGER NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents BETWEEN 1000 AND 100000),
    fee_cents INTEGER NOT NULL CHECK (fee_cents >= 200),
    total_cents INTEGER NOT NULL CHECK (total_cents = amount_cents + fee_cents),
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- The pair prevents a transfer to a recipient saved by another customer.
    FOREIGN KEY (customer_id, recipient_id) REFERENCES recipients(customer_id, id)
) STRICT;

-- The customer index supports history lists. The status index supports the pending report.
CREATE INDEX IF NOT EXISTS transfers_by_customer
    ON transfers (customer_id, created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS transfers_by_status
    ON transfers (status, created_at);
