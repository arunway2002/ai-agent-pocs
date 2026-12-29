"""REST API for the web page.

    uvicorn backend.main:app --port 8010
"""
import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field

from agent_core import llm
from agent_core.graph import run

from .registry import USE_CASES
from .store import RunStore

ROOT = Path(__file__).parents[1]


@asynccontextmanager
async def lifespan(app):
    path = Path(os.getenv("DATABASE", ROOT / "output" / "runs.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    app.state.store = RunStore(path)
    app.state.busy = asyncio.Lock()  # One run at a time, so that a small computer can cope
    yield


app = FastAPI(title="AI agent proofs of concept", lifespan=lifespan)
# There is no login, so only pages opened on this computer may use the API
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


class RunRequest(BaseModel):
    use_case: str
    item_id: str


class Decision(BaseModel):
    decision: Literal["accepted", "declined"]
    comment: str = Field("", max_length=500)


class Question(BaseModel):
    use_case: str
    question: str = Field(min_length=3, max_length=300)


def find_case(key):
    if key not in USE_CASES:
        raise HTTPException(404, "Unknown use case")
    return USE_CASES[key]


@app.get("/api/health")
async def health():
    """Shows whether Ollama runs and the two models are installed."""
    wanted = [llm.CHAT_MODEL, llm.EMBED_MODEL]
    try:
        installed = await llm.installed_models()
    except Exception:
        return {"ready": False, "problem": "Ollama does not answer. Start the Ollama app."}
    missing = [m for m in wanted if m not in installed and f"{m}:latest" not in installed]
    if missing:
        return {"ready": False, "problem": f"Run: ollama pull {missing[0]}"}
    return {"ready": True, "chat_model": llm.CHAT_MODEL, "embedding_model": llm.EMBED_MODEL}


@app.get("/api/use-cases")
def use_cases():
    return [{"key": c.key, "title": c.title, "domain": c.domain, "question": c.question,
             "item_name": c.item_name, "items": c.items()} for c in USE_CASES.values()]


@app.post("/api/runs")
async def start_run(request: RunRequest):
    """Run the agents. The answer is a stream with one JSON object per line."""
    case = find_case(request.use_case)
    if request.item_id not in {item["id"] for item in case.items()}:
        raise HTTPException(404, "Unknown case")
    if app.state.busy.locked():
        raise HTTPException(409, "Another run is active. Wait until it is finished.")
    store = app.state.store

    async def stream():
        async with app.state.busy:
            async for event in steps():
                yield json.dumps(event) + "\n"

    async def steps():
        events, status, run_id = [], "failed", None
        try:
            run_id = store.start(case.key, request.item_id, llm.CHAT_MODEL)
            yield {"agent": "start", "run_id": run_id}
            async for event in run(case, request.item_id):
                events.append(event)
                if event["agent"] == "result":
                    status = "waiting"  # For the decision of a person
                    store.finish(run_id, status, events)
                yield event
        except Exception:
            logging.exception("Run failed")
            yield {"agent": "error", "text": "The run failed. Is Ollama running? "
                   "The server log has the details."}
        finally:  # Also when the browser is closed halfway
            if run_id and status == "failed":
                store.finish(run_id, status, events)

    return StreamingResponse(stream(), media_type="application/x-ndjson")


@app.get("/api/runs")
def runs():
    return app.state.store.latest()


@app.get("/api/runs/{run_id}")
def one_run(run_id: int):
    found = app.state.store.get(run_id)
    if not found:
        raise HTTPException(404, "Unknown run")
    return found


@app.post("/api/runs/{run_id}/decision")
def decide(run_id: int, decision: Decision):
    """Save the decision of a person. Nothing else happens: no payment and no order."""
    if not app.state.store.decide(run_id, decision.decision, decision.comment):
        raise HTTPException(409, "This run is not waiting for a decision")
    return app.state.store.get(run_id)


@app.post("/api/ask")
async def ask(request: Question):
    """Plain RAG: answer a question from the documents of one use case, with the sources."""
    case = find_case(request.use_case)
    sections = await case.index.search([request.question], limit=3)
    rules = "\n".join(f"{s['id']} {s['title']}: {s['text']}" for s in sections)
    answer = await llm.answer_text([
        {"role": "system", "content": "Answer the question in one to three sentences. Use only the "
         "documents. If they do not contain the answer, say: The documents do not answer this."},
        {"role": "user", "content": f"Documents:\n{rules}\n\nQuestion: {request.question}"}])
    return {"answer": answer, "sections": sections}


if (ROOT / "ui" / "dist").exists():  # The built web page
    app.mount("/", StaticFiles(directory=ROOT / "ui" / "dist", html=True))
