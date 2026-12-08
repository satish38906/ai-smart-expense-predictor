# AI Smart Expense Predictor

**Intelligent Personal Finance Management and Expense Forecasting System** - MCA 1st Semester project.

A full-stack web application where users record income and expenses, set budgets, and get
machine-learning powered category detection, monthly expense forecasts, spending-pattern
analysis and personalised saving advice.

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + Vite, Bootstrap 5, Chart.js (react-chartjs-2) |
| Backend | Python, Flask REST API, JWT authentication (PyJWT) |
| AI / ML | Pandas, NumPy, Scikit-learn (Linear Regression, Random Forest, Logistic Regression + TF-IDF) |
| Database | PostgreSQL (Neon in production) |
| Deployment | Vercel (frontend), Render (backend), Neon (database) |

## Features

- Registration / login with hashed passwords and JWT sessions; every record is scoped to its owner
- Income and expense management (add, edit, delete, search, filter, paginate)
- **Smart categorisation** - expenses without a category are classified automatically; manual corrections are stored and used to retrain the model per user
- Custom categories, monthly overall and per-category budgets with progress bars
- **Monthly expense prediction** - compares three models on your own history (walk-forward backtest) and uses the best; actual-vs-predicted charts
- **Spending pattern analysis** - category shares, month-over-month change, weekday habits, unusual-expense detection
- **AI saving recommendations** - savings-gap calculation from your income and goal, categories to trim, budget overruns, recurring charges, forecast warnings
- Dashboard, analytics page, CSV export and printable report
- Validation on every form (client **and** server), loading states, error handling

## Project structure

```
ai-smart-expense-predictor/
├── frontend/        React + Vite app (pages, components, API client)
├── backend/         Flask API (routes, auth, db layer, tests)
├── ai_model/        ML code: categorizer, predictor, analyzer, recommender (+ tests)
├── database/        schema.sql (PostgreSQL)
├── docs/            synopsis, architecture, modules, deployment, viva questions
├── render.yaml      Render blueprint for the backend
├── requirements.txt points to backend/requirements.txt
└── .env.example     all environment variables
```

## Run locally

Prerequisites: Python 3.11+, Node.js 18+, a PostgreSQL database (local install or a free Neon project).

### 1. Database and backend

```bash
cd ai-smart-expense-predictor
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cp backend/.env.example backend/.env                   # then paste your Neon URL and set a secret
#   DATABASE_URL=postgresql://user:password@localhost:5432/expense_predictor
#   JWT_SECRET_KEY=<python -c "import secrets; print(secrets.token_hex(32))">
#   CORS_ORIGINS=http://localhost:5173

python backend/init_db.py                              # creates tables + default categories
python backend/app.py                                  # API on http://localhost:5000
```

(Alternatively create the tables yourself with `psql "$DATABASE_URL" -f database/schema.sql`.)

### 2. Frontend

```bash
cd frontend
cp .env.example .env.local        # VITE_API_URL=http://localhost:5000
npm install
npm run dev                       # http://localhost:5173
```

Register an account and start adding income and expenses. The AI features need real history:
forecasting becomes accurate after about 4-6 months of data (it works with less, with lower
confidence), and categorisation works from the first expense.

### 3. Tests

```bash
python -m pytest ai_model/tests backend/tests -q
```

The API tests run the real Flask app against SQLite so they need no database server
(`db.py` supports SQLite for testing only; the application itself targets PostgreSQL).
Covered: authentication, validation, per-user data isolation, CRUD for every resource,
categorisation + correction learning, prediction, analytics, suggestions, dashboard, CSV export, CORS.

## Environment variables

| Variable | Where | Purpose |
|----------|-------|---------|
| `DATABASE_URL` | backend | PostgreSQL connection string (Neon: keep `?sslmode=require`) |
| `JWT_SECRET_KEY` | backend | Signing key, at least 16 characters |
| `JWT_EXPIRES_HOURS` | backend | Token lifetime (default 24) |
| `CORS_ORIGINS` | backend | Comma-separated allowed frontend origins |
| `VITE_API_URL` | frontend | Base URL of the API |

No credentials are stored in the code. The backend refuses to start if `DATABASE_URL` or
`JWT_SECRET_KEY` is missing.

## Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for step-by-step Neon -> Render -> Vercel instructions.

## Documentation

- [docs/PROJECT_SYNOPSIS.md](docs/PROJECT_SYNOPSIS.md) - synopsis and abstract
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - architecture, folder structure, database schema, API design, roadmap
- [docs/MODULES_AND_TECHNOLOGY.md](docs/MODULES_AND_TECHNOLOGY.md) - module descriptions, AI methods, technology explanation
- [docs/VIVA_QUESTIONS.md](docs/VIVA_QUESTIONS.md) - viva questions with answers
