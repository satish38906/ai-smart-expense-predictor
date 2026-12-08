# Viva Questions and Model Answers

## Project and design

**1. What problem does your project solve?**
It removes the manual effort of categorising expenses, forecasts next month's spending from the user's own history, and turns the data into specific saving advice instead of just storing transactions.

**2. Explain the architecture.**
A React single-page app calls a Flask REST API over HTTPS using a JWT. The API validates input, enforces per-user data access, uses PostgreSQL for storage and calls the separate `ai_model` package for ML. The frontend, backend, ML code and database scripts live in separate folders.

**3. Why separate the `ai_model` package from Flask?**
So the ML logic has no web or database dependency: it can be unit-tested alone, reused (e.g. from a notebook) and replaced without touching the API.

**4. Why PostgreSQL rather than MongoDB?**
The data is relational (users -> expenses -> categories) and needs integrity guarantees: foreign keys, CHECK constraints (amount > 0), unique indexes and transactions.

**5. Why a REST API and a separate frontend?**
It lets the frontend (Vercel) and backend (Render) be deployed and scaled independently and allows other clients (e.g. a mobile app) to reuse the same API.

## Security

**6. How does authentication work?**
At login the server verifies the password hash and returns a signed JWT containing the user id and expiry. The client sends it as `Authorization: Bearer`. The `require_auth` decorator verifies signature and expiry and loads the user before each protected route.

**7. How are passwords stored?**
Never in plain text: Werkzeug's `generate_password_hash` (a salted scrypt hash). Login uses `check_password_hash`.

**8. How do you stop one user reading another's data?**
The user id comes only from the verified token, never from the request body, and every SQL query includes `user_id = %s`. Tests confirm that another user receives 404/403 for update, delete and category misuse and sees empty lists.

**9. What is SQL injection and how is it prevented?**
Injecting SQL through input. All queries use parameter placeholders (`%s`), so values are never concatenated into SQL.

**10. Where are secrets kept?**
In environment variables (`DATABASE_URL`, `JWT_SECRET_KEY`); `.env` is git-ignored and the app refuses to start without them.

**11. What is CORS and how is it configured?**
Browsers block cross-origin calls unless the server allows the origin. The API echoes `Access-Control-Allow-Origin` only for origins listed in `CORS_ORIGINS`.

## AI / ML

**12. How does the expense categoriser work?**
TF-IDF turns the description into character n-gram features; Logistic Regression outputs probabilities per category. The best category is used unless confidence is under 0.30, in which case it falls back to "Other".

**13. Why character n-grams instead of words?**
They handle spelling variants and unseen brand names, and expense descriptions are short.

**14. How does the model improve over time?**
Expenses the user selected or corrected are added to the training data with a weight of 3 on the next prediction. Unconfirmed AI guesses are excluded to avoid self-reinforcing errors.

**15. Which models predict monthly expenses and how is one chosen?**
Moving average, Linear Regression and Random Forest. A walk-forward backtest predicts each past month using only earlier data; the model with the smallest mean absolute error is selected.

**16. Why walk-forward validation rather than a random train/test split?**
Time series have order; a random split would let the model train on the future. Walk-forward respects time.

**17. What is MAE and why use it?**
Mean absolute error is the average size of the prediction error in rupees, easy for users to interpret.

**18. What if there is little data?**
Under 4 months only a moving average is used; with no complete month a run-rate projection is shown. Confidence is labelled "low" and the interface says so. Predictions improve with history.

**19. Why did you add a Random Forest if it cannot extrapolate trends?**
It captures non-linear patterns on lag features when enough history exists (6+ months); the backtest decides whether it beats the simpler models for that user.

**20. How are unusual expenses detected?**
Per category, a modified z-score based on median and MAD (robust to outliers) above 3.5, or the IQR rule for sparse categories.

**21. How are saving suggestions produced?**
Rule-based logic over computed features: savings rate vs goal, category share thresholds, budget overruns, month-over-month spikes, recurring subscriptions and forecast vs income. Rules are explainable, which matters for financial advice.

**22. Is the recommender "AI"?**
It is an expert system driven by ML outputs (forecast, anomalies, categorisation). The categoriser and forecaster are trained models; the recommender is deliberately transparent rather than a black box.

**23. What are the limitations of the AI?**
Small bootstrap corpus for categorisation; forecasts depend on regular tracking; monthly granularity only; no external factors (festivals, salary changes) are modelled.

## Database

**24. Explain the schema relations.**
`users` 1-N `expenses`, `income`, `budgets`, `predictions`, `savings_suggestions`, and custom `categories`; `categories` 1-N `expenses` and `budgets`. Foreign keys with cascades keep data consistent.

**25. How are default and custom categories stored?**
In one table: `user_id IS NULL` marks a shared default; otherwise it belongs to a user. A unique index on `(COALESCE(user_id,0), LOWER(name))` prevents duplicates.

**26. Why are there indexes?**
`(user_id, expense_date)` speeds the per-user date-range queries used by every dashboard and report.

**27. What does `ON DELETE RESTRICT` on expenses.category_id do?**
Prevents deleting a category that expenses still use; the API returns a clear 409 message.

## Frontend and deployment

**28. How does the frontend handle errors and loading?**
A `useAsync` hook exposes loading/error state; pages show spinners and alerts. API errors carry per-field messages that forms display, and a 401 logs the user out.

**29. How is form validation done?**
Twice: in React for immediate feedback and in Flask for security, since client checks can be bypassed.

**30. How is the app deployed?**
Neon hosts PostgreSQL, Render runs the Flask API with gunicorn (`render.yaml`), and Vercel serves the built React app with `VITE_API_URL` pointing to the API. Steps are in `docs/DEPLOYMENT.md`.

**31. Why does the first request on Render's free plan take long?**
Free services sleep when idle and need a cold start.

**32. How did you test the system?**
pytest unit tests for the ML module and API tests for auth, validation, user isolation, CRUD and AI endpoints, plus manual browser testing.

**33. What future work do you propose?**
Bank/UPI statement import, per-category forecasts, receipt OCR, budget alert emails, recurring-transaction automation.
