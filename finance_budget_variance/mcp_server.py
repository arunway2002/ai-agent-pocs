"""MCP tools for budget and actual costs. They only read data.

Try them without the agents: npx @modelcontextprotocol/inspector python -m finance_budget_variance.mcp_server
"""
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from database.connection import read

server = MCPServer("budget-variance", log_level="WARNING")


def _check_month(month):
    months = [r["month"] for r in read("SELECT DISTINCT month FROM budget.postings ORDER BY month")]
    if month not in months:
        raise ToolError(f"No data for {month}. Available: {', '.join(months)}")
    position = months.index(month)
    return months[position - 1] if position else None


@server.tool()
def list_variances(month: str) -> dict:
    """Compare budget and actual cost of every account in a month. Example month: 2026-11."""
    _check_month(month)
    rows = read("""
        WITH actual AS (
            SELECT a.account, a.name, a.monthly_budget AS budget,
                   coalesce(sum(p.amount), 0)::integer AS actual
            FROM budget.accounts a
            LEFT JOIN budget.postings p ON p.account = a.account AND p.month = %s
            GROUP BY a.account)
        SELECT *, actual - budget AS difference,
               round(100.0 * (actual - budget) / budget, 1) AS percent
        FROM actual ORDER BY account""", [month])
    for row in rows:
        row["needs_comment"] = abs(row["difference"]) >= 5000 and abs(row["percent"]) >= 10
    return {"month": month, "currency": "EUR", "accounts": rows,
            "accounts_to_explain": [r["account"] for r in rows if r["needs_comment"]]}


@server.tool()
def get_drivers(month: str, account: str) -> dict:
    """Show which vendors caused the change of one account since the month before.

    account is one account number, such as "6100". For more accounts, call the tool again.
    """
    before = _check_month(month)
    found = read("SELECT account, name, owner FROM budget.accounts WHERE account = %s", [account])
    if not found:
        accounts = read("SELECT account FROM budget.accounts ORDER BY account")
        raise ToolError(f"Account {account} does not exist. Available: "
                        + ", ".join(row["account"] for row in accounts))
    vendors = read("""
        SELECT vendor, coalesce(sum(amount) FILTER (WHERE month = %(now)s), 0)::integer AS amount,
               CASE WHEN %(before)s::text IS NOT NULL
                    THEN coalesce(sum(amount) FILTER (WHERE month = %(before)s), 0)::integer
               END AS previous_month
        FROM budget.postings
        WHERE account = %(account)s AND month IN (%(now)s, %(before)s)
        GROUP BY vendor ORDER BY vendor""", {"now": month, "before": before, "account": account})
    return {**found[0], "vendors": vendors}


if __name__ == "__main__":
    server.run()
