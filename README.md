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
- 11 pytest integration tests against real PostgreSQL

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

See DESIGN.md for planned features and decisions.

## Live Demo
API: https://ledgerflow-n3q3.onrender.com
Health check: GET /  |  Register: POST /register  |  Login: POST /login
Note: Free tier spins down after inactivity, first request may take ~50s.

## MCP Server (Agentic, Read-Only)
FastMCP server exposing LedgerFlow to AI agents: `list_accounts`, `get_balance`, `list_transactions`, `propose_transaction`.
Security: `user_id` is set by the owner via `LEDGERFLOW_USER_ID` env var, never passed by the agent, so an agent cannot access another user's accounts (IDOR-safe). Agents cannot move money directly: `propose_transaction` creates a pending request, balance changes only after human approval via JWT-authenticated `POST /pending/<id>/approve` (reject: `/pending/<id>/reject`, list: `GET /pending`). Double-approval is blocked.
Run: `pip install -r requirements-mcp.txt && python3 mcp_server.py`
Demo: `python3 mcp_demo.py`
