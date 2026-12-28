import os, json, urllib.request, urllib.error
from dotenv import load_dotenv

load_dotenv()
key = os.getenv("GROQ_API_KEY")

def get_balance():
    return {"balance": "5300.00", "currency": "INR"}  # FAKE for now, real DB later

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

messages = [
    {"role": "system", "content": "You are LedgerFlow assistant. Answer in one short line."},
    {"role": "user", "content": "What is my current balance?"},
]

msg = chat(messages)                     # 1st call: AI asks for tool
call = msg["tool_calls"][0]
print("AI wants:", call["function"]["name"])

result = get_balance()                   # YOUR code runs it, AI never does
print("Tool result:", result)

messages.append(msg)                     # remember AI's ask
messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})

msg2 = chat(messages)                    # 2nd call: AI reads result, answers human
print("AI answer:", msg2["content"])
