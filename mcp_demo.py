import asyncio
from fastmcp import Client
from mcp_server import mcp

async def main():
    async with Client(mcp) as c:
        tools = await c.list_tools()
        print("TOOLS:", [t.name for t in tools])
        print("ACCOUNTS:", await c.call_tool("list_accounts", {}))
        print("TX:", await c.call_tool("list_transactions", {"limit": 5}))

asyncio.run(main())
