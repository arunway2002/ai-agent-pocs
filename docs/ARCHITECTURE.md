# Architecture

## Overview

Everything runs on one computer.

```mermaid
flowchart LR
  person["Person"] --> ui["Web page<br/>React"]
  ui -- "REST, live progress" --> api["Server<br/>FastAPI"]
  api --> agents["Five agents<br/>LangGraph"]
  agents -- "MCP" --> tools["Three MCP servers<br/>read-only tools"]
  agents --> search["Document search"]
  agents --> ollama["Ollama<br/>llama3.2"]
  search --> embed["Ollama<br/>nomic-embed-text"]
  subgraph postgres["PostgreSQL 16 in Docker"]
    data[("Business data")]
    vectors[("Policy sections<br/>pgvector")]
    log[("Audit log")]
  end
  tools -- "read only" --> data
  search --> vectors
  api --> log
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
  split --> vectors[("Vectors in<br/>PostgreSQL")]
  case["Text of the case"] --> compare["Most similar<br/>sections"]
  question["Search question<br/>of the model"] --> compare
  vectors --> compare
  compare --> join["Sections for<br/>the agents"]
  findings["Rules named by<br/>the tools"] --> join
```

Each section has an id, such as EX-7, so every answer can name its source. The vectors are stored in the table `rag.sections`. A section is only sent to the embedding model again if its text or the model changes. The search uses the cosine distance of pgvector.

Search by meaning can miss a section. For this reason, rules that a tool result refers to are always added.

## Data model

One database has one schema for each topic. The full definition is in [`database/schema.sql`](../database/schema.sql).

### Expense audit, schema `expense`

```mermaid
erDiagram
  EXCHANGE_RATES ||--o{ CLAIMS : "converts"
  HOTEL_LIMITS |o..o{ CLAIMS : "limits by city"
  CLAIMS {
    text id PK
    text employee
    date date
    date submitted
    text category
    text city
    numeric amount
    char currency FK
    integer nights
    boolean receipt
    boolean pre_approval
    text_array guests
    text description
    text status "open or paid"
  }
  EXCHANGE_RATES {
    char currency PK
    numeric rate_to_eur
  }
  HOTEL_LIMITS {
    text city PK
    integer limit_eur
  }
```

A city without its own limit uses 150 EUR, so there is no foreign key between claims and hotel limits.

### Budget variance, schema `budget`

```mermaid
erDiagram
  ACCOUNTS ||--o{ POSTINGS : "has"
  ACCOUNTS {
    text account PK
    text name
    text owner
    integer monthly_budget
  }
  POSTINGS {
    text month PK
    text account PK, FK
    text vendor PK
    integer amount
  }
```

### Late shipments, schema `supply`

```mermaid
erDiagram
  SHIPMENTS ||--o{ ORDERS : "delays"
  SHIPMENTS {
    text id PK
    text material
    text supplier
    integer days_late
    boolean dangerous_goods
    integer air_freight_cost
    integer local_supplier_cost
  }
  ORDERS {
    text id PK
    text shipment_id FK
    text customer
    boolean key_account
    integer days_late
    integer penalty_per_day
  }
```

### Search and audit log, schemas `rag` and `agents`

```mermaid
erDiagram
  RUNS ||--o{ RUN_STEPS : "has"
  RUNS {
    bigint id PK
    text use_case
    text item_id
    text model
    text status "running, waiting, decided or failed"
    timestamptz started_at
    timestamptz finished_at
    text recommendation
    text human_decision "accepted or declined"
    text comment
    timestamptz decided_at
  }
  RUN_STEPS {
    bigint run_id PK, FK
    integer step PK
    text agent
    text text
    jsonb data "tool input and result, or answer"
  }
  SECTIONS {
    text use_case PK
    text id PK
    text title
    text text
    text fingerprint
    vector embedding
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
| PostgreSQL for everything | Business data, vectors and audit log need only one database | Docker needs memory next to the model |
| Exact vector search | Finds the best sections, and works with every embedding model | Many documents need an index, such as HNSW |

## Safety

- Tools only read data. They use read-only transactions, so PostgreSQL refuses a change.
- The database password is only in `.env`, which Git ignores. The database only accepts connections from this computer.
- Text in a claim is treated as data. Only the specialist reads the description of a claim, and it can only answer one narrow question. The analyst never sees it, and the reviewer enforces the findings of the tools. Claim C-107 tests this.
- A tool call for another case is refused.
- The server has no login. It listens on this computer only and refuses other host names.
- A person makes every decision, and the decision is final in the log.

## A cloud version

These parts would change in Azure. This version has not been built.

| Local | Azure |
|---|---|
| Ollama | Microsoft Foundry models |
| FastAPI and MCP servers | Azure Container Apps |
| PostgreSQL in Docker | Azure Database for PostgreSQL, which supports pgvector |
| No login | Microsoft Entra ID |
