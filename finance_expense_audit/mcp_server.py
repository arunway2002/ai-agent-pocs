"""MCP tools for expense claims. They only read data.

Try them without the agents: npx @modelcontextprotocol/inspector python -m finance_expense_audit.mcp_server
"""
import json
from datetime import date
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

CLAIMS = {c["id"]: c for c in json.loads(
    (Path(__file__).parent / "data" / "claims.json").read_text(encoding="utf-8"))}
RATES = {"EUR": 1.0, "GBP": 1.15, "USD": 0.92, "PLN": 0.23}  # Made-up monthly rates
HOTEL_LIMITS = {"Munich": 200, "London": 200, "Paris": 200}
SEVERITY = ["approve", "ask_employee", "reject"]
server = MCPServer("expense-claims", log_level="WARNING")


def _claim(claim_id):
    if claim_id not in CLAIMS:
        raise ToolError(f"Claim {claim_id} does not exist")
    claim = CLAIMS[claim_id]
    return {**claim, "amount_eur": round(claim["amount"] * RATES[claim["currency"]], 2)}


@server.tool()
def get_claim(claim_id: str) -> dict:
    """Get one expense claim, with the amount in EUR. Example id: C-101."""
    return _claim(claim_id)


@server.tool()
def find_duplicates(claim_id: str) -> dict:
    """Find earlier claims for the same expense: same employee, date, category and amount."""
    claim = _claim(claim_id)
    same = ("employee", "date", "category", "amount", "currency")
    return {"duplicates": [c["id"] for c in CLAIMS.values() if c["id"] < claim_id
                           and all(c[k] == claim[k] for k in same)]}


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
        limit = HOTEL_LIMITS.get(claim["city"], 150)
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
