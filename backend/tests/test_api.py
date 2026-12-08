from datetime import date

import db
from ai_model.predictor import add_months, month_start
from conftest import register


def _day(months_ago, day=5):
    return add_months(month_start(date.today()), -months_ago).replace(day=day).isoformat()


def _cat_id(client, auth, name):
    cats = client.get("/api/categories", headers=auth).get_json()
    return next(c["id"] for c in cats if c["name"] == name)


# ---------------- auth ----------------
def test_register_login_and_validation(client):
    bad = client.post("/api/auth/register", json={"name": "A", "email": "nope", "password": "short"})
    assert bad.status_code == 400
    assert set(bad.get_json()["details"]) == {"name", "email", "password"}

    register(client)
    dup = client.post("/api/auth/register", json={"name": "Alice", "email": "ALICE@example.com", "password": "Secret123"})
    assert dup.status_code == 409

    ok = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Secret123"})
    assert ok.status_code == 200 and "token" in ok.get_json()
    assert "password_hash" not in ok.get_json()["user"]
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong"}).status_code == 401


def test_database_connection_failure_returns_service_unavailable(client, monkeypatch):
    def fail_connect():
        raise db.DatabaseUnavailable("PostgreSQL connection failed")

    monkeypatch.setattr(db, "_connect", fail_connect)
    response = client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "Secret123"},
    )

    assert response.status_code == 503
    assert response.get_json()["error"].startswith("The database is temporarily unavailable")


def test_database_query_connection_failure_returns_service_unavailable(client, monkeypatch):
    import psycopg2

    class BrokenCursor:
        def execute(self, *args):
            self.statement = args
            raise psycopg2.OperationalError("connection lost")

        def close(self):
            pass

    class BrokenConnection:
        closed = 0

        def cursor(self):
            return BrokenCursor()

        def rollback(self):
            pass

        def close(self):
            self.closed = 1

    monkeypatch.setattr(db, "_is_sqlite", lambda: False)
    monkeypatch.setattr(db, "_connect", BrokenConnection)
    response = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Secret123"},
    )

    assert response.status_code == 503
    assert response.get_json()["error"].startswith("The database is temporarily unavailable")


def test_postgresql_connection_is_returned_to_pool(monkeypatch):
    class Cursor:
        rowcount = 1

        def execute(self, *args):
            self.statement = args

        def fetchone(self):
            return {"ok": 1}

        def close(self):
            pass

    class Connection:
        closed = 0

        def cursor(self):
            return Cursor()

        def commit(self):
            pass

        def rollback(self):
            pass

    class Pool:
        def __init__(self):
            self.connection = Connection()
            self.returned = []

        def getconn(self):
            return self.connection

        def putconn(self, connection, close=False):
            self.returned.append((connection, close))

    pool = Pool()
    monkeypatch.setattr(db, "_is_sqlite", lambda: False)
    monkeypatch.setattr(db, "_pool", pool)

    result = db.one("SELECT 1 AS ok")

    assert result == {"ok": 1}
    assert pool.returned == [(pool.connection, False)]


def test_protected_routes_require_valid_token(client):
    for path in ("/api/expenses", "/api/income", "/api/dashboard", "/api/profile", "/api/budgets"):
        assert client.get(path).status_code == 401
    assert client.get("/api/expenses", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_profile_update_and_password_change(client, auth):
    assert client.put("/api/profile", json={"name": "A", "currency": "XXX"}, headers=auth).status_code == 400
    res = client.put("/api/profile", json={"name": "Alice B", "currency": "USD", "savings_goal_percent": 30}, headers=auth)
    assert res.status_code == 200 and res.get_json()["currency"] == "USD"
    bad = client.put("/api/profile/password", json={"current_password": "nope", "new_password": "NewSecret1"}, headers=auth)
    assert bad.status_code == 400
    ok = client.put("/api/profile/password", json={"current_password": "Secret123", "new_password": "NewSecret1"}, headers=auth)
    assert ok.status_code == 200
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "NewSecret1"}).status_code == 200


