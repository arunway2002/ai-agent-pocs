"""The only file that talks to the local models, through Ollama."""
import json
import os

import ollama

CHAT_MODEL = os.getenv("CHAT_MODEL", "llama3.2")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
OPTIONS = {"temperature": 0, "seed": 1, "num_ctx": 6144}


async def choose_tools(messages, tools):
    """Let the model pick tools. Returns a list of (name, arguments)."""
    reply = await ollama.AsyncClient(timeout=180).chat(
        CHAT_MODEL, messages, tools=tools, think=False, options=OPTIONS)
    return [(call.function.name, dict(call.function.arguments))
            for call in reply.message.tool_calls or []]


async def answer_json(messages, schema):
    """Ollama only lets the model write text that fits the JSON schema."""
    reply = await ollama.AsyncClient(timeout=180).chat(
        CHAT_MODEL, messages, format=schema, think=False,
        options={**OPTIONS, "num_predict": 900})
    return json.loads(reply.message.content)


async def answer_text(messages):
    reply = await ollama.AsyncClient(timeout=180).chat(
        CHAT_MODEL, messages, think=False, options={**OPTIONS, "num_predict": 300})
    return reply.message.content.strip()


async def embed(texts, kind):
    """kind is search_document or search_query. The nomic model needs this prefix."""
    reply = await ollama.AsyncClient(timeout=180).embed(
        EMBED_MODEL, [f"{kind}: {text}" for text in texts])
    return reply.embeddings


async def installed_models():
    reply = await ollama.AsyncClient(timeout=5).list()
    return [model.model for model in reply.models]
