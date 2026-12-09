-- Fictional records with stable IDs. Rerunning setup keeps existing rows intact.
INSERT INTO customers (id, name) VALUES
    (1, 'Kudakwashe Kaseke'),
    (2, 'Kudzai Dube'),
    (3, 'Nyasha Banda')
ON CONFLICT (id) DO NOTHING;

-- Nyasha has a saved recipient and no seeded transfers, so she appears in report C on a fresh setup.
INSERT INTO recipients (id, customer_id, name) VALUES
    (1, 1, 'Ruvarashe Moyo'),
    (2, 1, 'Tatenda Moyo'),
    (3, 2, 'Blessing Dube'),
    (4, 3, 'Chipo Banda')
ON CONFLICT (id) DO NOTHING;

-- Relative dates keep the report examples useful when the database is first created.
INSERT INTO transfers (id, customer_id, recipient_id, amount_cents, fee_cents, total_cents, status, created_at) VALUES
    (1, 1, 1, 12500, 375, 12875, 'PENDING',   datetime('now', '-10 minutes')),
    (2, 1, 2, 5000,  200, 5200,  'PAID',      datetime('now', '-55 minutes')),
    (3, 1, 1, 7500,  225, 7725,  'PENDING',   datetime('now', '-2 hours')),
    (4, 1, 2, 20000, 600, 20600, 'FAILED',    datetime('now', '-1 day')),
    (5, 1, 1, 32500, 975, 33475, 'PAID',      datetime('now', 'start of month')),
    (6, 1, 2, 1000,  200, 1200,  'CANCELLED', datetime('now', 'start of month', '-1 day')),
    (7, 2, 3, 10000, 300, 10300, 'PAID',      datetime('now', '-30 minutes')),
    (8, 2, 3, 6667,  200, 6867,  'PENDING',   datetime('now', '-3 hours')),
    (9, 2, 3, 4000,  200, 4200,  'FAILED',    datetime('now', '-5 days')),
    (10, 2, 3, 50000, 1500, 51500, 'PAID',    datetime('now', 'start of month', '-2 days'))
ON CONFLICT (id) DO NOTHING;
