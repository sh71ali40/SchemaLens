# SchemaLens

SchemaLens is a semantic schema retrieval engine for natural-language-to-SQL pipelines. Given a plain-English question, it identifies the exact database tables and columns needed to answer it — without you having to know the schema upfront.

It is designed to sit **between a user's question and an LLM SQL generator**: instead of feeding the entire database schema to the LLM (which is expensive and noisy), SchemaLens returns only the relevant slice of the schema, dramatically improving SQL generation accuracy and reducing token cost.

---

## How It Works

```
User Question
      │
      ▼
┌─────────────────────┐
│  Query Decomposer   │  Splits the question into semantic sub-queries
│  (spaCy + SBERT)    │  using NLP noun chunks + agglomerative clustering
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│   Vector Search     │  Each sub-query is embedded with
│   (Chroma + SBERT)  │  multi-qa-mpnet-base-cos-v1 and matched
│                     │  against column-level embeddings in ChromaDB
└────────┬────────────┘
         │  (retrieved tables + columns)
         ▼
┌─────────────────────┐
│   Graph Expander    │  BFS traversal over the FK relationship graph
│   (BFS over JSON)   │  adds intermediate/bridge tables so JOINs are
│                     │  always complete
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│   FK Enrichment     │  Detects foreign-key columns by naming convention
│                     │  and appends referenced Id columns automatically
└────────┬────────────┘
         │
         ▼
  { tables: [...], table_columns: { ... } }
```

### Key components

| File | Responsibility |
|---|---|
| `ingest.py` | One-time setup: embeds every column into ChromaDB and saves the FK graph |
| `database_retriever.py` | Core retrieval pipeline (`find_tables`) |
| `query_utils.py` | Decomposes a query into focused sub-queries |
| `graph_utils.py` | Loads/saves the FK graph; BFS expansion utilities |
| `prompts.py` | LLM prompt templates (schema enrichment, query expansion, SQL validation) |
| `config.py` | All file paths and credentials |
| `app.py` | Example entry point |

---

## Prerequisites

- Python 3.10+
- A virtual environment (recommended)
- SQL Server ODBC Driver 17 (only needed if using the live DB connection)
- The schema JSON file at the path set in `config.py`

---

## Installation

```bash
# 1. Clone the repo
git clone <repo-url>
cd SchemaLens

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux / macOS

# 3. Install dependencies
pip install langchain-community langchain-core chromadb \
            sentence-transformers spacy scikit-learn
python -m spacy download en_core_web_sm
```

---

## Configuration

Edit `config.py` before first use:

```python
# Path to your schema JSON (see format below)
DATABASE_JSON_PATH = "G:/project/dataset/store_llm_description.json"

# Where ChromaDB stores the column embeddings
CHROMA_STORE_PATH2 = "G:/project/chroma_store2"

# Where the FK graph files are stored
GRAPH_PATH       = "G:/project/chroma_store/table_graph.pkl"
GRAPH_TEXT_PATH  = "G:/project/chroma_store/table_graph_text.txt"

# Optional: SQL Server connection (only needed for live query execution)
DB_CONN_STRING = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=.;DATABASE=MyDB;UID=user;PWD=password;"
)
```

---

## Schema JSON Format

The schema JSON is a dictionary keyed by `schema.TableName`. Each entry has:

```json
{
  "dbo.Order": {
    "description": "Stores customer purchase orders.",
    "columns": {
      "Id":             "Primary key.",
      "UserId":         "FK to dbo.User.Id.",
      "SubmitDateTime": "When the order was placed.",
      "Price":          "Total order amount."
    },
    "relations": [
      { "foreignKey": "UserId", "references": "dbo.User.Id" }
    ]
  }
}
```

The `relations` array drives the FK graph used for JOIN-path expansion.

---

## First-Time Setup — Ingestion

Run the ingestion script **once** (and again whenever the schema changes):

```bash
python ingest.py
```

This will:
1. Parse every table and column from the schema JSON
2. Create one embedding document per column: `"dbo.Order.UserId: FK to dbo.User.Id."`
3. Store all embeddings in ChromaDB at `CHROMA_STORE_PATH2`
4. Build the bidirectional FK relationship graph and save it to `GRAPH_PATH` / `GRAPH_TEXT_PATH`

Expected output:
```
Loading schema …
  11 tables found
Building relationship graph …
  Graph saved (11 nodes)
Building column documents …
  46 column documents created
Loading embedding model …
Storing in Chroma at G:/project/chroma_store2 …
  Stored 46 documents
Done.
```

---

## Usage

### As a library

```python
from database_retriever import find_tables

result = find_tables("what were the top 10 product colors purchased by each role last week")
print(result)
# {
#   "tables": ["dbo.Order", "dbo.OrderDetail", "dbo.Product", "dbo.ProductColor",
#              "dbo.Role", "dbo.User", "dbo.UserRole"],
#   "table_columns": {
#     "dbo.Order":        ["Id", "UserId", "SubmitDateTime", "Price", ...],
#     "dbo.OrderDetail":  ["OrderId", "ProductId", "ColorId"],
#     ...
#   }
# }
```

The returned object is ready to be serialised and injected into an LLM prompt as a focused schema context.

### As a script

Edit the `query` variable in `app.py` and run:

```bash
python app.py
```

---

## Output Format

`find_tables` returns a dictionary with two keys:

| Key | Type | Description |
|---|---|---|
| `tables` | `list[str]` | All tables needed to answer the question (directly matched + bridge tables added by BFS) |
| `table_columns` | `dict[str, list[str]]` | For each table, the specific columns that are relevant (including FK columns) |

---

## Typical Integration Pattern

```
User Question
      │
      ▼
SchemaLens.find_tables(question)
      │  { tables, table_columns }
      ▼
Build focused schema string
      │
      ▼
LLM (Groq / OpenAI / etc.) → SQL query
      │
      ▼
(Optional) SQL validation with validate_prompt in prompts.py
      │
      ▼
Execute against SQL Server
```

---

## Notes

- Re-run `ingest.py` any time you add or modify tables in the schema JSON.
- The FK graph expansion depth is controlled by the `max_depth` parameter in `find_tables` (default `7`). Lower it if you want fewer bridge tables.
- The number of candidate columns retrieved per sub-query is controlled by `k=4` in `db.similarity_search`. Increase it for broader schemas.
- The deprecated `HuggingFaceEmbeddings` and `Chroma` warnings can be silenced by migrating to `langchain-huggingface` and `langchain-chroma` packages — the API is identical.
SchemaLens solves text-to-SQL on large databases by treating the schema as a graph. It finds relevant tables via semantic search, walks the graph to discover necessary join tables, and passes the minimal subgraph to an LLM — not the entire schema.
