# Multi-agent examples with LangGraph

Four small learning examples that run on your own computer with [Ollama](https://ollama.com/). No cloud account or API key is needed, and the company data is made up.

| File | What it shows |
|---|---|
| `customer_support_workflow.py` | Two steps in a graph: sort a customer message, then write an answer |
| `pdf_question_answering.py` | Questions about a PDF. Uses the chat model for the search as well |
| `pdf_chat.py` | The same questions with a separate embedding model for the search |
| `finance_multi_agent_rag.py` | A router sends each question to a journal, tax or general agent. Each agent has its own documents |

## How the finance example works

```mermaid
flowchart LR
  question["Question"] --> router{"Router<br/>keywords"}
  router --> journal["Journal agent"]
  router --> tax["Tax agent"]
  router --> general["General agent"]
  journal --> answer["Answer from the<br/>documents found"]
  tax --> answer
  general --> answer
```

## Run

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python finance_multi_agent_rag.py
```

Try: *Which account do I use for a software subscription above $1,000?*

## Limits

- The router uses fixed keywords, not a model.
- The documents are loaded into memory at each start.
- There are no automatic tests. For tested projects, see my [data and AI proofs of concept](https://github.com/arunway2002/finance_pocs).
