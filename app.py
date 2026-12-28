from decimal import Decimal, InvalidOperation
import os, csv, io
import psycopg
from dotenv import load_dotenv
import jwt



from flask import Flask, request, Response
import bcrypt

load_dotenv()

secret_key = os.getenv("JWT_SECRET_KEY")
app = Flask(__name__)

def get_connection():
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url)
    return psycopg.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT")
    )



def init_db():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(42)")
            cur.execute(open("schema.sql").read())
        conn.commit()

init_db()

@app.route("/")

def hello():
    return "Welcome to Backend Application!"

@app.route("/register", methods=["POST"])

def register():
    data = request.get_json()

    if not data or not data.get("name") or not data.get("email") or not data.get("password"):
        return {"error": "Missing required fields"}, 400


    password_hash = bcrypt.hashpw(data["password"].encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    conn = None

    try:

        conn = get_connection()

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO users(name, email, password_hash) VALUES (%s, %s, %s)
            Returning id
            """, 
            (data["name"], data["email"], password_hash)
            )

        user_id = cursor.fetchone()[0]



        conn.commit()



        return {
            "message": "User registered successfully!",
            "user" : {
            "id": user_id,
            "name": data["name"],
            "email": data["email"]
            }
        }, 201
    
    except psycopg.errors.UniqueViolation:
        if conn:
            conn.rollback()
        return {
            "error": "Email already exists"
        }, 400

    except Exception as e:
        if conn:
            conn.rollback()

        print("Database Error:", e)

        return {
            "error": "An error occured while registering the user"
        }, 500

    finally:
        if conn:
            conn.close()


@app.route("/login", methods=["POST"])

def login():
    data = request.get_json()

    if not data or not all(k in data for k in ("email", "password")) or not data.get("email") or not data.get("password"):
        return {"error": "Missing required fields"}, 400

    conn = None
   
    try:

        conn = get_connection()

        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, email, password_hash FROM users WHERE email = %s
            """, (data["email"],)
            )

        user = cursor.fetchone()

        if not user:
            return {
                "error": "Invalid Credentials"
            }, 401

        if not bcrypt.checkpw(data["password"].encode("utf-8"), user[3].encode("utf-8")):
            return {
                "error": "Invalid Credentials"
            },401


        payload = {
            "id": user[0]
        }
        
        token = jwt.encode(
            payload,
            secret_key,
            algorithm="HS256"
        )
        return {
            "success": "User Logged in Successfully",
            "token": token
        }, 200



    except Exception as e:

        if conn:
            conn.rollback()
        print("Databse Error While Logging In:",e)

        return {
            "error": "An error occured while Logging in the user"
        }, 500


    finally:
        if conn:
            conn.close()

@app.route("/me", methods = ["GET"])
def me():
    conn = None

    try:

        auth_header = request.headers.get("Authorization")

        if not auth_header:
            return {"error": "Missing Authorization Header"}, 401

        parts = auth_header.split()
        if len(parts) != 2 or parts[0] != "Bearer":
            return {"error": "Invalid Authorization Header"}, 401

        token = parts[1]

        

        decoded = jwt.decode(
            token,
            secret_key,
            algorithms=["HS256"]
        
        )
        if not decoded or not decoded.get("id"):
            return {"error": "Invalid Token"}, 401

        user_id = decoded["id"]

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, email FROM users WHERE id = %s""", (user_id,))
        user = cursor.fetchone()

        if not user:
            return {"error": "User not found"}, 401

        return{
            "user": user[0],
            "name": user[1],
            "email": user[2]
        }, 200


    except jwt.InvalidTokenError:
        return {"error": "Invalid Token"}, 401


    finally:
        if conn:
            conn.close()
    
    

        





def get_current_user_id():
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return None, ({"error": "Missing Authorization Header"}, 401)
    parts = auth_header.split()
    if len(parts) != 2 or parts[0] != "Bearer":
        return None, ({"error": "Invalid Authorization Header"}, 401)
    try:
        decoded = jwt.decode(parts[1], secret_key, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None, ({"error": "Invalid Token"}, 401)
    if not decoded.get("id"):
        return None, ({"error": "Invalid Token"}, 401)
    return decoded["id"], None

@app.route("/accounts", methods=["POST"])
def create_account():
    user_id, error = get_current_user_id()
    if error:
        return error

    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    account_type = str(data.get("type", "")).strip().lower()
    balance = data.get("balance", 0)

    if not name or not account_type:
        return {"error": "Missing required fields: name, type"}, 400
    if account_type not in ("cash", "bank", "wallet"):
        return {"error": "type must be cash, bank, or wallet"}, 400
    try:
        balance = float(balance)
    except (TypeError, ValueError):
        return {"error": "balance must be a number"}, 400
    if balance < 0:
        return {"error": "balance cannot be negative"}, 400

    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO accounts(user_id, name, type, balance)
            VALUES (%s, %s, %s, %s)
            RETURNING id, name, type, balance, created_at
            """, (user_id, name, account_type, balance))
        row = cursor.fetchone()
        conn.commit()
        return {"account": {
            "id": row[0], "user_id": user_id, "name": row[1],
            "type": row[2], "balance": str(row[3]),
            "created_at": row[4].isoformat() if row[4] else None
        }}, 201
    except Exception as e:
        if conn:
            conn.rollback()
        print("Database Error:", e)
        return {"error": "An error occurred while creating account"}, 500
    finally:
        if conn:
            conn.close()

