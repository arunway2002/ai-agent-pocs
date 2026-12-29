"""Small RAG search: Markdown sections as chunks, embeddings in memory, cosine similarity."""
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from . import llm


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    text: str


def load_sections(folder):
    """Every heading such as '## EX-1 Receipts' starts a section that can be cited by its id."""
    sections = []
    for path in sorted(Path(folder).glob("*.md")):
        for part in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
            heading, _, body = part.partition("\n")
            section_id, _, title = heading.partition(" ")
            sections.append(Section(section_id, title.strip(), " ".join(body.split())))
    return sections


class Index:
    def __init__(self, folder):
        self.sections = load_sections(folder)
        self.vectors = None

    async def search(self, queries, pinned=(), excluded=(), limit=4):
        """Best sections for several questions, in turn, so that one vague question cannot win.

        Pinned sections are always included, because a tool result refers to them. Excluded
        sections are left out, because a tool already showed that they play no role.
        """
        if self.vectors is None:
            texts = [f"{s.title}. {s.text}" for s in self.sections]
            self.vectors = _normalise(await llm.embed(texts, "search_document"))
        questions = _normalise(await llm.embed(queries, "search_query"))
        scores = questions @ self.vectors.T
        order = [i for i, section in enumerate(self.sections) if section.id in pinned]
        order += np.argsort(-scores, axis=1, kind="stable").T.flatten().tolist()
        order = [i for i in order if self.sections[i].id not in excluded]
        best = list(dict.fromkeys(order))[:max(limit, len(pinned))]
        return [{**asdict(self.sections[i]), "score": round(float(scores[:, i].max()), 3),
                 "pinned": self.sections[i].id in pinned} for i in best]


def _normalise(vectors):
    array = np.array(vectors, dtype=float)
    return array / np.linalg.norm(array, axis=1, keepdims=True)
