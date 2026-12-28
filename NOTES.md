# LedgerFlow Notes

## Done
- Summary report: GET /reports/summary
- Date filter: ?from=YYYY-MM-DD&to=YYYY-MM-DD
- Example: /reports/summary?from=2026-12-01&to=2026-12-31
- Bad date returns: Invalid date, use YYYY-MM-DD
- from after to returns: from must be before to
- total_balance is NOT date-filtered, income/expense/net are
- Tests: 7 passed
- Commit: 3139046 Add date range filter to summary report

## Test account (fake, local only)
- Email: test@test.com
- Password: test1234
- User id: 56
- Account id: 32 (Test Cash)
- Test data: salary income 1000, food expense 200, balance 800

## Restart checklist
1. cd ~/projects/ledgerFlow
2. source .venv/bin/activate
3. python app.py   (keep this terminal running)
4. Open a second terminal for curl commands
5. Login again to get a fresh TOKEN, old token will not survive restart of terminal

## Login command
TOKEN=$(curl -s -X POST localhost:5000/login -H "Content-Type: application/json" -d '{"email":"test@test.com","password":"test1234"}' | python3 -c "import sys,json; print(json.load(sys.stdin).get('token',''))"); echo ${#TOKEN}

## Next
- Pick next feature after summary report

## Interview talking points
- Built a personal finance API (LedgerFlow) with Flask + PostgreSQL (psycopg, raw SQL), JWT auth
- Users own accounts; every query is scoped by user_id so one user cannot access another user's data
- Transactions update account balance in the same DB transaction, so balance and history never disagree
- Money uses Decimal, not float, to avoid rounding errors like 0.1 + 0.2 != 0.3
- Summary report aggregates income/expense by category using SQL GROUP BY, not Python loops
- Added optional from/to date filter: validates YYYY-MM-DD format, rejects from > to, filters created_at
- total_balance is current balance (not date-filtered); income/expense/net respect the date range
- Tests: 7 passing with pytest, covering auth, accounts, transactions, and summary filtering

## Likely interview questions
Q: Why Decimal for money?
A: Float is binary and inexact; Decimal stores exact decimal values.

Q: How do you prevent accessing another user's account?
A: Filter by both account id AND current user id; return 404 if not owned.

Q: Why aggregate in SQL instead of Python?
A: Database is faster, less data transferred, uses indexes.

Q: What if transaction insert succeeds but balance update fails?
A: Both are in one DB transaction; commit only at the end, rollback on error.

## Transfer atomicity
- Lock both account rows `SELECT ... ORDER BY id FOR UPDATE`: consistent lock order prevents deadlock on opposite transfers.
- One commit after both updates; any failure rolls back, so money is never created or lost.
- No income/expense rows for transfers, reports stay clean.

## Budgets
- Table budgets, UNIQUE(user_id, category): one budget per category per user.
- POST /budgets upserts via ON CONFLICT DO UPDATE, no duplicate rows.
- GET /budgets LEFT JOINs this month's expenses (date_trunc month), spent/remaining/over_budget computed in SQL.

## CI lesson
- CREATE TABLE IF NOT EXISTS never alters existing tables. Local accounts.balance was NUMERIC (no scale), schema.sql said NUMERIC(12,2). Fresh CI DB exposed it: "4500" vs "4500.00".
- Fix: ALTER TABLE locally, tests assert exact money format. CI = clean-room truth.

## Stamp
Agentic AI Backend & Security Engineer: Backend 60% / AI 30% / Security 10%. No frontend work.

## MCP Server (AI pillar)
- FastMCP server `mcp_server.py`, separate `requirements-mcp.txt` (prod stays slim)
- Tools: list_accounts, get_balance, list_transactions, propose_transaction
- KEY SECURITY: user_id from owner env var LEDGERFLOW_USER_ID, NEVER a tool argument.
  Agent cannot even ask for another user. IDOR tested: other account = "Account not found"
- Demo: python3 mcp_demo.py | Run: python3 mcp_server.py

## Human Approval (Security pillar)
- Agent proposes only: INSERT into pending_transactions, balance UNCHANGED
- Human approves via JWT: POST /pending/{id}/approve | reject: /pending/{id}/reject | list: GET /pending
- Approve reuses transaction logic: SELECT ... FOR UPDATE, insufficient-balance check,
  insert transaction + update balance + mark approved, ONE commit
- Double-approve blocked: status must be 'pending', second approve = 404
- Other user approving = 404 (scoped by user_id)
- Proven: 5500 -> propose 200 -> still 5500 -> approve -> 5300 -> approve again 404
- Tests: 13 passed | Commit: 0c99c11 | Live: /pending returns 401 without token

## Interview Q&A (new)
Q: How do you stop an AI agent moving money?
A: No write tool exists. Agent can only propose; execution needs human JWT approval.

Q: How do you stop agent accessing other users?
A: user_id is server-side config, not agent input. Every query also filters user_id.

Q: Prompt injection makes agent propose huge expense?
A: Worst case = a pending row. Human sees amount/category and rejects. Balance never touched.

Q: Race condition, approve clicked twice?
A: FOR UPDATE lock + status='pending' check in same transaction. Second gets 404.

## Next
- LLM agent demo (Groq tool-calling over MCP) OR audit log (agent actions recorded)
- Frontend: SKIP, not in stamp