@app.route("/accounts", methods=["GET"])
def list_accounts():
    user_id, error = get_current_user_id()
    if error:
        return error

    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, type, balance, created_at
            FROM accounts WHERE user_id = %s ORDER BY id
            """, (user_id,))
        rows = cursor.fetchall()
        return {"accounts": [{
            "id": r[0], "user_id": user_id, "name": r[1], "type": r[2],
            "balance": str(r[3]) if r[3] is not None else "0",
            "created_at": r[4].isoformat() if r[4] else None
        } for r in rows]}, 200
    except Exception as e:
        print("Database Error:", e)
        return {"error": "An error occurred while listing accounts"}, 500
    finally:
        if conn:
            conn.close()

@app.route("/transactions", methods=["POST"])
def create_transaction():
    user_id, error = get_current_user_id()
    if error:
        return error

    data = request.get_json(silent=True) or {}
    account_id = data.get("account_id")
    tx_type = str(data.get("type", "")).strip().lower()
    category = str(data.get("category", "")).strip()
    description = str(data.get("description", "")).strip() or None

    if not account_id or not category:
        return {"error": "Missing required fields: account_id, type, amount, category"}, 400
    if tx_type not in ("income", "expense"):
        return {"error": "type must be income or expense"}, 400
    try:
        amount = Decimal(str(data.get("amount")))
    except (InvalidOperation, TypeError, ValueError):
        return {"error": "amount must be a number"}, 400
    if amount <= 0:
        return {"error": "amount must be greater than 0"}, 400

    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT balance FROM accounts WHERE id=%s AND user_id=%s FOR UPDATE",
            (account_id, user_id))
        row = cursor.fetchone()
        if not row:
            conn.rollback()
            return {"error": "Account not found"}, 404

        balance = row[0] or Decimal("0")
        new_balance = balance + amount if tx_type == "income" else balance - amount
        if new_balance < 0:
            conn.rollback()
            return {"error": "Insufficient balance"}, 400

        cursor.execute("""
            INSERT INTO transactions(user_id, account_id, type, amount, category, description)
            VALUES (%s,%s,%s,%s,%s,%s)
            RETURNING id, created_at
            """, (user_id, account_id, tx_type, amount, category, description))
        tx_id, created_at = cursor.fetchone()
        cursor.execute("UPDATE accounts SET balance=%s WHERE id=%s", (new_balance, account_id))
        conn.commit()

        return {"transaction": {
            "id": tx_id, "account_id": account_id, "type": tx_type,
            "amount": str(amount), "category": category,
            "description": description, "new_balance": str(new_balance),
            "created_at": created_at.isoformat() if created_at else None
        }}, 201
    except Exception as e:
        if conn:
            conn.rollback()
        print("Database Error:", e)
        return {"error": "An error occurred while creating transaction"}, 500
    finally:
        if conn:
            conn.close()

@app.route("/transactions", methods=["GET"])
def list_transactions():
    user_id, error = get_current_user_id()
    if error:
        return error
    tx_type = request.args.get("type")
    category = request.args.get("category")
    account_id = request.args.get("account_id")
    if tx_type and tx_type not in ("income", "expense"):
        return {"error": "type must be income or expense"}, 400
    try:
        limit = int(request.args.get("limit", 50))
        offset = int(request.args.get("offset", 0))
        account_id = int(account_id) if account_id else None
    except ValueError:
        return {"error": "limit, offset and account_id must be numbers"}, 400
    if limit < 1 or limit > 100 or offset < 0:
        return {"error": "limit must be 1-100 and offset must be >= 0"}, 400
    where = ["user_id=%s"]
    params = [user_id]
    if tx_type:
        where.append("type=%s"); params.append(tx_type)
    if category:
        where.append("category=%s"); params.append(category)
    if account_id:
        where.append("account_id=%s"); params.append(account_id)
    where_sql = " AND ".join(where)
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM transactions WHERE {where_sql}", params)
        total = cursor.fetchone()[0]
        cursor.execute(f"""
            SELECT id, account_id, type, amount, category, description, created_at
            FROM transactions WHERE {where_sql} ORDER BY id DESC LIMIT %s OFFSET %s
            """, params + [limit, offset])
        rows = cursor.fetchall()
        return {"transactions": [{
            "id": r[0], "account_id": r[1], "type": r[2], "amount": str(r[3]),
            "category": r[4], "description": r[5],
            "created_at": r[6].isoformat() if r[6] else None
        } for r in rows], "total": total, "limit": limit, "offset": offset}, 200
    except Exception as e:
        print("Database Error:", e)
        return {"error": "An error occurred while listing transactions"}, 500
    finally:
        if conn:
            conn.close()

@app.route("/transactions/<int:tx_id>", methods=["DELETE"])
def delete_transaction(tx_id):
    user_id, error = get_current_user_id()
    if error:
        return error
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT account_id, type, amount FROM transactions WHERE id=%s AND user_id=%s FOR UPDATE",
            (tx_id, user_id))
        row = cursor.fetchone()
        if not row:
            conn.rollback()
            return {"error": "Transaction not found"}, 404
        account_id, tx_type, amount = row

        cursor.execute(
            "SELECT balance FROM accounts WHERE id=%s AND user_id=%s FOR UPDATE",
            (account_id, user_id))
        acc = cursor.fetchone()
        if not acc:
            conn.rollback()
            return {"error": "Account not found"}, 404

        balance = acc[0] or Decimal("0")
        # Reverse original effect: delete income subtracts, delete expense adds back
        new_balance = balance - amount if tx_type == "income" else balance + amount
        if new_balance < 0:
            conn.rollback()
            return {"error": "Cannot delete: balance would go negative"}, 400

        cursor.execute("DELETE FROM transactions WHERE id=%s", (tx_id,))
        cursor.execute("UPDATE accounts SET balance=%s WHERE id=%s", (new_balance, account_id))
        conn.commit()
        return {"deleted": tx_id, "new_balance": str(new_balance)}, 200
    except Exception as e:
        if conn:
            conn.rollback()
        print("Database Error:", e)
        return {"error": "An error occurred while deleting transaction"}, 500
    finally:
        if conn:
            conn.close()

@app.route("/transactions/<int:tx_id>", methods=["PATCH"])
def edit_transaction(tx_id):
    user_id, error = get_current_user_id()
    if error:
        return error
    data = request.get_json(silent=True) or {}
    if not data:
        return {"error": "No fields to update"}, 400
    if "account_id" in data:
        return {"error": "account_id cannot be changed"}, 400

    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT account_id, type, amount, category, description, created_at "
            "FROM transactions WHERE id=%s AND user_id=%s FOR UPDATE",
            (tx_id, user_id))
        row = cursor.fetchone()
        if not row:
            conn.rollback()
            return {"error": "Transaction not found"}, 404
        account_id, old_type, old_amount, old_category, old_description, created_at = row

        # Partial update: missing field keeps old value
        new_type = str(data.get("type", old_type)).strip().lower()
        new_category = str(data.get("category", old_category)).strip()
        new_description = old_description
        if "description" in data:
            new_description = str(data.get("description") or "").strip() or None

        if new_type not in ("income", "expense"):
            conn.rollback()
            return {"error": "type must be income or expense"}, 400
        if not new_category:
            conn.rollback()
            return {"error": "category cannot be empty"}, 400
        try:
            new_amount = Decimal(str(data.get("amount", old_amount)))
        except (InvalidOperation, TypeError, ValueError):
            conn.rollback()
            return {"error": "amount must be a number"}, 400
        if new_amount <= 0:
            conn.rollback()
            return {"error": "amount must be greater than 0"}, 400

        cursor.execute(
            "SELECT balance FROM accounts WHERE id=%s AND user_id=%s FOR UPDATE",
            (account_id, user_id))
        acc = cursor.fetchone()
        if not acc:
            conn.rollback()
            return {"error": "Account not found"}, 404

        balance = acc[0] or Decimal("0")
        # Reverse old effect, apply new effect
        reversed_balance = balance - old_amount if old_type == "income" else balance + old_amount
        new_balance = reversed_balance + new_amount if new_type == "income" else reversed_balance - new_amount
        if new_balance < 0:
            conn.rollback()
            return {"error": "Insufficient balance"}, 400

        cursor.execute(
            "UPDATE transactions SET type=%s, amount=%s, category=%s, description=%s WHERE id=%s",
            (new_type, new_amount, new_category, new_description, tx_id))
        cursor.execute("UPDATE accounts SET balance=%s WHERE id=%s", (new_balance, account_id))
        conn.commit()
        return {"transaction": {
            "id": tx_id, "account_id": account_id, "type": new_type,
            "amount": str(new_amount), "category": new_category,
            "description": new_description, "new_balance": str(new_balance),
            "created_at": created_at.isoformat() if created_at else None
        }}, 200
    except Exception as e:
        if conn:
            conn.rollback()
        print("Database Error:", e)
        return {"error": "An error occurred while editing transaction"}, 500
    finally:
        if conn:
            conn.close()

@app.route("/reports/summary", methods=["GET"])
def report_summary():
    user_id, error = get_current_user_id()
    if error:
        return error
    from datetime import date
    try:
        from_date = date.fromisoformat(request.args["from"]) if "from" in request.args else None
        to_date = date.fromisoformat(request.args["to"]) if "to" in request.args else None
    except ValueError:
        return {"error": "Invalid date, use YYYY-MM-DD"}, 400
    if from_date and to_date and from_date > to_date:
        return {"error": "from must be before to"}, 400
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT type, COALESCE(SUM(amount), 0)

            FROM transactions WHERE user_id=%s  AND (%s::date IS NULL OR created_at::date >= %s) AND (%s::date IS NULL OR created_at::date <= %s) GROUP BY type
            """, (user_id, from_date, from_date, to_date, to_date))
        totals = {row[0]: row[1] for row in cursor.fetchall()}
        total_income = totals.get("income", Decimal("0"))
        total_expense = totals.get("expense", Decimal("0"))

        cursor.execute("""
            SELECT category, type, SUM(amount), COUNT(*)
            FROM transactions WHERE user_id=%s AND (%s::date IS NULL OR created_at::date >= %s) AND (%s::date IS NULL OR created_at::date <= %s)
            GROUP BY category, type ORDER BY category, type
            """, (user_id,from_date, from_date, to_date, to_date))
        by_category = [{
            "category": r[0], "type": r[1],
            "total": str(r[2]), "count": r[3]
        } for r in cursor.fetchall()]

        cursor.execute(
            "SELECT COALESCE(SUM(balance),0) FROM accounts WHERE user_id=%s",
            (user_id,))
        total_balance = cursor.fetchone()[0]

        return {
            "total_income": str(total_income),
            "total_expense": str(total_expense),
            "net": str(total_income - total_expense),
            "total_balance": str(total_balance),
            "by_category": by_category
        }, 200
    except Exception as e:
        print("Database Error:", e)
        return {"error": "An error occurred while generating report"}, 500
    finally:
        if conn:
            conn.close()


