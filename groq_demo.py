import os, json, urllib.request, urllib.error
import psycopg
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("GROQ_API_KEY")

USER_ID = int(os.environ["LEDGERFLOW_USER_ID"])  # owner sets it, agent cannot change it

def get_connection():
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url)
    return psycopg.connect(dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT"))

def get_balance():
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,name,type,balance FROM accounts WHERE user_id=%s ORDER BY id", (USER_ID,))
        rows = cur.fetchall()
    return {"accounts": [{"id":r[0],"name":r[1],"type":r[2],"balance":str(r[3])} for r in rows]}

def list_transactions(limit=10):
    limit = max(1, min(int(limit), 50))
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id,account_id,type,amount,category,description,created_at
                       FROM transactions WHERE user_id=%s ORDER BY id DESC LIMIT %s""", (USER_ID, limit))
        rows = cur.fetchall()
    return {"transactions": [{"id":r[0],"account_id":r[1],"type":r[2],"amount":str(r[3]),
            "category":r[4],"description":r[5],"created_at":str(r[6])} for r in rows]}

TOOLS = {"get_balance": get_balance, "list_transactions": list_transactions}

def chat(messages):
    body = {
        "model": "openai/gpt-oss-20b",
        "messages": messages,
        "tools": [{
            "type": "function",
            "function": {
                "name": "get_balance",
                "description": "Get the user's current LedgerFlow balance",
                "parameters": {"type": "object", "properties": {}},
            },
        }, {
            "type": "function",
            "function": {
                "name": "list_transactions",
                "description": "List the user's recent transactions",
                "parameters": {"type": "object", "properties": {
                    "limit": {"type": "integer", "description": "How many, max 50"}}},
            },
        }],
    }
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)["choices"][0]["message"]
    except urllib.error.HTTPError as e:
        print(e.code, e.read().decode()); raise SystemExit


def ask(question):
    messages = [
        {"role": "system", "content": "You are LedgerFlow assistant. Answer in one short line. Currency is Indian Rupees, use Rs."},
        {"role": "user", "content": question},
    ]
    for step in range(5):                # max 5 AI calls, no infinite loop
        msg = chat(messages)
        if not msg.get("tool_calls"):    # AI answered human, done
            print("AI answer:", msg.get("content"))
            return
        messages.append(msg)
        for call in msg["tool_calls"]:   # AI may ask 2 tools at once
            name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"] or "{}")
            print("AI wants:", name, args)
            if name not in TOOLS:
                result = {"error": f"Unknown tool {name}"}
            else:
                result = TOOLS[name](**args)
            print("Tool result:", result)
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(result)})
    print("Stopped: too many steps")

while True:
    q = input("You: ").strip()
    if q in ("exit", "quit", ""):
        break
    ask(q)
