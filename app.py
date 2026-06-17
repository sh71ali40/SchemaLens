from database_retriever import find_tables
import time
import json


query = "what was the top 10 product color that purchase by each role last week"

expanded_tables = find_tables(query)
print(json.dumps(expanded_tables, indent=4))

print("----------------------------------------------------------------")
 