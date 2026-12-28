"""Human-only approval CLI. NEVER expose approve/reject as agent/MCP tools."""
import getpass
from app import app

client = app.test_client()

def main():
    email = input("Email: ").strip()
    password = getpass.getpass("Password: ")
    r = client.post("/login", json={"email": email, "password": password})
    if r.status_code != 200:
        print("Login failed:", r.status_code, r.get_json()); return
    h = {"Authorization": f"Bearer {r.get_json()['token']}"}
    pending = client.get("/pending", headers=h).get_json()["pending"]
    if not pending:
        print("No pending transactions."); return
    for p in pending:
        print(f"\n#{p['id']} {p['type']} Rs{p['amount']} {p['category']} "
              f"account={p['account_id']} desc={p['description']!r} at {p['created_at']}")
        choice = input("[a]pprove / [r]eject / [s]kip: ").strip().lower()
        if choice == "a":
            r = client.post(f"/pending/{p['id']}/approve", headers=h)
            print(r.status_code, r.get_json())
        elif choice == "r":
            r = client.post(f"/pending/{p['id']}/reject", headers=h)
            print(r.status_code, r.get_json())
        else:
            print("Skipped")

if __name__ == "__main__":
    main()
