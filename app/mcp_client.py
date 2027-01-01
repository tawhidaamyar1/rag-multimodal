import asyncio, json, os, subprocess, sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARAMS = StdioServerParameters(
    command=sys.executable,
    args=[os.path.join(HERE, "maintenance_server.py")],
    # Le SDK ne transmet que quelques variables : on ajoute seulement celle du fichier d'état
    env={**get_default_environment(),
         **{k: os.environ[k] for k in ("MAINTENANCE_STATE",) if k in os.environ}})
MARK = "@@MCP_RESULT@@"


async def _call(tool, args):
    async with stdio_client(PARAMS) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool(tool, args)
            return res.content[0].text


def _call_direct(tool, args):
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


def call_tool(tool, **args):
    """Appelle l'outil MCP dans un processus séparé (évite le blocage sous uvicorn)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    try:
        p = subprocess.run(
            [sys.executable, os.path.abspath(__file__), tool, json.dumps(args)],
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=90, cwd=ROOT, env=env)
    except subprocess.TimeoutExpired:
        return {"error": "outil MCP indisponible : délai dépassé"}
    for line in reversed((p.stdout or "").splitlines()):
        if line.startswith(MARK):
            return json.loads(line[len(MARK):])
    err = (p.stderr or "").strip()[-300:] or "pas de réponse"
    return {"error": f"outil MCP indisponible : {err}"}


if __name__ == "__main__":
    out = _call_direct(sys.argv[1], json.loads(sys.argv[2]))
    print(MARK + json.dumps(out))