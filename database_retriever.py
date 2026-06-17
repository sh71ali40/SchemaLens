import json
from collections import defaultdict

from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from config import CHROMA_STORE_PATH2
from graph_utils import load_graph, load_graph_text, get_intermediate_tables
from query_utils import decompose_query

embedding = HuggingFaceEmbeddings(model_name="multi-qa-mpnet-base-cos-v1")
db = Chroma(persist_directory=CHROMA_STORE_PATH2, embedding_function=embedding)


# -------------------------------------------------------
# Load ALL columns for a given table
# -------------------------------------------------------
def load_all_columns_for_table(table_name):
    results = db._collection.get(
        where={"table": table_name},
        include=["documents", "metadatas"]
    )

    columns = []
    for meta in results.get("metadatas", []):
        col = meta.get("column")
        if col:
            columns.append(col)

    return columns


# -------------------------------------------------------
# Detect whether a column is a foreign key to another table
# -------------------------------------------------------
def is_foreign_key(col_name, table_names):
    """
    Detect FK based on naming conventions.
    Handles schema names: dbo.Table → matches TableId
    """
    col_lower = col_name.lower()

    for table in table_names:
        base_table = table.split('.')[-1].lower()
        if col_lower == base_table + "id":
            return True
        if col_lower == base_table.rstrip('s') + "id":
            return True
        if col_lower.endswith("_id") and base_table in col_lower:
            return True

    return False


# -------------------------------------------------------
# Get referenced column name
# -------------------------------------------------------
def get_referenced_column(col_name, table_names):
    """
    Return referenced column for a foreign key, usually "Id".
    """
    if is_foreign_key(col_name, table_names):
        return "Id"
    return None


# -------------------------------------------------------
# MAIN FUNCTION
# -------------------------------------------------------
def find_tables(query):
    graph_text = load_graph_text()
    subqueries = decompose_query(query)

    table_columns = defaultdict(set)
    retrieved_tables = set()

    # -------------------------------------
    # Step 1: Retrieve relevant columns
    # -------------------------------------
    for subquery in subqueries:
        results = db.similarity_search(subquery, k=4)

        for r in results:
            table = r.metadata["table"]
            column = r.metadata["column"]

            retrieved_tables.add(table)
            table_columns[table].add(column)

    retrieved_tables = list(retrieved_tables)

    # Load graph and expand
    graph = load_graph()
    expanded_tables = get_intermediate_tables(
        retrieved_tables,
        graph,
        max_depth=7
    )

    expanded_set = set(expanded_tables)

    # -------------------------------------
    # Step 2: Add ALL columns for intermediate tables
    # -------------------------------------
    for table in expanded_tables:
        if table not in table_columns:
            all_cols = load_all_columns_for_table(table)
            for c in all_cols:
                table_columns[table].add(c)

    # -------------------------------------
    # Step 3: Add implied foreign-key columns and referenced columns
    # -------------------------------------
    for table in expanded_set:
        all_cols = load_all_columns_for_table(table)
        for col in all_cols:
            if is_foreign_key(col, expanded_set):
                # add FK column in source table
                table_columns[table].add(col)

                # add referenced column in target table
                ref_col = get_referenced_column(col, expanded_set)
                # find target table name
                for t in expanded_set:
                    base_table = t.split('.')[-1].lower()
                    if col.lower().startswith(base_table):
                        table_columns[t].add(ref_col)

    # Convert sets to lists
    table_columns = {tbl: list(cols) for tbl, cols in table_columns.items()}

    return {
        "tables": expanded_tables,
        "table_columns": table_columns
    }
