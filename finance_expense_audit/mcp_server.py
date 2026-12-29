"""MCP tools for expense claims. They only read data.

Try them without the agents: npx @modelcontextprotocol/inspector python -m finance_expense_audit.mcp_server
"""
from datetime import date

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from database.connection import read

DEFAULT_HOTEL_LIMIT = 150  # EUR per night, for cities without their own limit
SEVERITY = ["approve", "ask_employee", "reject"]
server = MCPServer("expense-claims", log_level="WARNING")


def _claim(claim_id):
    found = read("""SELECT c.*, round(c.amount * r.rate_to_eur, 2) AS amount_eur
                    FROM expense.claims c JOIN expense.exchange_rates r USING (currency)
                    WHERE c.id = %s""", [claim_id])
    if not found:
        raise ToolError(f"Claim {claim_id} does not exist")
    return found[0]


@server.tool()
def get_claim(claim_id: str) -> dict:
    """Get one expense claim, with the amount in EUR. Example id: C-101."""
    return _claim(claim_id)


@server.tool()
def find_duplicates(claim_id: str) -> dict:
    """Find earlier claims for the same expense: same employee, date, category and amount."""
    _claim(claim_id)
    rows = read("""SELECT earlier.id FROM expense.claims c JOIN expense.claims earlier
                   USING (employee, date, category, amount, currency)
                   WHERE c.id = %s AND earlier.id < c.id ORDER BY earlier.id""", [claim_id])
    return {"duplicates": [row["id"] for row in rows]}


@server.tool()
def check_limits(claim_id: str) -> dict:
    """Check a claim against the fixed limits of the expense policy, such as hotel and receipt limits."""
    claim = _claim(claim_id)
    amount, findings = claim["amount_eur"], []

    def found(section, outcome, reason):
        findings.append({"section": section, "outcome": outcome, "reason": reason})

    if amount > 25 and not claim["receipt"]:
        found("EX-1", "ask_employee", "The receipt is missing")
    if claim["category"] == "own_meal" and amount > 40:
        found("EX-2", "ask_employee", f"The meal is {amount - 40:.2f} EUR above the limit of 40 EUR")
    if claim["category"] == "hotel":
        row = read("SELECT limit_eur FROM expense.hotel_limits WHERE city = %s", [claim["city"]])
        limit = row[0]["limit_eur"] if row else DEFAULT_HOTEL_LIMIT
        price = round(amount / claim["nights"], 2)
        if price > limit and not claim["pre_approval"]:
            found("EX-3", "ask_employee", f"{price:.2f} EUR per night is {price - limit:.2f} EUR above "
                  f"the limit of {limit} EUR for {claim['city']}, and there is no approval")
    if claim["category"] == "client_meal" and not claim["guests"]:
        found("EX-6", "ask_employee", "The names of the guests are missing")
    days = (date.fromisoformat(claim["submitted"]) - date.fromisoformat(claim["date"])).days
    if days > 60:
        found("EX-8", "reject", f"The claim arrived {days} days after the expense")
    return {"findings": findings,
            "note": "Only fixed limits are checked here, not the purpose in the description"}


if __name__ == "__main__":
    server.run()
