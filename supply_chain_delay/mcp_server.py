"""MCP tools for late shipments. They only read data.

Try them without the agents: npx @modelcontextprotocol/inspector python -m supply_chain_delay.mcp_server
"""
import json
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

SHIPMENTS = {s["id"]: s for s in json.loads(
    (Path(__file__).parent / "data" / "shipments.json").read_text(encoding="utf-8"))}
server = MCPServer("late-shipments", log_level="WARNING")


def _shipment(shipment_id):
    if shipment_id not in SHIPMENTS:
        raise ToolError(f"Shipment {shipment_id} does not exist")
    return SHIPMENTS[shipment_id]


@server.tool()
def get_shipment(shipment_id: str) -> dict:
    """Get one late shipment: material, supplier and days late. Example id: S-501."""
    shipment = _shipment(shipment_id)
    return {k: shipment[k] for k in ("id", "material", "supplier", "days_late", "dangerous_goods")}


@server.tool()
def get_affected_orders(shipment_id: str) -> dict:
    """List the customer orders that become late because of a shipment, with their penalties."""
    return {"orders": [{**o, "penalty": o["days_late"] * o["penalty_per_day"]}
                       for o in _shipment(shipment_id)["orders"]]}


@server.tool()
def compare_options(shipment_id: str) -> dict:
    """Compare the cost of waiting, air freight and a local supplier, and say what is possible."""
    shipment = _shipment(shipment_id)
    penalty = sum(o["days_late"] * o["penalty_per_day"] for o in shipment["orders"])
    air = not shipment["dangerous_goods"]
    return {"currency": "EUR", "options": [
        {"option": "wait", "possible": True, "on_time": False,
         "extra_cost": 0, "penalties": penalty, "total_cost": penalty},
        {"option": "air_freight", "possible": air, "on_time": True,
         "extra_cost": shipment["air_freight_cost"], "penalties": 0,
         "total_cost": shipment["air_freight_cost"]},
        {"option": "local_supplier", "possible": True, "on_time": True,
         "extra_cost": shipment["local_supplier_cost"], "penalties": 0,
         "total_cost": shipment["local_supplier_cost"]}]}


if __name__ == "__main__":
    server.run()
