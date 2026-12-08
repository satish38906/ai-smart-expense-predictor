# Module Descriptions and Technology Explanation

## A. Modules

1. **User registration and login** - Validates name, email and password strength; stores a salted scrypt hash (Werkzeug); login returns a signed JWT (24 h by default). The React app keeps the token in `localStorage`, attaches it to each request and logs the user out on any 401.
2. **Dashboard** - One API call (`/dashboard`) returns total income, expenses, balance, this month's budget usage, expense distribution (doughnut chart), six-month spending (bar chart), next-month prediction, recent transactions and top suggestions.
3. **Income management** - Add, edit, delete and paginate income entries (salary, freelance...) with source, amount, date and notes.
4. **Expense management** - Full CRUD with search, category/date filters and pagination. Leaving the category on "Auto-detect" triggers the AI. Rows show an *AI* or *corrected* badge.
5. **Expense categories** - Seven default categories (Food, Travel, Shopping, Bills, Healthcare, Entertainment, Other) plus user-defined ones. Default categories cannot be edited; a category in use cannot be deleted.
6. **Monthly budget management** - An overall budget and per-category budgets per month; progress bars turn amber at 80% and red when exceeded. Saving again for the same month/category updates (upsert).
7. **AI expense prediction** - See section B.2.
8. **AI saving recommendations** - See section B.4.
9. **Expense analytics and reports** - Category breakdown, trend line, income vs expense, habits, anomalies; CSV export of expenses/income; print-friendly layout.
10. **User profile and settings** - Edit name, currency, savings-goal percentage; change password; log out.

## B. AI / ML components

### B.1 Smart expense categorisation (`ai_model/categorizer.py`)
- **Features:** TF-IDF on *character* n-grams (2-4, word-boundary aware). Character n-grams tolerate typos and unseen merchant names ("swiggi", "dominoes").
- **Model:** multinomial Logistic Regression producing class probabilities.
- **Training data:** a bootstrap phrase list per category (`train_data.py`) so a new user gets sensible results, plus the user's own *confirmed* rows (manual choice or manual correction) with weight 3, so the model adapts to personal vocabulary ("Ramesh Stores" -> Healthcare after a few corrections). AI-assigned rows that were never confirmed are *not* fed back, which prevents the model reinforcing its own mistakes.
- **Fallback:** if the top probability is below 0.30 the expense goes to "Other".
- **Limitation:** the bootstrap corpus is small and India-centric; accuracy on unusual text depends on user corrections.

### B.2 Monthly expense prediction (`ai_model/predictor.py`)
1. Monthly totals of *complete* months are built with Pandas; months without spending inside the range count as 0.
2. Candidate models: Moving Average (last 3 months), Linear Regression on the month index, Random Forest on `[lag-1, lag-2, month index]`.
3. **Walk-forward backtest:** for every month from the 4th onward each candidate predicts that month using only earlier months. The lowest mean absolute error (MAE) wins; ties prefer the simpler model. This is the "compare actual and predicted" chart.
4. The winner forecasts recursively up to next calendar month. Predictions are clamped to `[0, 2 x historical maximum]`.
5. **Confidence:** MAE / mean actual < 15% -> high, < 30% -> medium, otherwise low.
6. With fewer than 4 months the system uses a moving average; with no complete month it projects the current month's pace ("run rate") and says so.
- Predictions are stored in `predictions`; once the month ends they are compared with real spending.

### B.3 Spending pattern analysis (`ai_model/analyzer.py`)
- Category totals and shares (high-spending categories), month-over-month change, average daily spend, weekend share, busiest weekday, largest expense.
- **Unusual expenses:** per category with at least 5 rows, a *modified z-score* `0.6745 x (x - median) / MAD` above 3.5 is flagged (robust to the very outliers being detected). Categories with little data use a global IQR fence `Q3 + 1.5 x IQR`.

### B.4 Saving recommendations (`ai_model/recommender.py`)
Uses the last three complete months. Computes average income, expense, savings rate and the target (`goal% x income`). Rules then emit ranked suggestions: savings-gap closing plan, trim discretionary categories above share thresholds (Shopping 15%, Entertainment 10%, Food 30%, Travel 15%) with the rupee saving of a 15% reduction, budget overruns, categories that jumped more than 25% month over month, recurring entertainment subscriptions (yearly cost), unusual non-essential expenses, and a warning when the forecast approaches income. The rules are transparent and explainable, which suits financial advice; the ML outputs (forecast, anomalies, categories) feed them.

## C. Technology explanation

| Technology | Why it was chosen |
|------------|------------------|
| React 18 + Vite | Component model suits dashboards and forms; Vite gives fast dev server and small production builds |
| Bootstrap 5 | Responsive grid and accessible form/table styles with little custom CSS |
| Chart.js / react-chartjs-2 | Lightweight canvas charts: doughnut, bar, line |
| React Router | Client-side routing with protected routes |
| Flask | Small, explicit REST framework; easy to read for an academic project |
| PyJWT | Standards-based (RFC 7519) stateless authentication |
| Werkzeug security | Salted password hashing |
| psycopg2 | Direct, parameterised PostgreSQL access |
| PostgreSQL | Relational integrity (foreign keys, CHECK, unique indexes), ACID transactions |
| Pandas / NumPy | Time aggregation and numeric work |
| Scikit-learn | Linear Regression, Random Forest, TF-IDF, Logistic Regression |
| gunicorn | Production WSGI server on Render |
| Vercel / Render / Neon | Free-tier hosting for static frontend, Python API and serverless Postgres |
| pytest | Automated tests for ML and API |
