"""The MCP servers, in the same process and as separate programs over stdio."""
import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters, stdio_client

from backend.registry import USE_CASES

ROOT = Path(__file__).parents[1]
CALLS = [("finance_expense_audit", "expense-audit", "find_duplicates", {"claim_id": "C-103"}, "C-098"),
         ("finance_budget_variance", "budget-variance", "list_variances", {"month": "2026-11"}, "18500"),
         ("supply_chain_delay", "supply-chain-delay", "compare_options", {"shipment_id": "S-502"}, "6800")]


async def call(target, tool, arguments):
    async with Client(target) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        reply = await client.call_tool(tool, arguments)
        return names, reply.is_error, reply.content[0].text


@pytest.mark.parametrize("folder, key, tool, arguments, expected", CALLS)
def test_tools_over_stdio(folder, key, tool, arguments, expected):
    program = stdio_client(StdioServerParameters(
        command=sys.executable, args=["-m", f"{folder}.mcp_server"], cwd=ROOT, env=dict(os.environ)))
    names, is_error, text = asyncio.run(call(program, tool, arguments))
    assert tool in names and not is_error
    assert expected in json.dumps(json.loads(text))


@pytest.mark.parametrize("key, tool, arguments, message", [
    ("expense-audit", "get_claim", {"claim_id": "C-999"}, "does not exist"),
    ("budget-variance", "list_variances", {"month": "2020-01"}, "No data"),
    ("budget-variance", "get_drivers", {"month": "2026-11", "account": "1"}, "Available: 6100"),
    ("supply-chain-delay", "get_shipment", {"shipment_id": "S-999"}, "does not exist")])
def test_wrong_ids_give_a_clear_error(key, tool, arguments, message):
    _, is_error, text = asyncio.run(call(USE_CASES[key].server, tool, arguments))
    assert is_error and message in text
