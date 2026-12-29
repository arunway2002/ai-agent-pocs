# Late shipment

**Question:** a shipment is late. What should we do?

The agents recommend to wait, to use air freight, or to buy from a local supplier.

| Part | Content |
|---|---|
| `data/shipments.json` | Three made-up shipments with the customer orders that depend on them |
| `knowledge/delivery_playbook.md` | Seven rules, SD-1 to SD-7 |
| `mcp_server.py` | Tools: `get_shipment`, `get_affected_orders`, `compare_options` |
| `use_case.py` | Instructions for the agents and the checks of the reviewer |

## Who decides what

- **Tools** calculate the cost of each option, with the penalties for late orders.
- **The model** applies the playbook and explains the recommendation to the planner.
- **The reviewer** calculates the right option as well, and refuses another one.

## Shipments to try

| Shipment | Expected | Why |
|---|---|---|
| S-501 | Wait | The penalties cost less than the other options |
| S-502 | Air freight | It costs a little more than waiting, but a key account is affected |
| S-503 | Local supplier | Air freight is not possible for dangerous goods |
