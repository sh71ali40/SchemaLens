"""
Ingestion script: populates Chroma store (CHROMA_STORE_PATH2) with
table/column embeddings and builds the table relationship graph.

Run once (or whenever the schema JSON changes):
    python ingest.py
"""

import json
import ast
from collections import defaultdict

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

from config import DATABASE_JSON_PATH, CHROMA_STORE_PATH2
from graph_utils import save_graph, save_graph_text, ensure_bidirectional


def load_schema(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_documents(schema: dict) -> list[Document]:
    """One Document per column, text = '<table>.<column>: <description>'."""
    docs = []
    for table_name, info in schema.items():
        columns = info.get("columns", {})
        # columns may be stored as a string (ast-encoded dict) or real dict
        if isinstance(columns, str):
            try:
                columns = ast.literal_eval(columns)
            except Exception:
                columns = {}
        for col_name, col_desc in columns.items():
            text = f"{table_name}.{col_name}: {col_desc}"
            docs.append(Document(
                page_content=text,
                metadata={"table": table_name, "column": col_name}
            ))
    return docs


def build_graph(schema: dict) -> dict:
    """Build an undirected adjacency graph from FK relations."""
    graph = defaultdict(set)
    for table_name, info in schema.items():
        graph.setdefault(table_name, set())
        relations = info.get("relations", [])
        if isinstance(relations, str):
            try:
                relations = ast.literal_eval(relations)
            except Exception:
                relations = []
        for rel in relations:
            ref = rel.get("references", "")          # e.g. "dbo.User.Id"
            referenced_table = ".".join(ref.split(".")[:2])  # "dbo.User"
            if referenced_table:
                graph[table_name].add(referenced_table)
                graph[referenced_table].add(table_name)
    return ensure_bidirectional(dict(graph))


def main():
    print("Loading schema …")
    schema = load_schema(DATABASE_JSON_PATH)
    print(f"  {len(schema)} tables found")

    # ── Build & save graph ──────────────────────────────────────────────────
    print("Building relationship graph …")
    graph = build_graph(schema)
    save_graph(graph)
    save_graph_text(graph)
    print(f"  Graph saved ({len(graph)} nodes)")

    # ── Build documents ─────────────────────────────────────────────────────
    print("Building column documents …")
    docs = build_documents(schema)
    print(f"  {len(docs)} column documents created")

    # ── Embed & store in Chroma ─────────────────────────────────────────────
    print("Loading embedding model …")
    embedding = HuggingFaceEmbeddings(model_name="multi-qa-mpnet-base-cos-v1")

    print(f"Storing in Chroma at {CHROMA_STORE_PATH2} …")
    db = Chroma.from_documents(
        documents=docs,
        embedding=embedding,
        persist_directory=CHROMA_STORE_PATH2,
    )
    print(f"  Stored {db._collection.count()} documents")
    print("Done.")


if __name__ == "__main__":
    main()
