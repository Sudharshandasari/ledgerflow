from decimal import Decimal
import sys, os, uuid
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import app

client = app.test_client()

def make_user():
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/register", json={"name": "Test", "email": email, "password": "test1234"})
    assert r.status_code == 201, r.get_json()
    r = client.post("/login", json={"email": email, "password": "test1234"})
    assert r.status_code == 200, r.get_json()
    token = r.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}

def test_no_token_rejected():
    assert client.get("/accounts").status_code == 401
    assert client.get("/transactions").status_code == 401
    assert client.get("/reports/summary").status_code == 401

def test_full_flow_balance_and_report():
    headers = make_user()
    r = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 5000}, headers=headers)
    assert r.status_code == 201, r.get_json()
    account_id = r.get_json()["account"]["id"]

    r = client.post("/transactions", json={"account_id": account_id, "type": "expense", "amount": 500, "category": "food"}, headers=headers)
    assert r.status_code == 201
    assert r.get_json()["transaction"]["new_balance"] == "4500.00"

    r = client.post("/transactions", json={"account_id": account_id, "type": "income", "amount": 1000, "category": "salary"}, headers=headers)
    assert r.status_code == 201
    assert r.get_json()["transaction"]["new_balance"] == "5500.00"

    r = client.get("/reports/summary", headers=headers)
    data = r.get_json()
    assert data["total_income"] == "1000.00"
    assert data["total_expense"] == "500.00"
    assert data["net"] == "500.00"
    assert data["total_balance"] == "5500.00"

def test_isolation_and_overspend():
    h1 = make_user()
    h2 = make_user()
    r = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 100}, headers=h1)
    account_id = r.get_json()["account"]["id"]

    # other user cannot see or use account
    assert client.get("/accounts", headers=h2).get_json()["accounts"] == []
    r = client.post("/transactions", json={"account_id": account_id, "type": "expense", "amount": 10, "category": "hack"}, headers=h2)
    assert r.status_code == 404

    # overspend rejected
    r = client.post("/transactions", json={"account_id": account_id, "type": "expense", "amount": 9999, "category": "big"}, headers=h1)
    assert r.status_code == 400

def test_delete_transaction_reverses_balance():
    h1 = make_user()
    h2 = make_user()
    r = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 5000}, headers=h1)
    account_id = r.get_json()["account"]["id"]

    r = client.post("/transactions", json={"account_id": account_id, "type": "expense", "amount": 500, "category": "food"}, headers=h1)
    tx_id = r.get_json()["transaction"]["id"]
    assert r.get_json()["transaction"]["new_balance"] == "4500.00"

    # other user cannot delete it
    assert client.delete(f"/transactions/{tx_id}", headers=h2).status_code == 404
    # no token
    assert client.delete(f"/transactions/{tx_id}").status_code == 401

    # owner deletes expense, money comes back
    r = client.delete(f"/transactions/{tx_id}", headers=h1)
    assert r.status_code == 200, r.get_json()
    assert Decimal(r.get_json()["new_balance"]) == Decimal("5000")

    # deleting again is 404, report now empty
    assert client.delete(f"/transactions/{tx_id}", headers=h1).status_code == 404
    data = client.get("/reports/summary", headers=h1).get_json()
    assert Decimal(data["total_expense"]) == Decimal("0")
    assert Decimal(data["total_balance"]) == Decimal("5000")

