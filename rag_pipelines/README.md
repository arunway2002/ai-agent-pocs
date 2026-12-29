# RAG pipelines

Three learning examples in single files. RAG means that the program first searches your documents and then lets the model answer from what it found.

| File | What it shows |
|---|---|
| `pdf_question_answering.py` | Questions about a PDF. Uses the chat model for the search as well |
| `pdf_chat.py` | The same questions with a separate embedding model for the search |
| `finance_multi_agent_rag.py` | A router sends each question to a journal, tax or general agent. Each agent has its own documents |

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

Start this folder with its own virtual environment, because it uses other packages than the main project. The scripts read the documents from the current folder.

```bash
cd rag_pipelines
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python finance_multi_agent_rag.py
```

Try: *Which account do I use for a software subscription above $1,000?*

## Limits

- The router uses fixed keywords, not a model.
- The documents are loaded into memory at each start.
- There are no automatic tests.
