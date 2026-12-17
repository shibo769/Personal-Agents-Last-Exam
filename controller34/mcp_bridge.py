"""Run the task's stdio MCP tools as the Harbor agent user."""

import json
from pathlib import Path
import shlex
import tempfile
from uuid import uuid4


SERVERS = frozenset({"files", "chat"})

# The LifePack MCP client negotiates the protocol, sends initialized, correlates
# requests by ID, and closes the stdio process. Model input stays in a JSON file,
# avoiding shell escaping of arbitrary user text.
_CLIENT = r"""
const fs = require('node:fs');
const { Conn } = require('/opt/pale-task/lib.cjs');

async function run() {
  const { server, method, params } = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
  const client = new Conn(server, 'pale-mcp', [server], 'pale-responses');
  try {
    await client.initialize();
    const reply = await client.request(method, params);
    process.stdout.write(JSON.stringify(reply) + '\n');
  } finally {
    await client.close();
  }
}

run().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
"""


class MCPBridge:
    """Dispatch JSON requests through the same task tool door as other agents."""

    def __init__(self, environment):
        self.environment = environment

    async def _request(self, server: str, method: str, params: dict) -> dict:
        if server not in SERVERS:
            raise ValueError(f"Unknown task MCP server: {server}")
        filename = f"pale-responses-{uuid4().hex}.json"
        remote = shlex.quote(f"/tmp/{filename}")
        with tempfile.TemporaryDirectory() as directory:
            local = Path(directory) / filename
            local.write_text(
                json.dumps({"server": server, "method": method, "params": params}, allow_nan=False),
                encoding="utf-8",
            )
            local.chmod(0o644)
            await self.environment.upload_file(local, f"/tmp/{filename}")
            try:
                command = f"env -i PATH=/usr/local/bin:/usr/bin:/bin node -e {shlex.quote(_CLIENT)} {remote}"
                execution = await self.environment.exec(command, user="agent", timeout_sec=130)
            finally:
                await self.environment.exec(f"rm -f -- {remote}", user="root", timeout_sec=15)
        if execution.return_code != 0:
            raise RuntimeError(f"{server} MCP {method} transport failed")
        try:
            reply = json.loads(execution.stdout)
        except (TypeError, ValueError) as error:
            raise RuntimeError(f"{server} MCP {method} returned invalid JSON") from error
        if (
            not isinstance(reply, dict)
            or reply.get("jsonrpc") != "2.0"
            or type(reply.get("id")) is not int
            or reply["id"] != 2
            or ("result" in reply) == ("error" in reply)
        ):
            raise RuntimeError(f"{server} MCP {method} returned an invalid reply")
        if "error" in reply:
            error = reply["error"]
            code = error.get("code") if isinstance(error, dict) else None
            raise RuntimeError(f"{server} MCP {method} returned RPC error {code}")
        result = reply["result"]
        if not isinstance(result, dict):
            raise RuntimeError(f"{server} MCP {method} returned an invalid result")
        return result

    async def list_tools(self, server: str) -> list[dict]:
        result = await self._request(server, "tools/list", {})
        tools = result.get("tools")
        if result.get("nextCursor") or not isinstance(tools, list) or any(
            not isinstance(tool, dict)
            or not isinstance(tool.get("name"), str)
            or not isinstance(tool.get("inputSchema"), dict)
            for tool in tools
        ):
            raise RuntimeError(f"{server} MCP returned an invalid tool catalog")
        return tools

    async def call_tool(self, server: str, name: str, arguments: dict) -> dict:
        if not isinstance(name, str) or not isinstance(arguments, dict):
            raise ValueError("MCP tool calls require a name and an arguments object")
        result = await self._request(server, "tools/call", {"name": name, "arguments": arguments})
        if not isinstance(result.get("content"), list) or not isinstance(result.get("isError", False), bool):
            raise RuntimeError(f"{server} MCP returned an invalid tool result")
        return result
