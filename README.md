# SchemaLens
SchemaLens solves text-to-SQL on large databases by treating the schema as a graph. It finds relevant tables via semantic search, walks the graph to discover necessary join tables, and passes the minimal subgraph to an LLM — not the entire schema.