def test_edit_transaction_adjusts_balance():
    h1 = make_user()
    h2 = make_user()
    r = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 5000}, headers=h1)
    account_id = r.get_json()["account"]["id"]

    r = client.post("/transactions", json={"account_id": account_id, "type": "expense", "amount": 500, "category": "food"}, headers=h1)
    tx_id = r.get_json()["transaction"]["id"]
    assert Decimal(r.get_json()["transaction"]["new_balance"]) == Decimal("4500")

    # other user cannot edit, no token rejected
    assert client.patch(f"/transactions/{tx_id}", json={"amount": 1}, headers=h2).status_code == 404
    assert client.patch(f"/transactions/{tx_id}", json={"amount": 1}).status_code == 401

    # expense 500 -> 800: balance 4500 + 500 - 800 = 4200
    r = client.patch(f"/transactions/{tx_id}", json={"amount": 800, "category": "groceries"}, headers=h1)
    assert r.status_code == 200, r.get_json()
    assert Decimal(r.get_json()["transaction"]["new_balance"]) == Decimal("4200")
    assert r.get_json()["transaction"]["category"] == "groceries"

    # edit beyond balance rejected, nothing changes
    r = client.patch(f"/transactions/{tx_id}", json={"amount": 99999}, headers=h1)
    assert r.status_code == 400

    # flip expense 800 -> income 800: 4200 + 800 + 800 = 5800
    r = client.patch(f"/transactions/{tx_id}", json={"type": "income"}, headers=h1)
    assert r.status_code == 200, r.get_json()
    assert Decimal(r.get_json()["transaction"]["new_balance"]) == Decimal("5800")

    # invalid values rejected
    assert client.patch(f"/transactions/{tx_id}", json={"amount": -5}, headers=h1).status_code == 400
    assert client.patch(f"/transactions/{tx_id}", json={"type": "gift"}, headers=h1).status_code == 400
    assert client.patch("/transactions/99999999", json={"amount": 1}, headers=h1).status_code == 404

def test_filter_and_pagination():
    headers = make_user()
    r = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 10000}, headers=headers)
    account_id = r.get_json()["account"]["id"]
    for amount, category in [(100, "food"), (200, "food"), (300, "travel")]:
        client.post("/transactions", json={"account_id": account_id, "type": "expense", "amount": amount, "category": category}, headers=headers)
    client.post("/transactions", json={"account_id": account_id, "type": "income", "amount": 1000, "category": "salary"}, headers=headers)

    data = client.get("/transactions?category=food", headers=headers).get_json()
    assert len(data["transactions"]) == 2
    assert data["total"] == 2

    data = client.get(f"/transactions?type=income&account_id={account_id}", headers=headers).get_json()
    assert len(data["transactions"]) == 1

    p1 = client.get("/transactions?limit=2&offset=0", headers=headers).get_json()
    p2 = client.get("/transactions?limit=2&offset=2", headers=headers).get_json()
    assert len(p1["transactions"]) == 2 and len(p2["transactions"]) == 2
    assert p1["total"] == 4
    assert {t["id"] for t in p1["transactions"]}.isdisjoint({t["id"] for t in p2["transactions"]})

    assert client.get("/transactions?limit=0", headers=headers).status_code == 400
    assert client.get("/transactions?limit=abc", headers=headers).status_code == 400
    assert client.get("/transactions?type=gift", headers=headers).status_code == 400

def test_report_date_filter():
    headers = make_user()
    r = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 5000}, headers=headers)
    account_id = r.get_json()["account"]["id"]
    client.post("/transactions", json={"account_id": account_id, "type": "expense", "amount": 500, "category": "food"}, headers=headers)
    client.post("/transactions", json={"account_id": account_id, "type": "income", "amount": 1000, "category": "salary"}, headers=headers)

    # wide range includes today
    data = client.get("/reports/summary?from=2000-01-01&to=2999-12-31", headers=headers).get_json()
    assert Decimal(data["total_income"]) == Decimal("1000")
    assert Decimal(data["total_expense"]) == Decimal("500")

    # old range excludes today, balance still current
    data = client.get("/reports/summary?from=2000-01-01&to=2000-12-31", headers=headers).get_json()
    assert Decimal(data["total_income"]) == Decimal("0")
    assert Decimal(data["total_expense"]) == Decimal("0")
    assert data["by_category"] == []
    assert Decimal(data["total_balance"]) == Decimal("5500")

    # bad input is client error
    assert client.get("/reports/summary?from=31-12-2026", headers=headers).status_code == 400
    assert client.get("/reports/summary?from=2026-12-31&to=2026-12-01", headers=headers).status_code == 400

