# Architecture

## Overview

Everything runs on one computer.

```mermaid
flowchart LR
  person["Person"] --> ui["Web page<br/>React"]
  ui -- "REST, live progress" --> api["Server<br/>FastAPI"]
  api --> agents["Five agents<br/>LangGraph"]
  agents -- "MCP" --> tools["Three MCP servers<br/>read-only tools"]
  tools --> data[("Business data<br/>JSON")]
  agents --> search["Document search"]
  search --> docs[("Policies<br/>Markdown")]
  agents --> ollama["Ollama<br/>llama3.2"]
  search --> embed["Ollama<br/>nomic-embed-text"]
  api --> log[("Audit log<br/>SQLite")]
```

## The five agents

| Agent | Uses | Job |
|---|---|---|
| Investigator | Model and MCP tools | Collects the facts. Rules add a tool call that the model forgets, and refuse a call for another case |
| Librarian | Model and search | Writes a search question and finds the matching policy sections |
| Specialist | Model | Answers one narrow question at a time, for example: is this purchase private? |
| Analyst | Model | Reasons in short steps, recommends a decision and names the sources |
| Reviewer | Fixed rules | Checks decision, sources and numbers. Sends a wrong answer back once |

If the second answer is wrong as well, the result comes from the fixed rules, and the page says so.

## One run

```mermaid
sequenceDiagram
  actor P as Person
  participant S as Server
  participant A as Agents
  participant M as MCP tools
  participant O as Ollama
  P->>S: Run the agents for a case
  S->>A: Start
  A->>O: Which tools are needed?
  A->>M: Call the tools
  M-->>A: Facts
  A->>O: Search the policies
  A->>O: Narrow questions
  A->>O: Recommend a decision
  A->>A: Check with fixed rules
  Note over A,O: If there are problems, the analyst answers once more
  A-->>S: Every step, live
  S-->>P: Steps and recommendation
  P->>S: Accept or decline
  S->>S: Save in the audit log
```

## Document search (RAG)

```mermaid
flowchart LR
  file["Markdown file"] --> split["One part<br/>per section"]
  split --> vectors["Vectors<br/>in memory"]
  case["Text of the case"] --> compare["Most similar<br/>sections"]
  question["Search question<br/>of the model"] --> compare
  vectors --> compare
  compare --> join["Sections for<br/>the agents"]
  findings["Rules named by<br/>the tools"] --> join
```

Each section has an id, such as EX-7, so every answer can name its source. Search by meaning can miss a section. For this reason, rules that a tool result refers to are always added.

## Data in the audit log

```mermaid
erDiagram
  RUNS {
    integer id PK
    text use_case
    text item_id
    text model
    text status "running, waiting, decided or failed"
    text started_at
    text events "all steps as JSON"
    text human_decision "accepted or declined"
    text comment
    text decided_at
  }
```

## Decisions

| Decision | Reason | Disadvantage |
|---|---|---|
| Small local model | Private data stays on the computer, and there are no costs | Slower and less reliable than a large model |
| Tools calculate, the model explains | Small models are weak at arithmetic | Every new rule needs code |
| Reviewer without a model | A small model should not judge its own work | It finds wrong decisions, sources and numbers, but not every badly written sentence |
| MCP for the tools | Other MCP programs can use the same tools | The agents run the servers in their own process, which is simple but not separated |
| One run at a time | 8 GB of memory is enough | Not made for many users |
| Search in memory | No database to install | Only for small documents |

## Safety

- Tools only read data.
- Text in a claim is treated as data. Even if it misleads the model, the reviewer enforces the findings of the tools. Claim C-107 tests this.
- A tool call for another case is refused.
- The server has no login. It listens on this computer only and refuses other host names.
- A person makes every decision, and the decision is final in the log.

## A cloud version

These parts would change in Azure. This version has not been built.

| Local | Azure |
|---|---|
| Ollama | Microsoft Foundry models |
| Search in memory | Azure AI Search |
| FastAPI and MCP servers | Azure Container Apps |
| SQLite | Azure Database for PostgreSQL |
| No login | Microsoft Entra ID |