# ---------------- expenses ----------------
def test_expense_crud_with_ai_category_and_correction(client, auth):
    bad = client.post("/api/expenses", json={"description": "x", "amount": -5, "expense_date": "2999-01-01"}, headers=auth)
    assert bad.status_code == 400
    assert {"description", "amount", "expense_date"} <= set(bad.get_json()["details"])

    res = client.post("/api/expenses", json={"description": "Swiggy dinner order", "amount": 450.5,
                                              "expense_date": _day(0, 1)}, headers=auth)
    assert res.status_code == 201
    exp = res.get_json()
    assert exp["category"] == "Food" and exp["category_source"] == "ai"

    travel = _cat_id(client, auth, "Travel")
    upd = client.put(f"/api/expenses/{exp['id']}", json={"description": "Swiggy dinner order", "amount": 500,
                     "expense_date": _day(0, 1), "category_id": travel}, headers=auth)
    assert upd.status_code == 200
    body = upd.get_json()
    assert body["category"] == "Travel" and body["category_source"] == "corrected" and body["ai_category"] == "Food"

    listing = client.get("/api/expenses?q=swiggy", headers=auth).get_json()
    assert listing["total"] == 1 and listing["total_amount"] == 500

    assert client.delete(f"/api/expenses/{exp['id']}", headers=auth).status_code == 200
    assert client.delete(f"/api/expenses/{exp['id']}", headers=auth).status_code == 404


def test_manual_correction_teaches_the_model(client, auth):
    health = _cat_id(client, auth, "Healthcare")
    for i in range(3):
        client.post("/api/expenses", json={"description": "Ramesh Stores", "amount": 100 + i,
                    "expense_date": _day(0, 1), "category_id": health}, headers=auth)
    guess = client.post("/api/expenses/categorize", json={"description": "Ramesh Stores"}, headers=auth).get_json()
    assert guess["category"] == "Healthcare"


def test_users_cannot_access_each_others_data(client, auth):
    other = register(client, email="bob@example.com", name="Bob")
    exp = client.post("/api/expenses", json={"description": "Netflix subscription", "amount": 199,
                      "expense_date": _day(0, 1)}, headers=auth).get_json()
    inc = client.post("/api/income", json={"source": "Salary", "amount": 50000, "income_date": _day(0, 1)}, headers=auth).get_json()
    cat = client.post("/api/categories", json={"name": "Pets"}, headers=auth).get_json()
    bud = client.put("/api/budgets", json={"amount": 5000}, headers=auth).get_json()

    body = {"description": "hack", "amount": 1, "expense_date": _day(0, 1)}
    assert client.put(f"/api/expenses/{exp['id']}", json=body, headers=other).status_code == 404
    assert client.delete(f"/api/expenses/{exp['id']}", headers=other).status_code == 404
    assert client.put(f"/api/income/{inc['id']}", json={"source": "x1", "amount": 1, "income_date": _day(0, 1)}, headers=other).status_code == 404
    assert client.delete(f"/api/income/{inc['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/budgets/{bud['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/categories/{cat['id']}", headers=other).status_code == 403
    # cannot attach another user's category to own expense
    assert client.post("/api/expenses", json={**body, "category_id": cat["id"]}, headers=other).status_code == 400

    assert client.get("/api/expenses", headers=other).get_json()["total"] == 0
    assert client.get("/api/income", headers=other).get_json()["total"] == 0
    assert all(c["name"] != "Pets" for c in client.get("/api/categories", headers=other).get_json())
    assert client.get("/api/dashboard", headers=other).get_json()["totals"]["expenses"] == 0


# ---------------- categories / income / budgets ----------------
def test_category_rules(client, auth):
    assert client.post("/api/categories", json={"name": "food"}, headers=auth).status_code == 409
    cat = client.post("/api/categories", json={"name": "Pets"}, headers=auth).get_json()
    assert client.put(f"/api/categories/{cat['id']}", json={"name": "Pet care"}, headers=auth).get_json()["name"] == "Pet care"
    food = _cat_id(client, auth, "Food")
    assert client.delete(f"/api/categories/{food}", headers=auth).status_code == 403
    client.post("/api/expenses", json={"description": "Dog food", "amount": 300, "expense_date": _day(0, 1),
                "category_id": cat["id"]}, headers=auth)
    assert client.delete(f"/api/categories/{cat['id']}", headers=auth).status_code == 409


def test_income_crud(client, auth):
    assert client.post("/api/income", json={"source": "S", "amount": 0, "income_date": "bad"}, headers=auth).status_code == 400
    inc = client.post("/api/income", json={"source": "Salary", "amount": 60000, "income_date": _day(0, 1)}, headers=auth).get_json()
    upd = client.put(f"/api/income/{inc['id']}", json={"source": "Salary", "amount": 65000, "income_date": _day(0, 1), "notes": "raise"}, headers=auth)
    assert upd.get_json()["amount"] == 65000
    assert client.get("/api/income", headers=auth).get_json()["total_amount"] == 65000
    assert client.delete(f"/api/income/{inc['id']}", headers=auth).status_code == 200


