import os
from decimal import Decimal, InvalidOperation
import psycopg
from dotenv import load_dotenv

load_dotenv()

def get_connection():
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url)
    return psycopg.connect(dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT"))

def list_accounts(user_id):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,name,type,balance FROM accounts WHERE user_id=%s ORDER BY id", (user_id,))
        return [{"id":r[0],"name":r[1],"type":r[2],"balance":str(r[3])} for r in cur.fetchall()]

def get_balance(user_id, account_id):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,name,balance FROM accounts WHERE id=%s AND user_id=%s", (account_id, user_id))
        r = cur.fetchone()
        return {"id":r[0],"name":r[1],"balance":str(r[2])} if r else {"error":"Account not found"}

def list_transactions(user_id, limit=10):
    limit = max(1, min(int(limit), 50))
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id,account_id,type,amount,category,description,created_at
                       FROM transactions WHERE user_id=%s ORDER BY id DESC LIMIT %s""", (user_id, limit))
        return [{"id":r[0],"account_id":r[1],"type":r[2],"amount":str(r[3]),
                 "category":r[4],"description":r[5],"created_at":str(r[6])} for r in cur.fetchall()]

def propose_transaction(user_id, account_id, type, amount, category, description=""):
    if type not in ("income", "expense"):
        return {"error": "type must be income or expense"}
    try:
        amt = Decimal(str(amount))
    except InvalidOperation:
        return {"error": "amount must be a number"}
    if amt <= 0:
        return {"error": "amount must be greater than 0"}
    if amt > Decimal("100000"):
        return {"error": "amount too large, max 100000"}
    category = str(category).strip()
    if not category:
        return {"error": "category required"}
    description = str(description or "").strip()
    if len(description) > 200:
        return {"error": "description too long, max 200"}
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM accounts WHERE id=%s AND user_id=%s", (account_id, user_id))
        if not cur.fetchone():
            return {"error": "Account not found"}
        cur.execute("""INSERT INTO pending_transactions(user_id,account_id,type,amount,category,description)
                       VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (user_id, account_id, type, amt, category, description or None))
        pid = cur.fetchone()[0]
        cur.execute("INSERT INTO audit_log(user_id,actor,action,pending_id,details) VALUES (%s,'agent','propose',%s,%s)",
                    (user_id, pid, f"{type} {amt} {category}"))
        conn.commit()
    return {"pending_id": pid, "status": "pending", "message": "Awaiting human approval. Balance unchanged."}

def get_summary(user_id, days=30):
    days = max(1, min(int(days), 365))
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT type, COALESCE(SUM(amount),0) FROM transactions
                       WHERE user_id=%s AND created_at >= NOW() - (%s || ' days')::interval
                       GROUP BY type""", (user_id, days))
        totals = {r[0]: r[1] for r in cur.fetchall()}
        cur.execute("""SELECT category, type, SUM(amount), COUNT(*) FROM transactions
                       WHERE user_id=%s AND created_at >= NOW() - (%s || ' days')::interval
                       GROUP BY category, type ORDER BY SUM(amount) DESC""", (user_id, days))
        by_category = [{"category":r[0],"type":r[1],"total":str(r[2]),"count":r[3]} for r in cur.fetchall()]
    income = totals.get("income", Decimal("0")); expense = totals.get("expense", Decimal("0"))
    return {"days": days, "total_income": str(income), "total_expense": str(expense),
            "net": str(income-expense), "by_category": by_category}