@app.route("/reports/monthly", methods=["GET"])
def report_monthly():
    user_id, error = get_current_user_id()
    if error:
        return error
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TO_CHAR(DATE_TRUNC('month', created_at), 'YYYY-MM') AS month,
                   COALESCE(SUM(amount) FILTER (WHERE type='income'), 0),
                   COALESCE(SUM(amount) FILTER (WHERE type='expense'), 0)
            FROM transactions
            WHERE user_id=%s
            GROUP BY DATE_TRUNC('month', created_at)
            ORDER BY DATE_TRUNC('month', created_at)
            """, (user_id,))
        months = [{
            "month": r[0],
            "income": str(r[1]),
            "expense": str(r[2]),
            "net": str(r[1] - r[2])
        } for r in cursor.fetchall()]
        return {"months": months}, 200
    except Exception as e:
        print("Database Error:", e)
        return {"error": "An error occurred while generating monthly report"}, 500
    finally:
        if conn:
            conn.close()


@app.route("/transfers", methods=["POST"])
def transfer():
    user_id, error = get_current_user_id()
    if error:
        return error
    data = request.get_json() or {}
    from_id, to_id = data.get("from_account_id"), data.get("to_account_id")
    try:
        amount = Decimal(str(data.get("amount")))
    except (InvalidOperation, TypeError):
        return {"error": "Invalid amount"}, 400
    if not from_id or not to_id:
        return {"error": "Missing required fields"}, 400
    if from_id == to_id:
        return {"error": "Cannot transfer to same account"}, 400
    if amount <= 0:
        return {"error": "Amount must be positive"}, 400
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, balance FROM accounts
            WHERE id IN (%s, %s) AND user_id=%s
            ORDER BY id FOR UPDATE
            """, (from_id, to_id, user_id))
        rows = {r[0]: r[1] for r in cursor.fetchall()}
        if len(rows) != 2:
            conn.rollback()
            return {"error": "Account not found"}, 404
        if rows[from_id] < amount:
            conn.rollback()
            return {"error": "Insufficient balance"}, 400
        cursor.execute("UPDATE accounts SET balance=balance-%s WHERE id=%s RETURNING balance", (amount, from_id))
        from_balance = cursor.fetchone()[0]
        cursor.execute("UPDATE accounts SET balance=balance+%s WHERE id=%s RETURNING balance", (amount, to_id))
        to_balance = cursor.fetchone()[0]
        conn.commit()
        return {"from_balance": str(from_balance), "to_balance": str(to_balance)}, 200
    except Exception as e:
        if conn:
            conn.rollback()
        print("Database Error:", e)
        return {"error": "An error occurred while transferring"}, 500
    finally:
        if conn:
            conn.close()


