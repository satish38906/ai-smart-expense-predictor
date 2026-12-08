-- =====================================================================
-- AI Smart Expense Predictor - PostgreSQL schema
-- Run once:  psql "$DATABASE_URL" -f database/schema.sql
--       or:  python backend/init_db.py
-- The script is idempotent (safe to run more than once).
-- =====================================================================

-- ---------- users ----------
CREATE TABLE IF NOT EXISTS users (
    id                   SERIAL PRIMARY KEY,
    name                 VARCHAR(100)  NOT NULL,
    email                VARCHAR(255)  NOT NULL UNIQUE,
    password_hash        VARCHAR(255)  NOT NULL,
    currency             VARCHAR(8)    NOT NULL DEFAULT 'INR',
    savings_goal_percent SMALLINT      NOT NULL DEFAULT 20
                         CHECK (savings_goal_percent BETWEEN 0 AND 90),
    created_at           TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- ---------- categories ----------
-- user_id IS NULL  -> system default category visible to everybody
-- user_id = <id>   -> custom category owned by one user
CREATE TABLE IF NOT EXISTS categories (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER REFERENCES users(id) ON DELETE CASCADE,
    name        VARCHAR(50)  NOT NULL,
    is_default  BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_categories_scope_name
    ON categories (COALESCE(user_id, 0), LOWER(name));

-- ---------- income ----------
CREATE TABLE IF NOT EXISTS income (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source      VARCHAR(100)  NOT NULL,
    amount      NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    income_date DATE          NOT NULL,
    notes       VARCHAR(255),
    created_at  TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_income_user_date ON income (user_id, income_date);

-- ---------- expenses ----------
-- category_source: 'manual'    = user picked the category
--                  'ai'        = category predicted by the ML classifier
--                  'corrected' = user changed a category that the AI had assigned
CREATE TABLE IF NOT EXISTS expenses (
    id              SERIAL PRIMARY KEY,
    user_id         INTEGER       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id     INTEGER       NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    description     VARCHAR(255)  NOT NULL,
    amount          NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    expense_date    DATE          NOT NULL,
    payment_method  VARCHAR(30)   NOT NULL DEFAULT 'Other',
    ai_category_id  INTEGER       REFERENCES categories(id) ON DELETE SET NULL,
    category_source VARCHAR(10)   NOT NULL DEFAULT 'manual'
                    CHECK (category_source IN ('manual', 'ai', 'corrected')),
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_expenses_user_date ON expenses (user_id, expense_date);
CREATE INDEX IF NOT EXISTS idx_expenses_user_category ON expenses (user_id, category_id);

-- ---------- budgets ----------
-- category_id NULL = overall monthly budget; month is always the 1st day of the month.
CREATE TABLE IF NOT EXISTS budgets (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id INTEGER       REFERENCES categories(id) ON DELETE CASCADE,
    month       DATE          NOT NULL,
    amount      NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    created_at  TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_budgets_user_cat_month
    ON budgets (user_id, COALESCE(category_id, 0), month);

-- ---------- predictions ----------
CREATE TABLE IF NOT EXISTS predictions (
    id               SERIAL PRIMARY KEY,
    user_id          INTEGER       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_month     DATE          NOT NULL,
    predicted_amount NUMERIC(12,2) NOT NULL CHECK (predicted_amount >= 0),
    model_name       VARCHAR(40)   NOT NULL,
    mae              NUMERIC(12,2),
    confidence       VARCHAR(10)   NOT NULL DEFAULT 'low'
                     CHECK (confidence IN ('low', 'medium', 'high')),
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, target_month)
);

-- ---------- savings_suggestions ----------
CREATE TABLE IF NOT EXISTS savings_suggestions (
    id               SERIAL PRIMARY KEY,
    user_id          INTEGER       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id      INTEGER       REFERENCES categories(id) ON DELETE SET NULL,
    title            VARCHAR(150)  NOT NULL,
    message          TEXT          NOT NULL,
    potential_saving NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (potential_saving >= 0),
    suggestion_type  VARCHAR(30)   NOT NULL,
    priority         VARCHAR(10)   NOT NULL DEFAULT 'medium'
                     CHECK (priority IN ('low', 'medium', 'high')),
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_suggestions_user ON savings_suggestions (user_id);

-- ---------- reference data: default categories (not user data) ----------
INSERT INTO categories (user_id, name, is_default) VALUES
    (NULL, 'Food', TRUE),
    (NULL, 'Travel', TRUE),
    (NULL, 'Shopping', TRUE),
    (NULL, 'Bills', TRUE),
    (NULL, 'Healthcare', TRUE),
    (NULL, 'Entertainment', TRUE),
    (NULL, 'Other', TRUE)
ON CONFLICT DO NOTHING;
