"""MCP tools for budget and actual costs. They only read data.

Try them without the agents: npx @modelcontextprotocol/inspector python -m finance_budget_variance.mcp_server
"""
import json
from collections import Counter
from pathlib import Path
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

DATA = json.loads((Path(__file__).parent / "data" / "budget.json").read_text(encoding="utf-8"))
MONTHS = sorted({p["month"] for p in DATA["postings"]})
Account = Literal[tuple(DATA["accounts"])]  # The tool schema lists the accounts for the model
server = MCPServer("budget-variance", log_level="WARNING")


def _vendors(month, account):
    totals = Counter()
    for posting in DATA["postings"]:
        if (posting["month"], posting["account"]) == (month, account):
            totals[posting["vendor"]] += posting["amount"]
    return totals


def _check_month(month):
    if month not in MONTHS:
        raise ToolError(f"No data for {month}. Available: {', '.join(MONTHS)}")


@server.tool()
def list_variances(month: str) -> dict:
    """Compare budget and actual cost of every account in a month. Example month: 2026-11."""
    _check_month(month)
    rows = []
    for account, budget in DATA["budget"].items():
        actual = _vendors(month, account).total()
        difference = actual - budget
        percent = round(100 * difference / budget, 1)
        rows.append({"account": account, "name": DATA["accounts"][account], "budget": budget,
                     "actual": actual, "difference": difference, "percent": percent,
                     "needs_comment": abs(difference) >= 5000 and abs(percent) >= 10})
    return {"month": month, "currency": "EUR", "accounts": rows,
            "accounts_to_explain": [r["account"] for r in rows if r["needs_comment"]]}


@server.tool()
def get_drivers(month: str, account: Account) -> dict:
    """Show which vendors caused the change of one account since the month before.

    account is one account number, such as "6100". For more accounts, call the tool again.
    """
    _check_month(month)
    now = _vendors(month, account)
    position = MONTHS.index(month)
    before = _vendors(MONTHS[position - 1], account) if position else None
    return {"account": account, "name": DATA["accounts"][account], "owner": DATA["owners"][account],
            "vendors": [{"vendor": v, "amount": now[v],
                         "previous_month": before[v] if before is not None else None}
                        for v in sorted(set(now) | set(before or {}))]}


if __name__ == "__main__":
    server.run()
