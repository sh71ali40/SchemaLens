from config import GRAPH_TEXT_PATH
from config import GRAPH_PATH
import pickle
from collections import defaultdict, deque
import json
from typing import Dict, Set, List, Tuple



def load_graph():
    """Load the saved table graph from disk."""
    with open(GRAPH_PATH, "r", encoding="utf-8") as g:
        graph = json.load(g)
    # Convert lists back to sets for easy traversal
    return {k: set(v) for k, v in graph.items()}


def bfs_find_path(graph, start, end, max_depth=3):
    """Find the shortest path between two tables using BFS."""
    visited = set([start])
    queue = deque([[start]])

    while queue:
        path = queue.popleft()
        node = path[-1]

        if node == end:
            return path

        if len(path) > max_depth:
            continue

        for neighbor in graph.get(node, []):
            if neighbor not in visited:
                visited.add(neighbor)
                new_path = list(path)
                new_path.append(neighbor)
                queue.append(new_path)

    return None
 
def save_graph(graph):
    serializable_graph = {k: list(v) for k, v in graph.items()}
    with open(GRAPH_PATH, "w", encoding="utf-8") as g:
        json.dump(serializable_graph, g, indent=2, ensure_ascii=False)


def save_graph_text(graph) -> str:
    # Save graph text for LLM query expansion
    graph_lines = [""]
    for table, neighbors in graph.items():
        for neighbor in neighbors:
            # only store one direction to reduce duplication
            if table < neighbor:
                graph_lines.append(f"- {table} -> {neighbor}")
    with open(GRAPH_TEXT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(graph_lines))
    print(f"💾 Graph text saved to {GRAPH_TEXT_PATH}")


def load_graph_text():
    with open(GRAPH_TEXT_PATH, "r", encoding="utf-8") as f:
        graph_text = f.read()
    return graph_text

def debug_graph(graph):
    print("Total nodes:", len(graph))
    for k, v in graph.items():
        print(f"{k} -> {list(v)}")




def ensure_bidirectional(graph: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    """Return a new graph with bidirectional edges guaranteed."""
    bidir = {k: set(v) for k, v in graph.items()}
    for u, nbrs in list(graph.items()):
        for v in nbrs:
            bidir.setdefault(v, set()).add(u)
            bidir.setdefault(u, set()).add(v)
    return bidir

def bfs_shortest_path(graph: Dict[str, Set[str]], start: str, end: str, max_depth: int = 6) -> List[str] | None:
    """
    BFS to find shortest path from start to end (inclusive).
    Returns list of nodes on path or None if not found within max_depth.
    """
    if start == end:
        return [start]
    visited = {start}
    q = deque([[start]])
    while q:
        path = q.popleft()
        if len(path) - 1 > max_depth:
            continue
        node = path[-1]
        for nbr in graph.get(node, []):
            if nbr in visited:
                continue
            new_path = path + [nbr]
            if nbr == end:
                return new_path
            visited.add(nbr)
            q.append(new_path)
    return None

def expand_with_bfs(retrieved_tables, graph, max_depth=6):
    """Return all tables reachable from retrieved_tables within max_depth."""
    expanded = set(retrieved_tables)
    queue = deque([(t, 0) for t in retrieved_tables])

    while queue:
        node, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for neighbor in graph.get(node, []):
            if neighbor not in expanded:
                expanded.add(neighbor)
                queue.append((neighbor, depth + 1))
    return expanded





def get_intermediate_tables(retrieved_table_names, graph, max_depth=7):
    retrieved_set = set(retrieved_table_names)
    intermediate_nodes = set()

    # Helper to find all reachable retrieved nodes from a start node
    def bfs_path(start):
        visited = {start}
        queue = deque([(start, [start])])
        found_paths = []

        while queue:
            node, path = queue.popleft()
            if len(path) > max_depth:
                continue

            for neighbor in graph.get(node, []):
                if neighbor in visited:
                    continue
                new_path = path + [neighbor]
                visited.add(neighbor)

                if neighbor in retrieved_set and neighbor != start:
                    found_paths.append(new_path)
                else:
                    queue.append((neighbor, new_path))
        return found_paths

    # Explore paths between retrieved tables
    for start in retrieved_table_names:
        for path in bfs_path(start):
            for node in path:
                if node not in retrieved_set:
                    intermediate_nodes.add(node)

    # Include original retrieved tables + intermediates
    return sorted(retrieved_set | intermediate_nodes)