"""REST API for the web page.

    uvicorn backend.main:app --port 8010
"""
import asyncio
import json
import logging
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent_core import llm
from agent_core.graph import run
from database.connection import problem, read

from . import store
from .registry import USE_CASES

ROOT = Path(__file__).parents[1]
busy = asyncio.Lock()  # One run at a time, so that a small computer can cope
app = FastAPI(title="AI agent proofs of concept")
# There is no login, so only pages opened on this computer may use the API
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.exception_handler(psycopg.Error)
async def database_error(request, error):
    logging.error("Database error: %s", error)
    return JSONResponse({"detail": problem(error)}, 503)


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
    """Shows whether PostgreSQL and Ollama are ready."""
    try:
        read("SELECT 1 FROM expense.claims LIMIT 1")
    except psycopg.Error as error:
        return {"ready": False, "problem": problem(error)}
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
    if busy.locked():
        raise HTTPException(409, "Another run is active. Wait until it is finished.")

    async def stream():
        async with busy:
            async for event in steps():
                yield json.dumps(event) + "\n"

    async def steps():
        run_id, finished = None, False
        try:
            run_id = store.start(case.key, request.item_id, llm.CHAT_MODEL)
            yield {"agent": "start", "run_id": run_id}
            step = 0
            async for event in run(case, request.item_id):
                step += 1
                store.add_step(run_id, step, event)
                if event["agent"] == "result":  # Now it waits for the decision of a person
                    store.finish(run_id, "waiting", event["answer"]["decision"])
                    finished = True
                yield event
        except psycopg.Error as error:
            logging.exception("Run failed")
            yield {"agent": "error", "text": problem(error)}
        except Exception:
            logging.exception("Run failed")
            yield {"agent": "error", "text": "The run failed. Is Ollama running? "
                   "The server log has the details."}
        finally:  # Also when the browser is closed halfway
            if run_id and not finished:
                store.finish(run_id, "failed")

    return StreamingResponse(stream(), media_type="application/x-ndjson")


@app.get("/api/runs")
def runs():
    return store.latest()


@app.get("/api/runs/{run_id}")
def one_run(run_id: int):
    found = store.get(run_id)
    if not found:
        raise HTTPException(404, "Unknown run")
    return found


@app.post("/api/runs/{run_id}/decision")
def decide(run_id: int, decision: Decision):
    """Save the decision of a person. Nothing else happens: no payment and no order."""
    if not store.decide(run_id, decision.decision, decision.comment):
        raise HTTPException(409, "This run is not waiting for a decision")
    return store.get(run_id)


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
