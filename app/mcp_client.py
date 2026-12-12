import asyncio, json, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PARAMS = StdioServerParameters(command=sys.executable, args=["app/maintenance_server.py"])


async def _call(tool, args):
    async with stdio_client(PARAMS) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool(tool, args)
            return res.content[0].text


def call_tool(tool, **args):
    try:
        raw = asyncio.run(_call(tool, args))
    except BaseException as e:
        subs = getattr(e, "exceptions", None)
        detail = "; ".join(repr(x) for x in subs) if subs else repr(e)
        return {"error": f"outil MCP indisponible : {detail}"}
    try:
        return json.loads(raw)
    except ValueError:
        return raw  # texte brut (ex. jeton d'approbation, message d'erreur du SDK)