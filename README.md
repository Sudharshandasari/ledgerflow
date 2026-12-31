# LedgerFlow

[![tests](https://github.com/Sudharshandasari/ledgerflow/actions/workflows/test.yml/badge.svg)](https://github.com/Sudharshandasari/ledgerflow/actions/workflows/test.yml)

Personal finance REST API with Flask and PostgreSQL. Users create accounts, record income/expense transactions with atomic balance updates, and view summary reports. Each user only sees their own data.

## Tech Stack
- Python, Flask, PostgreSQL (psycopg)
- JWT auth (PyJWT), bcrypt password hashing
- Decimal for money, never float
- pytest integration tests

## Features
- Register/login, protected routes return 401 without valid token
- Accounts: create/list, transfers between accounts (atomic, no money created or lost)
- Transactions: create/list/delete/edit, filters (category, type, date range), pagination
- Overspend rejected 400, other user's data 404, balance reversal on delete/edit
- Monthly category budgets with spent/remaining/over-budget tracking
- Report: total income, expense, net, balance, by category
- CSV export of transactions
- 23 pytest integration tests against real PostgreSQL

## Setup
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    psql -d ledgerflow -f schema.sql

Create .env, never commit it:
    DB_NAME=ledgerflow
    DB_USER=your_db_user
    DB_PASSWORD=your_db_password
    DB_HOST=localhost
    DB_PORT=5432
    JWT_SECRET_KEY=your_long_random_secret

Run:
    python3 app.py
API at http://127.0.0.1:5000

## Tests
Requires PostgreSQL with schema applied. Tests create unique users each run.
    python3 -m pytest tests/ -v

## Endpoints
Auth header: Authorization: Bearer <token>

| Method | Route | Auth | Description |
| --- | --- | --- | --- |
| GET | / | No | Health check |
| POST | /register | No | Create user |
| POST | /login | No | Get JWT token |
| GET | /me | Yes | Current user |
| POST | /accounts | Yes | Create account |
| GET | /accounts | Yes | List my accounts |
| POST | /transactions | Yes | Create income/expense, updates balance |
| GET | /transactions | Yes | List my transactions |
| DELETE | /transactions/<id> | Yes | Delete transaction, reverses balance |
| GET | /reports/summary | Yes | Totals, net, balance, by category |
| PATCH | /transactions/<id> | Yes | Edit transaction, adjusts balance |
| GET | /reports/monthly | Yes | Monthly income/expense report |
| POST | /transfers | Yes | Atomic transfer between my accounts |
| POST | /budgets | Yes | Create monthly category budget |
| GET | /budgets | Yes | List budgets with spent/remaining |
| GET | /transactions/export.csv | Yes | Export transactions as CSV |
| GET | /pending | Yes | List agent-proposed pending transactions |
| POST | /pending/<id>/approve | Yes | Human-only approve pending |
| POST | /pending/<id>/reject | Yes | Human-only reject pending |
| GET | /audit | Yes | Audit log of agent proposals/decisions |

See DESIGN.md for planned features and decisions.

## Live Demo
API: https://ledgerflow-n3q3.onrender.com
Health check: GET /  |  Register: POST /register  |  Login: POST /login
Note: Free tier spins down after inactivity, first request may take ~50s.

## MCP Server + Agent (Agentic)
FastMCP server (`mcp_server.py`) exposing LedgerFlow to AI agents via `ledger_core.py`:
`list_accounts`, `get_balance`, `list_transactions`, `get_summary`, `propose_transaction`.
New tools are auto-discovered by the agent, no agent code changes needed.

Architecture: `groq_mcp_demo.py` (Groq LLM agent) -> MCP stdio -> `mcp_server.py` -> `ledger_core.py` -> PostgreSQL.
Flask API (`app.py`) shares the same DB; human approval via `approve_cli.py` or JWT `POST /pending/<id>/approve`.

Security:
- `user_id` set by owner via `LEDGERFLOW_USER_ID` env var, never passed by agent (IDOR-safe)
- Agents cannot move money: `propose_transaction` only creates a pending request + audit log
- Approve/reject are human-only, never exposed as MCP tools; double-approval blocked
- Tool args validated server-side (amount > 0, type enum, account ownership)

Run MCP: `pip install -r requirements-mcp.txt && python3 mcp_server.py`
Agent demo: `python3 groq_mcp_demo.py` (needs `GROQ_API_KEY`)
Approve pendings: `python3 approve_cli.py`
Tests: `python -m pytest -q`

## AI Agent (MCP + Groq)
LLM agent that reads your ledger through MCP tools. It can only *propose*
transactions; a human approves them separately, so the model never writes
directly. User ID is set by the owner via env, the agent cannot change it.

    pip install -r requirements-mcp.txt
    # add to .env: GROQ_API_KEY=your_key  (never commit .env)
    python groq_mcp_demo.py     # chat: balance, summary, propose expense
    python approve_cli.py       # human approves/rejects proposals
    python eval.py              # agent evals: must / must-not tool checks

Safety: negative amounts rejected, amount capped at 100000, description capped at 200 chars,
indirect prompt injection covered by eval.py (5/5), history trimmed to last 20 messages,
every tool call logged to agent.log.

### Demo: propose -> approve -> balance
```text
You: what is my balance?
Agent: Rs 5249.00
You: add expense of 50 for chai
Agent: Proposed expense Rs 50, category food, description chai, pending approval. Balance unchanged.
$ python approve_cli.py        # human reviews and approves the pending item
You: what is my balance?
Agent: Rs 5199.00
```
The agent never moves money. Approval is human-only and is never exposed as an MCP tool.