@app.route("/budgets", methods=["POST"])
def set_budget():
    user_id, error = get_current_user_id()
    if error:
        return error
    data = request.get_json(silent=True) or {}
    category = str(data.get("category", "")).strip()
    try:
        limit = Decimal(str(data.get("monthly_limit")))
    except (InvalidOperation, TypeError, ValueError):
        return {"error": "monthly_limit must be a number"}, 400
    if not category:
        return {"error": "category is required"}, 400
    if limit <= 0:
        return {"error": "monthly_limit must be greater than 0"}, 400
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO budgets (user_id, category, monthly_limit) VALUES (%s, %s, %s)
            ON CONFLICT (user_id, category) DO UPDATE SET monthly_limit=EXCLUDED.monthly_limit
            RETURNING id, category, monthly_limit
            """, (user_id, category, limit))
        row = cursor.fetchone()
        conn.commit()
        return {"budget": {"id": row[0], "category": row[1], "monthly_limit": str(row[2])}}, 201
    except Exception as e:
        if conn:
            conn.rollback()
        print("Database Error:", e)
        return {"error": "An error occurred while saving budget"}, 500
    finally:
        if conn:
            conn.close()

@app.route("/budgets", methods=["GET"])
def list_budgets():
    user_id, error = get_current_user_id()
    if error:
        return error
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT b.id, b.category, b.monthly_limit,
                   COALESCE(SUM(t.amount), 0) AS spent
            FROM budgets b
            LEFT JOIN transactions t
              ON t.user_id=b.user_id AND t.category=b.category AND t.type='expense'
             AND t.created_at >= date_trunc('month', now())
            WHERE b.user_id=%s
            GROUP BY b.id, b.category, b.monthly_limit
            ORDER BY b.category
            """, (user_id,))
        budgets = [{
            "id": r[0], "category": r[1], "monthly_limit": str(r[2]),
            "spent": str(r[3]), "remaining": str(r[2] - r[3]),
            "over_budget": r[3] > r[2]
        } for r in cursor.fetchall()]
        return {"budgets": budgets}, 200
    except Exception as e:
        print("Database Error:", e)
        return {"error": "An error occurred while listing budgets"}, 500
    finally:
        if conn:
            conn.close()


