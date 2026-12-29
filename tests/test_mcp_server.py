import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pathlib import Path
from fastmcp import Client

def test_standalone_mcp_registers_all_tools(monkeypatch):
    monkeypatch.setenv("LEDGERFLOW_USER_ID", "1")  # list_tools only, no DB call
    # Regression: propose was defined after mcp.run(), missing standalone but present on import
    async def main():
        async with Client(Path(__file__).parent.parent / "mcp_server.py") as c:
            return [t.name for t in await c.list_tools()]
    assert asyncio.run(main()) == [
        "list_accounts", "get_balance", "list_transactions", "get_summary", "propose_transaction"]
