# Workflow basics

`customer_support_workflow.py` is the smallest example: one step sorts a customer message (technical, billing or general), and the next step writes an answer.

It uses the packages of the RAG examples:

```bash
cd workflow_basics
python3 -m venv .venv
source .venv/bin/activate
pip install -r ../rag_pipelines/requirements.txt
python customer_support_workflow.py
```