def test_budget_upsert_and_status(client, auth):
    food = _cat_id(client, auth, "Food")
    client.post("/api/expenses", json={"description": "Lunch", "amount": 700, "expense_date": _day(0, 1), "category_id": food}, headers=auth)
    month = _day(0, 1)[:7]
    b1 = client.put("/api/budgets", json={"month": month, "category_id": food, "amount": 500}, headers=auth).get_json()
    assert b1["spent"] == 700 and b1["percent"] == 140
    b2 = client.put("/api/budgets", json={"month": month, "category_id": food, "amount": 1000}, headers=auth).get_json()
    assert b2["id"] == b1["id"] and b2["percent"] == 70
    client.put("/api/budgets", json={"month": month, "amount": 3000}, headers=auth)
    data = client.get(f"/api/budgets?month={month}", headers=auth).get_json()
    assert data["overall"]["amount"] == 3000 and len(data["categories"]) == 1
    assert client.put("/api/budgets", json={"amount": -1}, headers=auth).status_code == 400
    assert client.delete(f"/api/budgets/{b1['id']}", headers=auth).status_code == 200


# ---------------- AI endpoints ----------------
def _seed_history(client, auth, months=8):
    cats = {n: _cat_id(client, auth, n) for n in ("Food", "Bills", "Shopping", "Entertainment")}
    for ago in range(months, 0, -1):
        base = 1000 + (months - ago) * 150
        for name, amount in (("Food", base * 0.4), ("Bills", 3000), ("Shopping", base * 0.5), ("Entertainment", 400)):
            res = client.post("/api/expenses", json={"description": f"{name} item", "amount": round(amount, 2),
                              "expense_date": _day(ago, 5), "category_id": cats[name]}, headers=auth)
            assert res.status_code == 201
        client.post("/api/income", json={"source": "Salary", "amount": 20000, "income_date": _day(ago, 1)}, headers=auth)


def test_prediction_uses_real_history(client, auth):
    empty = client.post("/api/predictions/generate", headers=auth).get_json()
    assert empty["ready"] is False

    _seed_history(client, auth, months=8)
    res = client.post("/api/predictions/generate", headers=auth)
    data = res.get_json()
    assert res.status_code == 200 and data["ready"]
    assert data["history_months"] == 8 and len(data["backtest"]) == 5
    assert data["next_month"]["amount"] > 3000
    assert data["saved_comparison"], "predictions should be stored"
    again = client.post("/api/predictions/generate", headers=auth).get_json()
    assert len(again["saved_comparison"]) == len(data["saved_comparison"])  # upsert, not duplicate


def test_analytics_suggestions_dashboard_and_export(client, auth):
    _seed_history(client, auth, months=8)

    analytics = client.get("/api/analytics?months=6", headers=auth).get_json()
    assert analytics["ready"] and len(analytics["monthly"]) == 6
    assert analytics["top_category"]["category"] in ("Bills", "Shopping", "Food")
    assert len(analytics["income_vs_expense"]) == 6

    sug = client.get("/api/suggestions", headers=auth).get_json()
    assert sug["suggestions"] and sug["summary"]["average_monthly_income"] > 0
    regen = client.post("/api/suggestions/generate", headers=auth).get_json()
    assert len(regen["suggestions"]) == len(sug["suggestions"])

    dash = client.get("/api/dashboard", headers=auth).get_json()
    assert dash["totals"]["income"] == 160000
    assert dash["totals"]["balance"] == dash["totals"]["income"] - dash["totals"]["expenses"]
    assert len(dash["monthly"]) == 6 and dash["distribution"] and dash["recent"]
    assert dash["prediction"]["ready"] if "ready" in dash["prediction"] else dash["prediction"]

    csv_res = client.get("/api/reports/export?type=expenses", headers=auth)
    assert csv_res.status_code == 200 and csv_res.mimetype == "text/csv"
    lines = csv_res.get_data(as_text=True).strip().splitlines()
    assert lines[0].startswith("Date,Description") and len(lines) == 1 + 8 * 4
    assert client.get("/api/reports/export?type=bad", headers=auth).status_code == 400


def test_health_cors_and_404(client):
    assert client.get("/api/health").get_json() == {"status": "ok"}
    res = client.options("/api/expenses", headers={"Origin": "http://localhost:5173"})
    assert res.status_code in (200, 204)
    assert res.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    evil = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "Access-Control-Allow-Origin" not in evil.headers
    assert client.get("/api/nothing").status_code == 404


def test_health_reports_missing_database_tables(client):
    db.execute("DROP TABLE predictions")

    response = client.get("/api/health")

    assert response.status_code == 503
    assert "schema is incomplete" in response.get_json()["error"]
