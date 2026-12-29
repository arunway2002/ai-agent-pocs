"""Document search (RAG): Markdown sections as chunks, embeddings in PostgreSQL with pgvector."""
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from database.connection import connect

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
    def __init__(self, use_case, folder):
        self.use_case = use_case
        self.sections = load_sections(folder)

    async def update(self):
        """Store the sections in the database. Only new or changed text needs the model."""
        def fingerprint(section):
            text = json.dumps([llm.EMBED_MODEL, section.title, section.text])
            return hashlib.sha256(text.encode()).hexdigest()

        with connect() as db:
            stored = {row["id"]: row["fingerprint"] for row in db.execute(
                "SELECT id, fingerprint FROM rag.sections WHERE use_case = %s", [self.use_case])}
        changed = [s for s in self.sections if stored.get(s.id) != fingerprint(s)]
        removed = list(stored.keys() - {s.id for s in self.sections})
        if not changed and not removed:
            return
        vectors = changed and await llm.embed([f"{s.title}. {s.text}" for s in changed],
                                              "search_document")
        with connect() as db:
            db.execute("DELETE FROM rag.sections WHERE use_case = %s AND id = ANY(%s)",
                       [self.use_case, removed + [s.id for s in changed]])
            db.cursor().executemany(
                "INSERT INTO rag.sections (use_case, id, title, text, fingerprint, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s::vector)",
                [(self.use_case, s.id, s.title, s.text, fingerprint(s), _vector(v))
                 for s, v in zip(changed, vectors, strict=True)])

    async def search(self, queries, pinned=(), excluded=(), limit=4):
        """Best sections for several questions, in turn, so that one vague question cannot win.

        Pinned sections are always included, because a tool result refers to them. Excluded
        sections are left out, because a tool already showed that they play no role.
        """
        await self.update()
        vectors = await llm.embed(queries, "search_query")
        with connect(read_only=True) as db:
            # <=> is the cosine distance of pgvector: 0 means the same direction
            rows = db.execute(
                """SELECT s.id, q.number, 1 - (s.embedding <=> q.vector::vector) AS score
                   FROM rag.sections s
                   CROSS JOIN unnest(%s::text[]) WITH ORDINALITY AS q (vector, number)
                   WHERE s.use_case = %s AND s.id <> ALL(%s::text[])
                   ORDER BY row_number() OVER (
                       PARTITION BY q.number ORDER BY s.embedding <=> q.vector::vector, s.id), q.number""",
                [[_vector(v) for v in vectors], self.use_case, list(excluded)]).fetchall()
        scores = {}
        for row in rows:
            scores[row["id"]] = max(row["score"], scores.get(row["id"], -1))
        order = [s.id for s in self.sections if s.id in pinned] + [row["id"] for row in rows]
        by_id = {s.id: s for s in self.sections}
        return [{**asdict(by_id[i]), "score": round(scores[i], 3), "pinned": i in pinned}
                for i in list(dict.fromkeys(order))[:max(limit, len(pinned))]]


def _vector(numbers):
    return "[" + ",".join(map(str, numbers)) + "]"
