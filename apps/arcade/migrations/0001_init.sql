CREATE TABLE IF NOT EXISTS scores (
    id         SERIAL PRIMARY KEY,
    name       TEXT NOT NULL,
    score      INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
