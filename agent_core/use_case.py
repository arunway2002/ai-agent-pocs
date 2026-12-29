"""What a use case must provide. The agents in graph.py are the same for all use cases."""
import json
import re
from pathlib import Path

from .rag import Index


class UseCase:
    key = title = domain = question = item_name = ""
    server = None          # The MCP server object
    id_argument = ""       # The tool argument that holds the id of the case
    instructions = ""      # What the analyst must decide

    def __init__(self, folder):
        self.folder = Path(folder)
        self.index = Index(self.folder / "knowledge")

    def data(self, name):
        return json.loads((self.folder / "data" / name).read_text(encoding="utf-8"))

    def items(self):
        """The cases the user can choose: [{"id": ..., "label": ...}]"""
        raise NotImplementedError

    def task(self, item_id):
        """What the investigator is asked to do."""
        raise NotImplementedError

    def required_calls(self, item_id, facts):
        """Tool calls that must have happened. Rules add the ones that the model forgot."""
        raise NotImplementedError

    def search_text(self, facts):
        """A search question built from the facts, next to the one written by the model."""
        raise NotImplementedError

    def pinned_sections(self, facts):
        """Ids of rules that the tool results refer to. The librarian always adds them."""
        return []

    def excluded_sections(self, facts):
        """Ids of rules that the tools checked without a finding. This keeps the prompt short."""
        return []

    def specialist_questions(self, facts, sections):
        """Optional: narrow questions that need language understanding, as (key, text, schema).

        A small model answers one narrow question much better than a long list of questions.
        """
        return []

    def check_specialist(self, key, answer, facts, sections):
        """Problems with one specialist answer, empty if it is fine."""
        return []

    def safe_specialist(self, key, facts):
        """Used when the specialist's answer is refused twice."""
        raise NotImplementedError

    def findings(self, facts):
        """Short sentences that the analyst must respect."""
        return []

    def analyst_facts(self, facts):
        """The facts that the analyst sees. Less text means fewer mistakes of a small model."""
        return facts

    def schema(self, facts, sections):
        """JSON schema of the analyst's answer. It must contain decision and reasoning."""
        raise NotImplementedError

    def check(self, answer, facts, sections):
        """Rules of the reviewer. Returns a list of problems, empty if the answer is fine."""
        raise NotImplementedError

    def details(self, facts):
        """Optional: rows for a table under the result."""
        return []

    def safe_answer(self, facts):
        """Used when the model's answer is refused twice. Built from rules only."""
        raise NotImplementedError


def results(facts, tool):
    return [fact["result"] for fact in facts if fact["tool"] == tool]


def result(facts, tool):
    return results(facts, tool)[0]


def unknown_numbers(text, facts, sections):
    """Numbers in the text that appear in no fact and no section, so the model made them up."""
    known = _numbers(json.dumps(facts)) | _numbers(" ".join(s["text"] for s in sections))
    return sorted(n for n in _numbers(text) if n > 10 and n not in known
                  and not any(abs(n - k) < 0.5 for k in known))


def _numbers(text):
    text = re.sub(r"\b[A-Z]{1,3}-\d+\b", " ", text)       # Ids such as EX-1
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)       # 1,000 -> 1000
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)}


def text_schema(max_length=400):
    return {"type": "string", "maxLength": max_length}


def reasoning_schema():
    return {"type": "array", "items": {**text_schema(300), "minLength": 20},
            "minItems": 2, "maxItems": 4}


def sources_schema(sections):
    return {"type": "array", "items": {"type": "string", "enum": [s["id"] for s in sections]},
            "minItems": 1, "maxItems": 3, "uniqueItems": True}


def object_schema(**properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}
