"""MCP tools for late shipments. They only read data.

Try them without the agents: npx @modelcontextprotocol/inspector python -m supply_chain_delay.mcp_server
"""
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from database.connection import read

server = MCPServer("late-shipments", log_level="WARNING")


def _shipment(shipment_id):
    found = read("SELECT * FROM supply.shipments WHERE id = %s", [shipment_id])
    if not found:
        raise ToolError(f"Shipment {shipment_id} does not exist")
    return found[0]


def _orders(shipment_id):
    return read("""SELECT id AS "order", customer, key_account, days_late, penalty_per_day,
                          days_late * penalty_per_day AS penalty
                   FROM supply.orders WHERE shipment_id = %s ORDER BY id""", [shipment_id])


@server.tool()
def get_shipment(shipment_id: str) -> dict:
    """Get one late shipment: material, supplier and days late. Example id: S-501."""
    shipment = _shipment(shipment_id)
    return {k: shipment[k] for k in ("id", "material", "supplier", "days_late", "dangerous_goods")}


@server.tool()
def get_affected_orders(shipment_id: str) -> dict:
    """List the customer orders that become late because of a shipment, with their penalties."""
    _shipment(shipment_id)
    return {"orders": _orders(shipment_id)}


@server.tool()
def compare_options(shipment_id: str) -> dict:
    """Compare the cost of waiting, air freight and a local supplier, and say what is possible."""
    shipment = _shipment(shipment_id)
    penalty = sum(o["penalty"] for o in _orders(shipment_id))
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
