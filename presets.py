"""
presets.py — Curated lecture and textbook preset graphs for Graph Algorithms Helper.

Includes fixed deterministic 2D coordinates so preset graphs render cleanly
like textbook and lecture diagrams without node jumping between steps.
"""

from typing import Any, Dict

PRESETS: Dict[str, Dict[str, Any]] = {
    "Dijkstra Classic (A–E Directed Weighted)": {
        "description": (
            "Classic 5-vertex directed weighted graph with opposing edges (B↔C, D↔E) "
            "that demonstrates repeated edge relaxation and distance updates."
        ),
        "directed": True,
        "weighted": True,
        "start": "A",
        "edges_text": (
            "A -> B : 10\n"
            "A -> C : 3\n"
            "B -> C : 1\n"
            "C -> B : 4\n"
            "B -> D : 2\n"
            "C -> D : 8\n"
            "C -> E : 2\n"
            "D -> E : 7\n"
            "E -> D : 9"
        ),
        "positions": {
            "A": (0.0, 0.5),
            "B": (1.15, 1.0),
            "C": (1.15, 0.0),
            "D": (2.3, 1.0),
            "E": (2.3, 0.0),
        },
        "recommended_tab": "Dijkstra",
    },
    "BFS Classic (r–y Undirected)": {
        "description": (
            "Classic 8-vertex undirected graph illustrating BFS level-by-level expansion, "
            "FIFO queue transitions, White→Grey→Black coloring, and shortest hop paths."
        ),
        "directed": False,
        "weighted": False,
        "start": "s",
        "edges_text": (
            "r - s\n"
            "r - v\n"
            "s - w\n"
            "w - t\n"
            "w - x\n"
            "t - x\n"
            "t - u\n"
            "x - u\n"
            "x - y\n"
            "u - y"
        ),
        "positions": {
            "r": (0.0, 1.0),
            "s": (1.0, 1.0),
            "t": (2.0, 1.0),
            "u": (3.0, 1.0),
            "v": (0.0, 0.0),
            "w": (1.0, 0.0),
            "x": (2.0, 0.0),
            "y": (3.0, 0.0),
        },
        "recommended_tab": "BFS",
    },
    "DFS & Edge Classification (Directed)": {
        "description": (
            "8-vertex directed graph that produces a 2-tree DFS forest and demonstrates "
            "all four edge types: Tree, Back (cycle), Forward, and Cross edges."
        ),
        "directed": True,
        "weighted": False,
        "start": "A",
        "edges_text": (
            "A -> B\n"
            "A -> D\n"
            "A -> E\n"
            "B -> C\n"
            "B -> D\n"
            "C -> A\n"
            "D -> C\n"
            "E -> D\n"
            "E -> F\n"
            "F -> D\n"
            "G -> E\n"
            "G -> F\n"
            "G -> H\n"
            "H -> D"
        ),
        "positions": {
            "A": (0.7, 1.05),
            "B": (0.0, 0.52),
            "C": (0.7, 0.0),
            "D": (1.9, 0.0),
            "E": (1.9, 1.05),
            "F": (2.45, 0.52),
            "G": (3.1, 1.05),
            "H": (3.1, 0.0),
        },
        "recommended_tab": "DFS",
    },
    "DAG / Course Prerequisites (A–H Directed)": {
        "description": (
            "8-vertex Directed Acyclic Graph (Goodrich & Tamassia Fig. 14.12–14.13) "
            "with multiple valid topological orderings and zero cycles."
        ),
        "directed": True,
        "weighted": False,
        "start": "A",
        "edges_text": (
            "A -> C\n"
            "A -> D\n"
            "B -> D\n"
            "B -> F\n"
            "C -> D\n"
            "C -> E\n"
            "C -> H\n"
            "D -> F\n"
            "E -> G\n"
            "F -> G\n"
            "F -> H\n"
            "G -> H"
        ),
        "positions": {
            "A": (0.85, 2.3),
            "B": (2.35, 2.3),
            "C": (0.0, 1.55),
            "D": (1.35, 1.5),
            "E": (0.55, 0.85),
            "F": (2.2, 0.95),
            "G": (1.15, 0.35),
            "H": (1.6, -0.35),
        },
        "recommended_tab": "Topological Sort",
    },
    "Floyd-Warshall Flight Network (Directed)": {
        "description": (
            "6-airport directed flight network (Goodrich & Tamassia Fig. 14.11) "
            "demonstrating progressive reachability closure from G_0 to G_6."
        ),
        "directed": True,
        "weighted": False,
        "start": "BOS",
        "edges_text": (
            "BOS -> JFK\n"
            "BOS -> MIA\n"
            "JFK -> BOS\n"
            "JFK -> DFW\n"
            "JFK -> MIA\n"
            "ORD -> DFW\n"
            "ORD -> MIA\n"
            "DFW -> ORD\n"
            "DFW -> LAX\n"
            "MIA -> DFW\n"
            "MIA -> LAX\n"
            "LAX -> ORD"
        ),
        "positions": {
            "LAX": (0.0, 0.35),
            "DFW": (1.15, 0.45),
            "ORD": (1.25, 1.45),
            "MIA": (2.35, 0.0),
            "JFK": (2.45, 1.05),
            "BOS": (2.95, 1.65),
        },
        "recommended_tab": "Floyd-Warshall",
    },
}


def get_preset_names() -> list[str]:
    """Return all available preset names in display order."""
    return list(PRESETS.keys())


def get_preset(name: str) -> Dict[str, Any]:
    """Return a preset dictionary by name, defaulting to the first preset."""
    if name in PRESETS:
        return PRESETS[name]
    first_key = next(iter(PRESETS))
    return PRESETS[first_key]
