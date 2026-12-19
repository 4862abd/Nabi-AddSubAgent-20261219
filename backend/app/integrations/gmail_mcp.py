import asyncio
from pathlib import Path
import sys
from typing import Any, Literal

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.integrations.oauth import TOKEN_PATH


GmailTool = Literal["search_mail", "read_mail", "send_mail"]


class GmailMcpError(Exception):
    def __init__(self, dispatched: bool) -> None:
        super().__init__("Gmail MCP 도구 처리에 실패했습니다.")
        self.dispatched = dispatched


async def _call(tool: GmailTool, arguments: dict[str, Any]) -> dict[str, Any]:
    if not TOKEN_PATH.is_file():
        raise GmailMcpError(False)
    backend_dir = Path(__file__).resolve().parents[2]
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.integrations.gmail_google_server"],
        cwd=str(backend_dir),
    )
    dispatched = False
    try:
        with anyio.fail_after(30 if tool == "send_mail" else 60):
            async with stdio_client(server) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    dispatched = True
                    result = await session.call_tool(tool, arguments=arguments)
                    if result.isError or not isinstance(result.structuredContent, dict):
                        raise GmailMcpError(dispatched)
                    data = result.structuredContent
    except Exception as exc:
        raise GmailMcpError(dispatched) from exc
    return data


async def call_gmail_tool(tool: GmailTool, arguments: dict[str, Any]) -> dict[str, Any]:
    if tool not in {"search_mail", "read_mail", "send_mail"}:
        raise GmailMcpError(False)
    if sys.platform != "win32":
        return await _call(tool, arguments)

    # The server's asyncio loop can be a selector loop on Windows.
    # Run the child process on a loop that supports asynchronous subprocesses.
    def run_windows() -> dict[str, Any]:
        with asyncio.Runner(loop_factory=asyncio.ProactorEventLoop) as runner:
            return runner.run(_call(tool, arguments))

    return await anyio.to_thread.run_sync(run_windows)