@app.route("/transactions/export.csv", methods=["GET"])
def export_transactions_csv():
    user_id, error = get_current_user_id()
    if error:
        return error
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, account_id, type, amount, category, description, created_at
            FROM transactions WHERE user_id=%s ORDER BY id
            """, (user_id,))
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["id", "account_id", "type", "amount", "category", "description", "created_at"])
        writer.writerows(cursor.fetchall())
        return Response(output.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=transactions.csv"})
    except Exception as e:
        print("Database Error:", e)
        return {"error": "An error occurred while exporting transactions"}, 500
    finally:
        if conn:
            conn.close()

@app.route("/pending", methods=["GET"])
def list_pending():
    user_id, error = get_current_user_id()
    if error: return error
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id,account_id,type,amount,category,description,status,created_at
                       FROM pending_transactions WHERE user_id=%s AND status='pending' ORDER BY id""", (user_id,))
        return {"pending": [{"id":r[0],"account_id":r[1],"type":r[2],"amount":str(r[3]),
                "category":r[4],"description":r[5],"status":r[6],"created_at":str(r[7])} for r in cur.fetchall()]}

@app.route("/pending/<int:pid>/reject", methods=["POST"])
def reject_pending(pid):
    user_id, error = get_current_user_id()
    if error: return error
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""UPDATE pending_transactions SET status='rejected'
                       WHERE id=%s AND user_id=%s AND status='pending' RETURNING id""", (pid, user_id))
        row = cur.fetchone()
        if row:
            cur.execute("INSERT INTO audit_log(user_id,actor,action,pending_id) VALUES (%s,'human','reject',%s)", (user_id,pid))
        conn.commit()
        return ({"id":row[0],"status":"rejected"},200) if row else ({"error":"Pending transaction not found"},404)

@app.route("/pending/<int:pid>/approve", methods=["POST"])
def approve_pending(pid):
    user_id, error = get_current_user_id()
    if error: return error
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""SELECT account_id,type,amount,category,description FROM pending_transactions
                       WHERE id=%s AND user_id=%s AND status='pending' FOR UPDATE""", (pid, user_id))
        p = cur.fetchone()
        if not p:
            conn.rollback(); return {"error":"Pending transaction not found"},404
        account_id, tx_type, amount, category, description = p
        cur.execute("SELECT balance FROM accounts WHERE id=%s AND user_id=%s FOR UPDATE", (account_id, user_id))
        row = cur.fetchone()
        if not row:
            conn.rollback(); return {"error":"Account not found"},404
        new_balance = row[0] + amount if tx_type=="income" else row[0] - amount
        if new_balance < 0:
            conn.rollback(); return {"error":"Insufficient balance"},400
        cur.execute("""INSERT INTO transactions(user_id,account_id,type,amount,category,description)
                       VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (user_id,account_id,tx_type,amount,category,description))
        tx_id = cur.fetchone()[0]
        cur.execute("UPDATE accounts SET balance=%s WHERE id=%s", (new_balance, account_id))
        cur.execute("UPDATE pending_transactions SET status='approved' WHERE id=%s", (pid,))
        cur.execute("INSERT INTO audit_log(user_id,actor,action,pending_id,details) VALUES (%s,'human','approve',%s,%s)",
                    (user_id,pid,f"{tx_type} {amount} {category}"))
        conn.commit()
        return {"pending_id":pid,"transaction_id":tx_id,"status":"approved","new_balance":str(new_balance)},200
    finally:
        conn.close()


@app.route("/audit", methods=["GET"])
def list_audit():
    user_id, error = get_current_user_id()
    if error: return error
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id,actor,action,pending_id,details,created_at FROM audit_log
                       WHERE user_id=%s ORDER BY id DESC LIMIT 50""", (user_id,))
        return {"audit": [{"id":r[0],"actor":r[1],"action":r[2],"pending_id":r[3],
                "details":r[4],"created_at":str(r[5])} for r in cur.fetchall()]}


if __name__ =='__main__':
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=os.getenv("FLASK_DEBUG") == "1")

