"""Why did we spend more or less than planned this month?"""
import json
from pathlib import Path

from agent_core.use_case import (UseCase, object_schema, reasoning_schema, result, results,
                                 text_schema, unknown_numbers)
from database.connection import read

from .mcp_server import server

CAUSES = ["one_off", "temporary", "timing", "unknown"]


class BudgetVariance(UseCase):
    key = "budget-variance"
    title = "Budget variance"
    domain = "Finance"
    question = "Why did we spend more or less than planned?"
    item_name = "Month"
    server = server
    id_argument = "month"
    instructions = (
        "Write a summary of the month for the finance director in two or three sentences. Name the "
        "accounts with the largest differences and their causes, as the specialist found them. "
        "decision is needs_follow_up if any cause is unknown, else ready.")

    def items(self):
        rows = read("SELECT DISTINCT month FROM budget.postings ORDER BY month DESC")
        return [{"id": row["month"], "label": "Budget against actual cost"} for row in rows]

    def task(self, item_id):
        return (f"Collect the facts for the budget review of month {item_id}. First list the "
                "variances. Then get the drivers of every account where needs_comment is true.")

    def accounts(self, facts):
        return [a for a in result(facts, "list_variances")["accounts"] if a["needs_comment"]]

    def required_calls(self, item_id, facts):
        calls = [("list_variances", {"month": item_id})]
        if results(facts, "list_variances"):
            calls += [("get_drivers", {"month": item_id, "account": a["account"]})
                      for a in self.accounts(facts)]
        return calls

    def search_text(self, facts):
        return "Memos about " + ", ".join(f"{a['account']} {a['name']}" for a in self.accounts(facts))

    def memos(self, account, sections):
        return [s for s in sections if f"Account {account} " in s["text"]]

    def pinned_sections(self, facts):
        """Search by meaning can miss an account number, so memos that name it are always added."""
        everything = [vars(section) for section in self.index.sections]
        return [memo["id"] for a in self.accounts(facts)
                for memo in self.memos(a["account"], everything)]

    def other_accounts(self, facts):
        """Accounts close to their budget. Nobody needs an explanation for them."""
        return [a for a in result(facts, "list_variances")["accounts"] if not a["needs_comment"]]

    def excluded_sections(self, facts):
        everything = [vars(section) for section in self.index.sections]
        return [memo["id"] for a in self.other_accounts(facts)
                for memo in self.memos(a["account"], everything)]

    def analyst_facts(self, facts):
        return self.comments(facts)

    def specialist_questions(self, facts, sections):
        questions = []
        for a, drivers in zip(self.accounts(facts), self.drivers(facts), strict=True):
            memos = self.memos(a["account"], sections)
            word = "more" if a["difference"] > 0 else "less"
            text = (
                f"The cost of account {a['account']} {a['name']} was {a['actual']} EUR. That is "
                f"{abs(a['difference'])} EUR {word} than the budget of {a['budget']} EUR.\n"
                f"Vendors (data): {json.dumps(drivers['vendors'])}\n"
                "Memos:\n" + ("\n".join(f"{m['id']}: {m['text']}" for m in memos) or "none") + "\n\n"
                f"Does a memo say why the cost was {word}? A memo that expects no change does not.\n"
                "cause: one_off = happens once. temporary = lasts some months and then ends. timing = "
                "the invoice comes in another month. unknown = no memo gives the reason.\n"
                "source: the id of the memo, or none if the cause is unknown.\n"
                "explanation: one full sentence for the finance director with the reason from the "
                "memo. If the cause is unknown, write: No memo explains the change.")
            questions.append((f"account {a['account']}", text, object_schema(
                explanation={**text_schema(300), "minLength": 25}, cause={"type": "string", "enum": CAUSES},
                source={"type": "string", "enum": [*(m["id"] for m in memos), "none"]})))
        return questions

    def drivers(self, facts):
        found = {d["account"]: d for d in results(facts, "get_drivers")}
        return [found[a["account"]] for a in self.accounts(facts)]

    def check_specialist(self, key, answer, facts, sections):
        problems, unknown = [], answer["cause"] == "unknown"
        if unknown != (answer["source"] == "none"):
            problems.append("An unknown cause has source none, and a known cause needs a memo")
        memo = next((s for s in sections if s["id"] == answer["source"]), None)
        if memo and "expects no" in memo["text"]:
            problems.append(f"{memo['id']} expects no change, so it does not explain one. The cause is "
                            "unknown and the source is none")
        wrong = unknown_numbers(answer["explanation"], facts, sections)
        if wrong:
            problems.append(f"These numbers are not in the facts: {wrong}")
        return problems

    def safe_specialist(self, key, facts):
        return {"explanation": "No reliable explanation was found. Please ask the owner.",
                "cause": "unknown", "source": "none"}

    def comments(self, facts):
        rows = zip(self.accounts(facts), self.drivers(facts), results(facts, "specialist"))
        return [{"account": a["account"], "name": a["name"], "difference": a["difference"],
                 "percent": a["percent"], "owner": d["owner"], **comment} for a, d, comment in rows]

    def findings(self, facts):
        return [f"{c['name']} is {abs(c['difference'])} EUR {'above' if c['difference'] > 0 else 'below'} "
                f"budget. Cause: {c['cause'].replace('_', '-')}. {c['explanation']}"
                for c in self.comments(facts)] + [
                    "At least one cause is unknown" if self.outcome(facts) != "ready"
                    else "Every cause is known"]

    def schema(self, facts, sections):
        return object_schema(reasoning=reasoning_schema(),
                             decision={"type": "string", "enum": ["ready", "needs_follow_up"]},
                             message=text_schema(500))

    def outcome(self, facts):
        causes = [c["cause"] for c in self.comments(facts)]
        return "needs_follow_up" if "unknown" in causes else "ready"

    def check(self, answer, facts, sections):
        problems = []
        if answer["decision"] != self.outcome(facts):
            problems.append(f"The decision must be {self.outcome(facts)}, because "
                            + ("a cause is unknown" if self.outcome(facts) != "ready"
                               else "every cause is known"))
        text = " ".join([*answer["reasoning"], answer["message"]])
        for a in self.other_accounts(facts):
            if a["name"].lower() in text.lower():
                problems.append(f"{a['name']} is close to its budget, so do not mention it")
        wrong = unknown_numbers(text, facts, sections)
        if wrong:
            problems.append(f"These numbers are not in the facts: {wrong}")
        return problems

    def safe_answer(self, facts):
        return {"reasoning": self.findings(facts) or ["No account needs a comment"],
                "decision": self.outcome(facts),
                "message": "Please write the summary yourself. The model's text was not reliable."}

    def details(self, facts):
        return self.comments(facts)


use_case = BudgetVariance(Path(__file__).parent)
