"""A shipment is late. What should we do?"""
import re
from pathlib import Path

from agent_core.use_case import (UseCase, object_schema, reasoning_schema, result, sources_schema,
                                 text_schema, unknown_numbers)
from database.connection import read

from .mcp_server import server


class SupplyChainDelay(UseCase):
    key = "supply-chain-delay"
    title = "Late shipment"
    domain = "Supply chain"
    question = "A shipment is late. What should we do?"
    item_name = "Shipment"
    server = server
    id_argument = "shipment_id"
    instructions = (
        "Choose one option for the late shipment. Look only at options where possible is true. Find "
        "the one with the lowest total_cost. If an affected order belongs to a key account, an option "
        "that is on time is better when it costs at most 20 percent more than the cheapest. Name the "
        "rules you used as sources. The message tells the planner in one or two sentences which "
        "option to choose, why, and its total cost in EUR.")

    def items(self):
        return [{"id": s["id"], "label": f"{s['material']} from {s['supplier']}, {s['days_late']} days late"}
                for s in read("SELECT * FROM supply.shipments ORDER BY id")]

    def task(self, item_id):
        return (f"Collect the facts for late shipment {item_id}: read the shipment, list the "
                "affected orders, and compare the options.")

    def required_calls(self, item_id, facts):
        return [(tool, {"shipment_id": item_id})
                for tool in ("get_shipment", "get_affected_orders", "compare_options")]

    def search_text(self, facts):
        shipment = result(facts, "get_shipment")
        key = self.key_accounts(facts)
        return (f"How to choose an option for late {shipment['material']}"
                + (" for a key account" if key else " with the lowest total cost"))

    def key_accounts(self, facts):
        orders = result(facts, "get_affected_orders")["orders"]
        return [o["customer"] for o in orders if o["key_account"]]

    def excluded_sections(self, facts):
        return [] if self.key_accounts(facts) else ["SD-2"]

    def findings(self, facts):
        """The arithmetic for the playbook. The model still has to apply the rules."""
        options = result(facts, "compare_options")["options"]
        possible = [o for o in options if o["possible"]]
        cheapest = min(possible, key=lambda o: o["total_cost"])
        found = [f"{o['option']} is not possible, because these are dangerous goods"
                 for o in options if not o["possible"]]
        found.append(f"The cheapest possible option is {cheapest['option']}, with a total cost of "
                     f"{cheapest['total_cost']} EUR")
        for o in possible:
            if o is not cheapest:
                more = round(100 * (o["total_cost"] / cheapest["total_cost"] - 1))
                found.append(f"{o['option']} has a total cost of {o['total_cost']} EUR, {more} percent "
                             f"more, and is {'on time' if o['on_time'] else 'late'}")
        names = self.key_accounts(facts)
        return found + [f"A key account is affected: {', '.join(names)}. Use SD-2" if names
                        else "Only normal customers are affected. Use SD-1"]

    def schema(self, facts, sections):
        options = [o["option"] for o in result(facts, "compare_options")["options"]]
        return object_schema(reasoning=reasoning_schema(),
                             decision={"type": "string", "enum": options},
                             sources=sources_schema(sections), message=text_schema(300))

    def best(self, facts):
        """The option that the playbook asks for, and the reason."""
        options = [o for o in result(facts, "compare_options")["options"] if o["possible"]]
        cheapest = min(options, key=lambda o: o["total_cost"])
        if self.key_accounts(facts):
            on_time = [o for o in options if o["on_time"]
                       and o["total_cost"] <= 1.2 * cheapest["total_cost"]]
            if on_time:
                return (min(on_time, key=lambda o: o["total_cost"]), "SD-2",
                        "a key account is affected, and this option is on time and at most 20 "
                        "percent more expensive than the cheapest")
        return cheapest, "SD-1", "it is the possible option with the lowest total cost"

    def check(self, answer, facts, sections):
        best, source, reason = self.best(facts)
        problems = []
        if answer["decision"] != best["option"]:
            problems.append(f"The playbook ({source}) asks for {best['option']}, because {reason}")
        elif str(best["total_cost"]) not in answer["message"].replace(",", ""):
            problems.append(f"The message must name the total cost of {best['total_cost']} EUR")
        if answer["decision"] == best["option"]:
            text = answer["message"].lower()
            if source not in answer["sources"]:
                problems.append(f"Name {source} as a source, because {reason}")
            if source == "SD-2" and re.search(
                    r"(has|is|with|because of) (it is )?the (lowest|cheapest)", text):
                problems.append(f"{best['option']} is not the cheapest option. It is chosen because "
                                "it is on time for the key account")
            if not best["penalties"] and "penalt" in text:
                problems.append("This option is on time, so do not mention penalties")
        if not self.key_accounts(facts) and re.search(
                r"(?<!no )(?<!not a )key account", answer["message"], re.I):
            problems.append("The message mentions a key account, but none is affected")
        wrong = unknown_numbers(" ".join([*answer["reasoning"], answer["message"]]),
                                [*facts, self.findings(facts)], sections)
        if wrong:
            problems.append(f"These numbers are not in the facts: {wrong}")
        return problems

    def safe_answer(self, facts):
        best, source, reason = self.best(facts)
        return {"decision": best["option"], "sources": [source],
                "reasoning": [f"Chosen by the rules, because {reason}"],
                "message": f"Choose {best['option'].replace('_', ' ')}. The total cost is "
                           f"{best['total_cost']} EUR."}


use_case = SupplyChainDelay(Path(__file__).parent)
