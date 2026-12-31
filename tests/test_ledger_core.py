import sys, os, uuid
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jwt as pyjwt
import pytest
from app import app
import ledger_core as core

client = app.test_client()

def make_user(balance=1000):
    email = f"core_{uuid.uuid4().hex[:8]}@example.com"
    assert client.post("/register", json={"name":"T","email":email,"password":"test1234"}).status_code == 201
    token = client.post("/login", json={"email":email,"password":"test1234"}).get_json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    account_id = client.post("/accounts", json={"name":"Cash","type":"cash","balance":balance}, headers=h).get_json()["account"]["id"]
    user_id = pyjwt.decode(token, options={"verify_signature": False})["id"]
    return h, user_id, account_id

def test_core_reads_and_isolation():
    h1, uid1, acc1 = make_user()
    h2, uid2, acc2 = make_user()
    assert core.list_accounts(uid1)[0]["balance"] == "1000.00"
    assert core.get_balance(uid1, acc1)["balance"] == "1000.00"
    assert core.get_balance(uid2, acc1) == {"error": "Account not found"}
    assert core.list_transactions(uid1, 999) == []  # limit clamped, no crash

@pytest.mark.parametrize("type_,amount,category", [
    ("gift", "10", "food"), ("expense", "abc", "food"),
    ("expense", "-5", "food"), ("expense", "0", "food"),
    ("expense", "10", "  "), ("expense", "10", ""),
    ("expense", "100001", "food"),
])
def test_core_propose_validation(type_, amount, category):
    assert "error" in core.propose_transaction(999999999, 1, type_, amount, category)

def test_core_propose_description_too_long():
    r = core.propose_transaction(999999999, 1, "expense", "10", "food", "x" * 201)
    assert r == {"error": "description too long, max 200"}

def test_core_propose_pending_balance_unchanged_and_audit():
    h1, uid1, acc1 = make_user()
    h2, uid2, acc2 = make_user()
    # cannot propose into another user's account
    assert core.propose_transaction(uid2, acc1, "expense", "10", "food") == {"error": "Account not found"}
    r = core.propose_transaction(uid1, acc1, "expense", 30, "auto", "core test")
    assert r["status"] == "pending"
    assert core.get_balance(uid1, acc1)["balance"] == "1000.00"
    pending = client.get("/pending", headers=h1).get_json()["pending"]
    assert [p["id"] for p in pending] == [r["pending_id"]]
    audit = client.get("/audit", headers=h1).get_json()["audit"]
    assert [(a["actor"], a["action"], a["pending_id"]) for a in audit] == [("agent", "propose", r["pending_id"])]
