
from prompts import EXPAND_QUERY_PROMPT
import spacy
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.cluster import AgglomerativeClustering


nlp = spacy.load("en_core_web_sm")

# Load a lightweight sentence embedding model
embedder = SentenceTransformer("all-MiniLM-L6-v2")


 

def decompose_query(query: str, max_clusters: int = 5, min_cluster_size: int = 1):
    """
    Decompose a complex natural-language query into semantically distinct sub-queries.

    Args:
        query (str): The user's natural language query.
        max_clusters (int): Maximum number of semantic groups to form.
        min_cluster_size (int): Minimum number of items per cluster.

    Returns:
        List[str]: List of sub-queries representing distinct semantic goals.
    """

    # Step 1: Split query into candidate phrases (noun chunks and sentences)
    doc = nlp(query)
    candidates = set()

    for sent in doc.sents:
        candidates.add(sent.text.strip())

    for chunk in doc.noun_chunks:
        if len(chunk.text.strip()) > 3:
            candidates.add(chunk.text.strip())

    candidates = list(candidates)
    if len(candidates) <= 1:
        return candidates

    # Step 2: Compute embeddings
    embeddings = embedder.encode(candidates)

    # Step 3: Cluster by semantic similarity
    n_clusters = min(max_clusters, len(candidates))
    clustering = AgglomerativeClustering(
        n_clusters=n_clusters, metric="cosine", linkage="average"
    )
    labels = clustering.fit_predict(embeddings)

    # Step 4: Merge candidates in each cluster into one meaningful subquery
    subqueries = []
    for label in sorted(set(labels)):
        cluster_texts = [candidates[i] for i in range(len(candidates)) if labels[i] == label]
        merged = ", ".join(cluster_texts)
        subqueries.append(merged)

    # Step 5: Clean up short or redundant subqueries
    final_subqueries = [
        sq.strip() for sq in subqueries if len(sq.strip().split()) > min_cluster_size
    ]

    return final_subqueries


