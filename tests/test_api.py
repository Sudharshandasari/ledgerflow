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
    assert r.get_json()["transaction"]["new_balance"] == "4500"

    r = client.post("/transactions", json={"account_id": account_id, "type": "income", "amount": 1000, "category": "salary"}, headers=headers)
    assert r.status_code == 201
    assert r.get_json()["transaction"]["new_balance"] == "5500"

    r = client.get("/reports/summary", headers=headers)
    data = r.get_json()
    assert data["total_income"] == "1000.00"
    assert data["total_expense"] == "500.00"
    assert data["net"] == "500.00"
    assert data["total_balance"] == "5500"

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
