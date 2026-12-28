import os
import psycopg
from dotenv import load_dotenv
from fastmcp import FastMCP

load_dotenv()
USER_ID = int(os.environ["LEDGERFLOW_USER_ID"])  # set by owner, agent cannot change it

def get_connection():
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url)
    return psycopg.connect(dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT"))

mcp = FastMCP("LedgerFlow")

@mcp.tool()
def list_accounts() -> list[dict]:
    """List my accounts with balances. Read-only."""
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,name,type,balance FROM accounts WHERE user_id=%s ORDER BY id", (USER_ID,))
        return [{"id":r[0],"name":r[1],"type":r[2],"balance":str(r[3])} for r in cur.fetchall()]

@mcp.tool()
def get_balance(account_id: int) -> dict:
    """Get balance of one of my accounts. Read-only."""
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,name,balance FROM accounts WHERE id=%s AND user_id=%s", (account_id, USER_ID))
        r = cur.fetchone()
        return {"id":r[0],"name":r[1],"balance":str(r[2])} if r else {"error":"Account not found"}

@mcp.tool()
def list_transactions(limit: int = 10) -> list[dict]:
    """List my recent transactions, max 50. Read-only."""
    limit = max(1, min(limit, 50))
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id,account_id,type,amount,category,description,created_at
                       FROM transactions WHERE user_id=%s ORDER BY id DESC LIMIT %s""", (USER_ID, limit))
        return [{"id":r[0],"account_id":r[1],"type":r[2],"amount":str(r[3]),
                 "category":r[4],"description":r[5],"created_at":str(r[6])} for r in cur.fetchall()]


@mcp.tool()
def propose_transaction(account_id: int, type: str, amount: str, category: str, description: str = "") -> dict:
    """Propose a transaction for human approval. Does NOT move money or change balance."""
    from decimal import Decimal, InvalidOperation
    if type not in ("income", "expense"):
        return {"error": "type must be income or expense"}
    try:
        amt = Decimal(amount)
    except InvalidOperation:
        return {"error": "amount must be a number"}
    if amt <= 0:
        return {"error": "amount must be greater than 0"}
    if not category.strip():
        return {"error": "category required"}
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM accounts WHERE id=%s AND user_id=%s", (account_id, USER_ID))
        if not cur.fetchone():
            return {"error": "Account not found"}
        cur.execute("""INSERT INTO pending_transactions(user_id,account_id,type,amount,category,description)
                       VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (USER_ID, account_id, type, amt, category.strip(), description.strip() or None))
        pid = cur.fetchone()[0]
        cur.execute("INSERT INTO audit_log(user_id,actor,action,pending_id,details) VALUES (%s,'agent','propose',%s,%s)",
                    (USER_ID,pid,f"{type} {amt} {category.strip()}"))
        conn.commit()
    return {"pending_id": pid, "status": "pending", "message": "Awaiting human approval. Balance unchanged."}

if __name__ == "__main__":
    mcp.run()