def test_monthly_report():
    assert client.get("/reports/monthly").status_code == 401
    headers = make_user()
    assert client.get("/reports/monthly", headers=headers).get_json() == {"months": []}
    r = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 5000}, headers=headers)
    account_id = r.get_json()["account"]["id"]
    client.post("/transactions", json={"account_id": account_id, "type": "income", "amount": 1000, "category": "salary"}, headers=headers)
    client.post("/transactions", json={"account_id": account_id, "type": "expense", "amount": 200, "category": "food"}, headers=headers)
    data = client.get("/reports/monthly", headers=headers).get_json()
    assert len(data["months"]) == 1
    m = data["months"][0]
    assert m["income"] == "1000.00"
    assert m["expense"] == "200.00"
    assert m["net"] == "800.00"
    assert len(m["month"]) == 7  # YYYY-MM

def test_transfer_atomic():
    assert client.post("/transfers", json={}).status_code == 401
    h1 = make_user(); h2 = make_user()
    a = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 5000}, headers=h1).get_json()["account"]["id"]
    b = client.post("/accounts", json={"name": "Bank", "type": "bank", "balance": 1000}, headers=h1).get_json()["account"]["id"]
    other = client.post("/accounts", json={"name": "X", "type": "cash", "balance": 0}, headers=h2).get_json()["account"]["id"]

    r = client.post("/transfers", json={"from_account_id": a, "to_account_id": b, "amount": 1500}, headers=h1)
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["from_balance"] == "3500.00"
    assert r.get_json()["to_balance"] == "2500.00"

    # insufficient: balances must not change
    assert client.post("/transfers", json={"from_account_id": a, "to_account_id": b, "amount": 99999}, headers=h1).status_code == 400
    # same account
    assert client.post("/transfers", json={"from_account_id": a, "to_account_id": a, "amount": 100}, headers=h1).status_code == 400
    # other user's account
    assert client.post("/transfers", json={"from_account_id": a, "to_account_id": other, "amount": 100}, headers=h1).status_code in (400, 404)
    # zero / negative
    assert client.post("/transfers", json={"from_account_id": a, "to_account_id": b, "amount": 0}, headers=h1).status_code == 400

    data = client.get("/reports/summary", headers=h1).get_json()
    assert data["total_balance"] == "6000.00"

def test_budgets():
    assert client.get("/budgets").status_code == 401
    h = make_user()
    acc = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 10000}, headers=h).get_json()["account"]["id"]
    client.post("/transactions", json={"account_id": acc, "type": "expense", "amount": 500, "category": "food"}, headers=h)

    r = client.post("/budgets", json={"category": "food", "monthly_limit": 2000}, headers=h)
    assert r.status_code in (200, 201), r.get_json()
    # upsert: same category updates, not duplicates
    client.post("/budgets", json={"category": "food", "monthly_limit": 1000}, headers=h)
    assert client.post("/budgets", json={"category": "food", "monthly_limit": 0}, headers=h).status_code == 400

    data = client.get("/budgets", headers=h).get_json()["budgets"]
    assert len(data) == 1
    assert data[0]["category"] == "food"
    assert data[0]["monthly_limit"] == "1000.00"
    assert data[0]["spent"] == "500.00"
    assert data[0]["remaining"] == "500.00"
    assert data[0]["over_budget"] is False

