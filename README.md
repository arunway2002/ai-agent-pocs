# AI agent proofs of concept

Multi-agent workflows that run on your own computer, with small local models from [Ollama](https://ollama.com/). No cloud account and no API key are needed. All company data is made up.

![The expense audit in the web page](docs/images/expense_audit.png)

## What is in this repository

| Folder | Domain | What it shows |
|---|---|---|
| [`finance_expense_audit`](finance_expense_audit) | Finance | Checks expense claims against a policy: limits, duplicates, private purchases, and a claim that tries to trick the AI |
| [`finance_budget_variance`](finance_budget_variance) | Finance | Explains why costs differ from the budget, and says so when no document gives the reason |
| [`supply_chain_delay`](supply_chain_delay) | Supply chain | Compares the options for a late shipment and follows the company playbook |
| [`rag_pipelines`](rag_pipelines) | Learning | Questions about PDF and text files (RAG), step by step in single files |
| [`workflow_basics`](workflow_basics) | Learning | The smallest useful LangGraph workflow |

The first three share the same parts:

| Folder | Content |
|---|---|
| [`agent_core`](agent_core) | The five agents, the document search and the connection to Ollama |
| [`database`](database) | PostgreSQL tables, example data and connection |
| [`backend`](backend) | FastAPI server with live progress and an audit log |
| [`ui`](ui) | Web page in React |
| [`tests`](tests) | Automatic tests that need no model |
| [`docs`](docs) | [Architecture](docs/ARCHITECTURE.md) and [test steps](docs/TESTING.md) |

## How it works

```mermaid
flowchart LR
  person["Person<br/>chooses a case"] --> investigator["Investigator<br/>calls MCP tools"]
  investigator --> librarian["Librarian<br/>searches the policies"]
  librarian --> specialist["Specialist<br/>narrow questions"]
  specialist --> analyst["Analyst<br/>reasons and recommends"]
  analyst --> reviewer{"Reviewer<br/>fixed rules"}
  reviewer -- "problems, once" --> analyst
  reviewer --> decision["Person<br/>accepts or declines"]
```

A small model makes mistakes. For this reason calculations are done in the tools, the reviewer uses fixed rules, and a person makes the decision.

## Models and disk space

| Model | Job | Size on disk |
|---|---|---|
| `llama3.2` (3B) | Tools, reasoning and writing | 2.0 GB |
| `nomic-embed-text` | Document search | 274 MB |

The PostgreSQL image with the pgvector extension needs about 700 MB more.

Everything runs on a Mac with 8 GB of memory, if other large programs are closed. For another model, start the server with `CHAT_MODEL=<name>`. It must support tools in Ollama. Run `python evaluate.py` afterwards, because a smaller model can give worse answers.

## Start

You need [Ollama](https://ollama.com/download), [Docker Desktop](https://www.docker.com/products/docker-desktop/), Python 3.11 or newer, and Node.js 22 or newer. Start the Ollama app and Docker Desktop first.

**1. Settings.** Copy the example, then open `.env` and write a password of your choice after `POSTGRES_PASSWORD=`. Git ignores this file. Skip this step if you already have a `.env` file.

```bash
cp -n .env.example .env
```

**2. Models and packages.**

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
npm --prefix ui install
npm --prefix ui run build
```

**3. Database.** The second command creates the tables and loads the example data.

```bash
docker compose up -d --wait
python -m database.setup
```

**4. Server.**

```bash
uvicorn backend.main:app --port 8010
```

Open http://localhost:8010. The interactive API page is at http://localhost:8010/docs.

Then follow the [test steps](docs/TESTING.md). To stop the database, run `docker compose stop`. The data stays.

## Add a use case

1. Copy the folder `supply_chain_delay` and give it a new name.
2. Add its tables to `database/schema.sql` and its example data to `database/setup.py`.
3. Change the Markdown document in `knowledge`, the tools in `mcp_server.py` and the rules in `use_case.py`.
4. Add it to `backend/registry.py`, and its expected decisions to `evaluate.py`.

## Limits

- The examples are small. Many documents need a search index and access rights.
- There is no login. The server only answers on your own computer.
- Nothing is paid, booked or ordered. The decision is only saved in the history.

More projects: [data and AI architecture proofs of concept](https://github.com/arunway2002/data-ai-architecture-pocs).
