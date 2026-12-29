import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pathlib import Path
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

def test_standalone_mcp_registers_all_tools():
    # Regression: propose was defined after mcp.run(), missing standalone but present on import
    # FastMCP strips env for subprocess, pass explicitly; list_tools only, no DB call
    transport = StdioTransport(sys.executable,
        [str(Path(__file__).parent.parent / "mcp_server.py")],
        env={**os.environ, "LEDGERFLOW_USER_ID": "1"})
    async def main():
        async with Client(transport) as c:
            return [t.name for t in await c.list_tools()]
    assert asyncio.run(main()) == [
        "list_accounts", "get_balance", "list_transactions", "get_summary", "propose_transaction"]
