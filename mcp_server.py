import os
from typing import Literal
from dotenv import load_dotenv
from fastmcp import FastMCP
import ledger_core as core

load_dotenv()
USER_ID = int(os.environ["LEDGERFLOW_USER_ID"])  # set by owner, agent cannot change it

mcp = FastMCP("LedgerFlow")

@mcp.tool()
def list_accounts() -> list[dict]:
    """List my accounts with balances. Read-only."""
    return core.list_accounts(USER_ID)

@mcp.tool()
def get_balance(account_id: int) -> dict:
    """Get balance of one of my accounts. Read-only."""
    return core.get_balance(USER_ID, account_id)

@mcp.tool()
def list_transactions(limit: int = 10) -> list[dict]:
    """List my recent transactions, max 50. Read-only."""
    return core.list_transactions(USER_ID, limit)


@mcp.tool()
def get_summary(days: int = 30) -> dict:
    """Income/expense totals and per-category breakdown for last N days (max 365). Read-only."""
    return core.get_summary(USER_ID, days)

@mcp.tool()
def propose_transaction(account_id: int, type: Literal["income", "expense"], amount: str, category: str, description: str = "") -> dict:
    """Propose a transaction for human approval. Does NOT move money or change balance."""
    return core.propose_transaction(USER_ID, account_id, type, amount, category, description)

if __name__ == "__main__":
    mcp.run()
