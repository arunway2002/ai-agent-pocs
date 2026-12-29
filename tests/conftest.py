"""The tests replace the local model, so they need no Ollama and finish in seconds."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from agent_core import llm  # noqa: E402


class FakeModel:
    """Calls no tools, and gives the prepared answers in order."""

    def __init__(self):
        self.answers = []
        self.tool_calls = []
        self.prompts = []

    async def choose_tools(self, messages, tools):
        return self.tool_calls.pop(0) if self.tool_calls else []

    async def answer_json(self, messages, schema):
        self.prompts.append(messages[-1]["content"])
        if "question" in schema["properties"]:  # The librarian
            return {"question": "Which rule applies?"}
        return self.answers.pop(0)

    async def answer_text(self, messages):
        self.prompts.append(messages[-1]["content"])
        return "A short answer."

    async def embed(self, texts, kind):
        """Texts that share words get similar vectors."""
        vectors = []
        for text in texts:
            vector = [0.01] * 256
            for word in re.findall(r"[a-z]{4,}", text.lower()):
                vector[sum(ord(c) * (i + 1) for i, c in enumerate(word)) % 256] += 1
            vectors.append(vector)
        return vectors

    async def installed_models(self):
        return ["llama3.2:latest", "nomic-embed-text:latest"]


@pytest.fixture
def model(monkeypatch):
    fake = FakeModel()
    for name in ("choose_tools", "answer_json", "answer_text", "embed", "installed_models"):
        monkeypatch.setattr(llm, name, getattr(fake, name))
    return fake
