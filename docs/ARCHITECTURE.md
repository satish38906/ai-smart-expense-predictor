# System Architecture, Schema, API Design and Roadmap

## 1. Architecture

```
 ┌──────────────────────────┐        HTTPS + JSON         ┌──────────────────────────────────────────┐
 │  Browser                 │  Authorization: Bearer JWT  │  Flask REST API  (Render, gunicorn)      │
 │  React SPA (Vercel)      │ ──────────────────────────► │                                          │
 │  - pages / components    │                             │  routes/auth_profile  register, login... │
 │  - api.js (fetch + JWT)  │ ◄────────────────────────── │  routes/finance       CRUD, budgets      │
 │  - Chart.js charts       │        JSON responses       │  routes/insights      AI endpoints       │
 └──────────────────────────┘                             │  auth.py   JWT check, sets g.user_id     │
                                                          │  services.py  user-scoped queries        │
                                                          └──────────────┬─────────────┬─────────────┘
                                                                         │ SQL         │ Python calls
                                                          ┌──────────────▼──────┐  ┌───▼───────────────────┐
                                                          │ PostgreSQL (Neon)   │  │ ai_model package      │
                                                          │ users, expenses ... │  │ categorizer.py        │
                                                          └─────────────────────┘  │ predictor.py          │
                                                                                   │ analyzer.py           │
                                                                                   │ recommender.py        │
                                                                                   └───────────────────────┘
```

**Request flow (example: "Generate prediction")**
1. User clicks the button; `api.post('/predictions/generate')` sends the stored JWT.
2. `require_auth` verifies signature and expiry, loads the user, stores `g.user_id`.
3. The route loads *that user's* expenses from PostgreSQL.
4. `ai_model.predictor.forecast()` aggregates months with Pandas, back-tests three models, picks the best and predicts.
5. The forecast is upserted into `predictions`, compared with real spending and returned as JSON.
6. React renders the history/forecast line chart and the actual-vs-predicted bar chart.

**Design decisions**
- *Separation of concerns:* the `ai_model` package has no Flask or database imports, so it is unit-testable on its own.
- *Security:* passwords hashed with Werkzeug (salted scrypt); JWT HS256 with expiry; every SQL statement filters on `user_id` and uses parameterised queries (no string-built SQL with user data); CORS limited to configured origins; CSV export neutralises spreadsheet formula injection; secrets only via environment variables.
- *Portable SQL:* aggregation by month is done in Python/Pandas, keeping SQL simple.

## 2. Folder structure

```
frontend/
  src/ main.jsx  App.jsx  api.js  auth.jsx  format.js  useAsync.js  chartSetup.js  styles.css
  src/components/  Layout.jsx (responsive sidebar)  ui.jsx (Modal, Field, Spinner, ...)
  src/pages/  Login Register Dashboard Expenses Income Categories Budgets
              Predictions Suggestions Analytics Profile
backend/
  app.py (factory, CORS, error handlers)  config.py  db.py  auth.py  utils.py (validation)
  services.py  init_db.py  routes/{auth_profile,finance,insights}.py  tests/
ai_model/
  train_data.py  categorizer.py  predictor.py  analyzer.py  recommender.py  tests/
database/schema.sql
docs/
```

## 3. Database schema

| Table | Purpose | Key columns / constraints |
|-------|---------|---------------------------|
| `users` | Accounts | PK `id`; `email` UNIQUE; `savings_goal_percent` CHECK 0-90 |
| `categories` | Default (`user_id` NULL) and custom categories | FK `user_id` -> users (CASCADE); unique (user scope, lower(name)) |
| `income` | Earnings | FK `user_id` CASCADE; `amount` CHECK > 0 |
| `expenses` | Spending | FK `user_id` CASCADE; FK `category_id` RESTRICT; `ai_category_id` FK; `category_source` CHECK in (manual, ai, corrected); `amount` CHECK > 0; index (user, date) |
| `budgets` | Monthly limits | FK `user_id`, FK `category_id` (NULL = overall); unique (user, category, month) |
| `predictions` | Stored forecasts | FK `user_id`; UNIQUE (user, target_month); `confidence` CHECK |
| `savings_suggestions` | Generated advice | FK `user_id` CASCADE; FK `category_id` SET NULL; `priority` CHECK |

Relationships: one user has many categories, income rows, expenses, budgets, predictions and suggestions;
one category has many expenses and budgets. The full DDL is in `database/schema.sql`.

## 4. API design

Base path `/api`. All routes except register, login and health require `Authorization: Bearer <token>`.
Errors are JSON `{ "error": "message", "details": { "field": "reason" } }` with status
400 (validation), 401 (auth), 403, 404, 409 (conflict) or 500.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness check |
| POST | `/auth/register` | Create account, returns token + user |
| POST | `/auth/login` | Returns token + user |
| GET / PUT | `/profile` | Read / update name, currency, savings goal |
| PUT | `/profile/password` | Change password |
| GET / POST | `/categories` | List (default + own) / create |
| PUT / DELETE | `/categories/<id>` | Rename / delete own category (409 if in use) |
| GET | `/expenses?q&category_id&from&to&page&per_page` | Filtered, paginated list with total |
| POST | `/expenses` | Add (omit `category_id` -> AI categorises) |
| PUT / DELETE | `/expenses/<id>` | Update (changing an AI category marks it `corrected`) / delete |
| POST | `/expenses/categorize` | Preview AI category for a description |
| GET / POST | `/income` | List / add |
| PUT / DELETE | `/income/<id>` | Update / delete |
| GET | `/budgets?month=YYYY-MM` | Budgets with spent amount and percent |
| PUT | `/budgets` | Create or update (month, optional category_id, amount) |
| DELETE | `/budgets/<id>` | Remove budget |
| GET / POST | `/predictions`, `/predictions/generate` | Forecast (POST also saves it) with backtest and saved comparison |
| GET | `/analytics?months=3..24` | Pattern analysis, anomalies, income vs expense |
| GET / POST | `/suggestions`, `/suggestions/generate` | Stored suggestions / regenerate |
| GET | `/dashboard` | Totals, budget, charts data, prediction, recent items, suggestions |
| GET | `/reports/export?type=expenses|income&from&to` | CSV download |

## 5. Development roadmap (as followed)

| Phase | Work | Output |
|-------|------|--------|
| 1. Analysis and design | Requirements, schema, API contract | This document, `schema.sql` |
| 2. Database | Tables, constraints, indexes, seed categories | `database/schema.sql`, `init_db.py` |
| 3. ML module | Categoriser, forecaster, analyser, recommender + unit tests | `ai_model/` |
| 4. Backend | Config, auth, validation, CRUD, AI endpoints + API tests | `backend/` |
| 5. Frontend | Layout, auth pages, CRUD pages, charts, AI pages | `frontend/` |
| 6. Integration testing | End-to-end manual flows, responsive checks | Test log |
| 7. Deployment | Neon, Render, Vercel configuration | `render.yaml`, `vercel.json`, `DEPLOYMENT.md` |
| 8. Documentation | Synopsis, modules, viva questions | `docs/` |