def test_csv_export():
    assert client.get("/transactions/export.csv").status_code == 401
    h, other = make_user(), make_user()
    acc = client.post("/accounts", json={"name": "Cash", "type": "cash", "balance": 10000}, headers=h).get_json()["account"]["id"]
    client.post("/transactions", json={"account_id": acc, "type": "expense", "amount": 250, "category": "food", "description": "lunch, team"}, headers=h)

    r = client.get("/transactions/export.csv", headers=h)
    assert r.status_code == 200
    assert r.content_type.startswith("text/csv")
    assert "attachment" in r.headers["Content-Disposition"]
    text = r.get_data(as_text=True)
    assert text.splitlines()[0] == "id,account_id,type,amount,category,description,created_at"
    assert "expense,250.00,food" in text
    assert '"lunch, team"' in text  # csv module quotes commas
    assert "food" not in client.get("/transactions/export.csv", headers=other).get_data(as_text=True)

def test_pending_approval_flow():
    import jwt as pyjwt
    from app import get_connection
    h1 = make_user(); h2 = make_user()
    r = client.post("/accounts", json={"name":"Cash","type":"cash","balance":1000}, headers=h1)
    account_id = r.get_json()["account"]["id"]
    user_id = pyjwt.decode(h1["Authorization"].split()[1], options={"verify_signature": False})["id"]
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""INSERT INTO pending_transactions(user_id,account_id,type,amount,category)
                       VALUES (%s,%s,'expense',200,'food') RETURNING id""", (user_id, account_id))
        pid = cur.fetchone()[0]; conn.commit()
    # balance unchanged before approval, other user cannot approve
    assert client.get("/accounts", headers=h1).get_json()["accounts"][0]["balance"] == "1000.00"
    assert client.post(f"/pending/{pid}/approve", headers=h2).status_code == 404
    assert len(client.get("/pending", headers=h1).get_json()["pending"]) == 1
    r = client.post(f"/pending/{pid}/approve", headers=h1)
    assert r.status_code == 200 and r.get_json()["new_balance"] == "800.00"
    # double approve blocked
    assert client.post(f"/pending/{pid}/approve", headers=h1).status_code == 404

def test_pending_reject():
    import jwt as pyjwt
    from app import get_connection
    h1 = make_user()
    r = client.post("/accounts", json={"name":"Cash","type":"cash","balance":500}, headers=h1)
    account_id = r.get_json()["account"]["id"]
    user_id = pyjwt.decode(h1["Authorization"].split()[1], options={"verify_signature": False})["id"]
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""INSERT INTO pending_transactions(user_id,account_id,type,amount,category)
                       VALUES (%s,%s,'expense',100,'food') RETURNING id""", (user_id, account_id))
        pid = cur.fetchone()[0]; conn.commit()
    assert client.post(f"/pending/{pid}/reject", headers=h1).status_code == 200
    assert client.post(f"/pending/{pid}/approve", headers=h1).status_code == 404
    assert client.get("/accounts", headers=h1).get_json()["accounts"][0]["balance"] == "500.00"

def test_audit_log():
    import jwt as pyjwt
    from app import get_connection
    h1 = make_user(); h2 = make_user()
    r = client.post("/accounts", json={"name":"Cash","type":"cash","balance":500}, headers=h1)
    account_id = r.get_json()["account"]["id"]
    user_id = pyjwt.decode(h1["Authorization"].split()[1], options={"verify_signature": False})["id"]
    pids = []
    with get_connection() as conn, conn.cursor() as cur:
        for amt in (100, 50):
            cur.execute("""INSERT INTO pending_transactions(user_id,account_id,type,amount,category)
                           VALUES (%s,%s,'expense',%s,'food') RETURNING id""", (user_id, account_id, amt))
            pids.append(cur.fetchone()[0])
        conn.commit()
    assert client.post(f"/pending/{pids[0]}/approve", headers=h1).status_code == 200
    assert client.post(f"/pending/{pids[1]}/reject", headers=h1).status_code == 200
    audit = client.get("/audit", headers=h1).get_json()["audit"]
    assert [(a["actor"],a["action"],a["pending_id"]) for a in audit] == [
        ("human","reject",pids[1]), ("human","approve",pids[0])]
    assert client.get("/audit", headers=h2).get_json()["audit"] == []
    assert client.get("/audit").status_code == 401
