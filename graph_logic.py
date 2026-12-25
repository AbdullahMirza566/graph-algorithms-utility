"""
graph_logic.py — Core graph parsing, analysis, step-by-step algorithm engines,
and Word (.docx) trace exporter for Graph Algorithms Helper.

Covers Goodrich & Tamassia Chapter 14 (Sections 14.1–14.6) and standard CLRS
conventions:
  - Graph Fundamentals & Representations (Edge List, Adj List, Adj Map, Adj Matrix)
  - Breadth-First Search (BFS)
  - Depth-First Search (DFS) & Edge Classification
  - Transitive Closure (Floyd-Warshall)
  - Directed Acyclic Graphs (DAGs) & Topological Ordering (Kahn's Algorithm)
  - Single-Source Shortest Paths (Dijkstra's Algorithm)
"""

from __future__ import annotations

import copy
import io
import math
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor


# ─────────────────────────────────────────────────────────────────────────────
#  UTILITIES & DATA MODEL
# ─────────────────────────────────────────────────────────────────────────────

def natural_sort_key(label: str) -> Tuple[Any, ...]:
    """Sort vertex labels naturally (e.g. '2' before '10', 'A' before 'B')."""
    parts = re.split(r"(\d+)", str(label))
    return tuple(int(p) if p.isdigit() else p.lower() for p in parts)


def fmt_num(val: Optional[float]) -> str:
    """Format numeric weights or distances cleanly (ints without '.0', None as ∞)."""
    if val is None or (isinstance(val, float) and math.isinf(val)):
        return "∞"
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    if isinstance(val, float):
        return f"{val:g}"
    return str(val)


@dataclass
class GraphData:
    """Normalized representation of a user-entered or preset graph."""

    vertices: List[str]
    raw_edges: List[Tuple[str, str, float]]
    simple_edges: List[Tuple[str, str, float]]
    directed: bool
    weighted: bool
    adj: Dict[str, List[Tuple[str, float]]] = field(default_factory=dict)
    in_adj: Dict[str, List[Tuple[str, float]]] = field(default_factory=dict)
    self_loops: List[Tuple[str, str, float]] = field(default_factory=list)
    parallel_edges: List[Tuple[str, str, float]] = field(default_factory=list)
    negative_edges: List[Tuple[str, str, float]] = field(default_factory=list)

    @property
    def has_self_loops(self) -> bool:
        return len(self.self_loops) > 0

    @property
    def has_parallel_edges(self) -> bool:
        return len(self.parallel_edges) > 0

    @property
    def has_negative_weights(self) -> bool:
        return len(self.negative_edges) > 0

    @property
    def is_simple(self) -> bool:
        return not self.has_self_loops and not self.has_parallel_edges

    def signature(self) -> Tuple[Any, ...]:
        """Hashable signature used for Streamlit session state invalidation."""
        return (
            tuple(self.vertices),
            tuple(self.raw_edges),
            self.directed,
            self.weighted,
        )


# ─────────────────────────────────────────────────────────────────────────────
#  FLEXIBLE GRAPH PARSER
# ─────────────────────────────────────────────────────────────────────────────

_EDGE_PATTERNS = [
    # A -> B (10)  or  A -> B : 10  or  A -> B 10
    re.compile(
        r"^([^\s,\->:()]+)\s*(?:->|→|-->|—>|=>)\s*([^\s,\->:()]+)"
        r"(?:\s*[:=,]?\s*\(?([+-]?\d+(?:\.\d+)?)\)?)?$"
    ),
    # A - B (10)  or  A -- B : 10  or  A <-> B : 10
    re.compile(
        r"^([^\s,\->:()]+)\s*(?:<->|--|—|-)\s*([^\s,\->:()]+)"
        r"(?:\s*[:=,]?\s*\(?([+-]?\d+(?:\.\d+)?)\)?)?$"
    ),
    # Space or comma separated: A B 5  or  A, B, 5  or  A B
    re.compile(
        r"^([^\s,\->:()]+)[\s,]+([^\s,\->:()]+)"
        r"(?:[\s,:]+([+-]?\d+(?:\.\d+)?))?$"
    ),
    # Isolated vertex on a single line: Z
    re.compile(r"^([^\s,\->:()]+)$"),
]


def parse_edge_list(
    text: str,
    directed: bool = True,
    weighted: bool = False,
) -> Tuple[Optional[GraphData], List[str], List[str]]:
    """
    Parse user-entered graph text into a GraphData object.

    Supported formats per line:
      - A -> B : 10     |  A->B(10)   |  A -> B
      - A - B : 5       |  A - B
      - A B 5           |  A, B, 5    |  A B
      - Z               (isolated vertex)
      - # comment       (ignored)

    Returns:
      (graph_data_or_None, errors, warnings)
    """
    errors: List[str] = []
    warnings: List[str] = []
    vertex_set: Set[str] = set()
    raw_edges: List[Tuple[str, str, float]] = []

    if not text or not text.strip():
        return None, ["Graph input is empty. Add at least one vertex or edge."], []

    lines = text.splitlines()
    for line_no, raw_line in enumerate(lines, start=1):
        # Strip inline comments starting with '#'
        cleaned = raw_line.split("#", 1)[0].strip()
        if not cleaned:
            continue

        matched = False
        for idx, pat in enumerate(_EDGE_PATTERNS):
            m = pat.match(cleaned)
            if not m:
                continue
            matched = True
            if idx == 3:
                # Standalone isolated vertex
                v = m.group(1).strip()
                vertex_set.add(v)
            else:
                u = m.group(1).strip()
                v = m.group(2).strip()
                w_str = m.group(3)
                vertex_set.add(u)
                vertex_set.add(v)

                if weighted:
                    if w_str is None:
                        w = 1.0
                        warnings.append(
                            f"Line {line_no} (`{cleaned}`): missing weight; defaulted to 1."
                        )
                    else:
                        try:
                            w = float(w_str)
                        except ValueError:
                            errors.append(
                                f"Line {line_no} (`{cleaned}`): invalid numeric weight `{w_str}`."
                            )
                            continue
                else:
                    w = 1.0
                raw_edges.append((u, v, w))
            break

        if not matched:
            errors.append(
                f"Line {line_no} (`{cleaned}`): could not parse. "
                "Use formats like `A -> B : 5`, `A - B`, `A B 5`, or single vertex `Z`."
            )

    if errors:
        return None, errors, warnings

    if not vertex_set:
        return None, ["No vertices found. Enter at least one vertex or edge."], warnings

    vertices = sorted(vertex_set, key=natural_sort_key)
    self_loops: List[Tuple[str, str, float]] = []
    parallel_edges: List[Tuple[str, str, float]] = []
    negative_edges: List[Tuple[str, str, float]] = []

    # Track unique simple edges: key -> min weight
    edge_map: Dict[Tuple[str, str], float] = {}

    for u, v, w in raw_edges:
        if weighted and w < 0:
            negative_edges.append((u, v, w))
        if u == v:
            self_loops.append((u, v, w))
            continue

        if directed:
            key = (u, v)
        else:
            key = (u, v) if natural_sort_key(u) <= natural_sort_key(v) else (v, u)

        if key in edge_map:
            parallel_edges.append((u, v, w))
            # Keep smallest weight in simple adjacency for shortest-path stability
            if w < edge_map[key]:
                edge_map[key] = w
        else:
            edge_map[key] = w

    if self_loops:
        warnings.append(
            f"Detected {len(self_loops)} self-loop(s). Graph is non-simple; "
            "traversal/shortest-path engines ignore self-loops."
        )
    if parallel_edges:
        warnings.append(
            f"Detected {len(parallel_edges)} parallel/duplicate edge(s). Graph is non-simple; "
            "algorithms retain the minimum-weight simple edge between each vertex pair."
        )

    simple_edges: List[Tuple[str, str, float]] = [
        (u, v, edge_map[(u, v)])
        for (u, v) in sorted(
            edge_map.keys(),
            key=lambda p: (natural_sort_key(p[0]), natural_sort_key(p[1])),
        )
    ]

    adj: Dict[str, List[Tuple[str, float]]] = {v: [] for v in vertices}
    in_adj: Dict[str, List[Tuple[str, float]]] = {v: [] for v in vertices}

    for u, v, w in simple_edges:
        adj[u].append((v, w))
        in_adj[v].append((u, w))
        if not directed:
            adj[v].append((u, w))
            in_adj[u].append((v, w))

    for v in vertices:
        adj[v].sort(key=lambda item: natural_sort_key(item[0]))
        in_adj[v].sort(key=lambda item: natural_sort_key(item[0]))

    graph = GraphData(
        vertices=vertices,
        raw_edges=raw_edges,
        simple_edges=simple_edges,
        directed=directed,
        weighted=weighted,
        adj=adj,
        in_adj=in_adj,
        self_loops=self_loops,
        parallel_edges=parallel_edges,
        negative_edges=negative_edges,
    )
    return graph, [], warnings


# ─────────────────────────────────────────────────────────────────────────────
#  1. GRAPH FUNDAMENTALS & REPRESENTATIONS
# ─────────────────────────────────────────────────────────────────────────────

COMPLEXITY_TABLE: List[Dict[str, str]] = [
    {"Operation": "vertex_count()", "Edge List": "O(1)", "Adjacency List": "O(1)", "Adjacency Map": "O(1)", "Adjacency Matrix": "O(1)"},
    {"Operation": "edge_count()", "Edge List": "O(1)", "Adjacency List": "O(1)", "Adjacency Map": "O(1)", "Adjacency Matrix": "O(1)"},
    {"Operation": "vertices()", "Edge List": "O(n)", "Adjacency List": "O(n)", "Adjacency Map": "O(n)", "Adjacency Matrix": "O(n)"},
    {"Operation": "edges()", "Edge List": "O(m)", "Adjacency List": "O(m)", "Adjacency Map": "O(m)", "Adjacency Matrix": "O(m)"},
    {"Operation": "get_edge(u, v)", "Edge List": "O(m)", "Adjacency List": "O(min(deg(u), deg(v)))", "Adjacency Map": "O(1) exp.", "Adjacency Matrix": "O(1)"},
    {"Operation": "degree(v)", "Edge List": "O(m)", "Adjacency List": "O(1)", "Adjacency Map": "O(1)", "Adjacency Matrix": "O(n)"},
    {"Operation": "incident_edges(v)", "Edge List": "O(m)", "Adjacency List": "O(deg(v))", "Adjacency Map": "O(deg(v))", "Adjacency Matrix": "O(n)"},
    {"Operation": "insert_vertex(x)", "Edge List": "O(1)", "Adjacency List": "O(1)", "Adjacency Map": "O(1)", "Adjacency Matrix": "O(n²)"},
    {"Operation": "remove_vertex(v)", "Edge List": "O(m)", "Adjacency List": "O(deg(v))", "Adjacency Map": "O(deg(v))", "Adjacency Matrix": "O(n²)"},
    {"Operation": "insert_edge(u, v, x)", "Edge List": "O(1)", "Adjacency List": "O(1)", "Adjacency Map": "O(1) exp.", "Adjacency Matrix": "O(1)"},
    {"Operation": "remove_edge(e)", "Edge List": "O(1)", "Adjacency List": "O(1)", "Adjacency Map": "O(1) exp.", "Adjacency Matrix": "O(1)"},
    {"Operation": "Space Complexity", "Edge List": "O(n + m)", "Adjacency List": "O(n + m)", "Adjacency Map": "O(n + m)", "Adjacency Matrix": "O(n²)"},
]


def _undirected_components(vertices: List[str], edges: List[Tuple[str, str, float]]) -> List[List[str]]:
    """Find connected components treating all edges as undirected."""
    und_adj: Dict[str, Set[str]] = {v: set() for v in vertices}
    for u, v, _ in edges:
        und_adj[u].add(v)
        und_adj[v].add(u)

    visited: Set[str] = set()
    components: List[List[str]] = []
    for start in vertices:
        if start in visited:
            continue
        comp: List[str] = []
        q = deque([start])
        visited.add(start)
        while q:
            curr = q.popleft()
            comp.append(curr)
            for nb in sorted(und_adj[curr], key=natural_sort_key):
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        components.append(sorted(comp, key=natural_sort_key))
    return components


def _is_strongly_connected(g: GraphData) -> bool:
    """Two-DFS strong connectivity check (Goodrich & Tamassia Sec. 14.3.2)."""
    if len(g.vertices) <= 1:
        return True
    start = g.vertices[0]

    # Forward DFS
    vis_fwd: Set[str] = set()
    stack = [start]
    while stack:
        u = stack.pop()
        if u in vis_fwd:
            continue
        vis_fwd.add(u)
        for v, _ in g.adj[u]:
            if v not in vis_fwd:
                stack.append(v)
    if len(vis_fwd) != len(g.vertices):
        return False

    # Reverse DFS (using incoming edges)
    vis_rev: Set[str] = set()
    stack = [start]
    while stack:
        u = stack.pop()
        if u in vis_rev:
            continue
        vis_rev.add(u)
        for v, _ in g.in_adj[u]:
            if v not in vis_rev:
                stack.append(v)
    return len(vis_rev) == len(g.vertices)


def _has_cycle_check(g: GraphData) -> bool:
    """Return True if the graph contains a cycle (directed or undirected)."""
    if g.has_self_loops:
        return True
    if not g.directed and g.has_parallel_edges:
        return True

    if g.directed:
        # 3-color DFS cycle check
        color = {v: 0 for v in g.vertices}  # 0=white, 1=grey, 2=black

        def dfs_dir(u: str) -> bool:
            color[u] = 1
            for v, _ in g.adj[u]:
                if color[v] == 1:
                    return True
                if color[v] == 0 and dfs_dir(v):
                    return True
            color[u] = 2
            return False

        return any(color[v] == 0 and dfs_dir(v) for v in g.vertices)
    else:
        visited: Set[str] = set()

        def dfs_und(u: str, parent: Optional[str]) -> bool:
            visited.add(u)
            for v, _ in g.adj[u]:
                if v not in visited:
                    if dfs_und(v, u):
                        return True
                elif v != parent:
                    return True
            return False

        return any(v not in visited and dfs_und(v, None) for v in g.vertices)


def analyze_graph_fundamentals(g: GraphData) -> Dict[str, Any]:
    """Compute live properties, Handshaking Lemma verification, and all 4 graph representations."""
    n = len(g.vertices)
    m_simple = len(g.simple_edges)
    m_raw = len(g.raw_edges)

    max_edges = (n * (n - 1)) if g.directed else (n * (n - 1) // 2)
    density = (m_simple / max_edges) if max_edges > 0 else 0.0
    if max_edges == 0:
        sparsity_label = "Trivial"
    elif density < 0.35:
        sparsity_label = "Sparse"
    elif density < 0.65:
        sparsity_label = "Moderate"
    else:
        sparsity_label = "Dense"

    # Degree calculations (based on simple edges so propositions match clean graph theory,
    # while noting raw edge count if non-simple)
    degree_rows: List[Dict[str, Any]] = []
    if g.directed:
        total_in = 0
        total_out = 0
        for v in g.vertices:
            in_d = len(g.in_adj[v])
            out_d = len(g.adj[v])
            total_in += in_d
            total_out += out_d
            degree_rows.append(
                {
                    "Vertex": v,
                    "In-Degree": in_d,
                    "Out-Degree": out_d,
                    "Total Degree": in_d + out_d,
                }
            )
        handshaking = {
            "formula": "Σ in-deg(v) = Σ out-deg(v) = |E|",
            "lhs": f"Σ in-deg = {total_in},  Σ out-deg = {total_out}",
            "rhs": f"|E| = {m_simple}",
            "verified": (total_in == total_out == m_simple),
            "prop_name": "Proposition 14.9 (Directed Degree Sum)",
        }
    else:
        total_deg = 0
        for v in g.vertices:
            d = len(g.adj[v])
            total_deg += d
            degree_rows.append({"Vertex": v, "Degree": d})
        handshaking = {
            "formula": "Σ deg(v) = 2|E|",
            "lhs": f"Σ deg(v) = {total_deg}",
            "rhs": f"2|E| = 2 × {m_simple} = {2 * m_simple}",
            "verified": (total_deg == 2 * m_simple),
            "prop_name": "Proposition 14.8 (Handshaking Lemma)",
        }

    # Connectivity & Structure Classification
    weak_components = _undirected_components(g.vertices, g.simple_edges)
    has_cycle = _has_cycle_check(g)

    if g.directed:
        if _is_strongly_connected(g):
            connectivity_status = "Strongly Connected"
        elif len(weak_components) == 1:
            connectivity_status = "Weakly Connected (Not Strongly Connected)"
        else:
            connectivity_status = f"Disconnected ({len(weak_components)} weak components)"

        if not has_cycle:
            structure_type = "DAG (Directed Acyclic Graph)"
        else:
            structure_type = "Directed Cyclic Graph"
    else:
        if len(weak_components) == 1:
            connectivity_status = "Connected"
        else:
            connectivity_status = f"Disconnected ({len(weak_components)} components)"

        if not has_cycle and len(weak_components) == 1:
            structure_type = "Tree (Connected & Acyclic, |E| = |V| - 1)"
        elif not has_cycle:
            structure_type = f"Forest (Acyclic, {len(weak_components)} trees)"
        elif len(weak_components) == 1:
            structure_type = "Connected Cyclic Graph"
        else:
            structure_type = "Disconnected Cyclic Graph"

    # 1) Edge List Representation
    edge_list_rows: List[Dict[str, Any]] = []
    for idx, (u, v, w) in enumerate(g.simple_edges, start=1):
        row: Dict[str, Any] = {
            "Edge": f"e{idx}",
            "Origin (u)" if g.directed else "Endpoint u": u,
            "Destination (v)" if g.directed else "Endpoint v": v,
        }
        if g.weighted:
            row["Weight"] = fmt_num(w)
        edge_list_rows.append(row)

    # 2) Adjacency List Representation
    adj_list_rows: List[Dict[str, str]] = []
    for v in g.vertices:
        if g.weighted:
            out_items = [f"{nb} (w={fmt_num(w)})" for nb, w in g.adj[v]]
        else:
            out_items = [nb for nb, _ in g.adj[v]]
        row = {
            "Vertex": v,
            "Outgoing I_out(v)" if g.directed else "Incident Neighbors I(v)": (
                " → ".join(out_items) if out_items else "∅"
            ),
        }
        if g.directed:
            in_items = (
                [f"{nb} (w={fmt_num(w)})" for nb, w in g.in_adj[v]]
                if g.weighted
                else [nb for nb, _ in g.in_adj[v]]
            )
            row["Incoming I_in(v)"] = " → ".join(in_items) if in_items else "∅"
        adj_list_rows.append(row)

    # 3) Adjacency Map Representation
    edge_id_lookup: Dict[Tuple[str, str], str] = {}
    for idx, (u, v, _) in enumerate(g.simple_edges, start=1):
        edge_id_lookup[(u, v)] = f"e{idx}"
        if not g.directed:
            edge_id_lookup[(v, u)] = f"e{idx}"

    adj_map_rows: List[Dict[str, str]] = []
    for v in g.vertices:
        entries = []
        for nb, w in g.adj[v]:
            eid = edge_id_lookup.get((v, nb), "e")
            if g.weighted:
                entries.append(f"{nb}: {eid}(w={fmt_num(w)})")
            else:
                entries.append(f"{nb}: {eid}")
        adj_map_rows.append(
            {
                "Vertex (Key)": v,
                "Secondary Map {Neighbor: Edge}": "{ " + ", ".join(entries) + " }",
            }
        )

    # 4) Adjacency Matrix Representation
    matrix_dict: Dict[str, List[str]] = {}
    adj_lookup: Dict[Tuple[str, str], float] = {}
    for u, v, w in g.simple_edges:
        adj_lookup[(u, v)] = w
        if not g.directed:
            adj_lookup[(v, u)] = w

    for col_v in g.vertices:
        col_vals: List[str] = []
        for row_u in g.vertices:
            if (row_u, col_v) in adj_lookup:
                col_vals.append(fmt_num(adj_lookup[(row_u, col_v)]) if g.weighted else "1")
            else:
                col_vals.append("—" if g.weighted else "0")
        matrix_dict[col_v] = col_vals

    return {
        "num_vertices": n,
        "num_edges": m_simple,
        "num_raw_edges": m_raw,
        "max_edges": max_edges,
        "density": density,
        "sparsity_label": sparsity_label,
        "is_simple": g.is_simple,
        "has_cycle": has_cycle,
        "connectivity_status": connectivity_status,
        "components": weak_components,
        "structure_type": structure_type,
        "degree_rows": degree_rows,
        "handshaking": handshaking,
        "edge_list_rows": edge_list_rows,
        "adj_list_rows": adj_list_rows,
        "adj_map_rows": adj_map_rows,
        "matrix_vertices": g.vertices,
        "matrix_dict": matrix_dict,
        "complexity_table": COMPLEXITY_TABLE,
    }


# ─────────────────────────────────────────────────────────────────────────────
#  2. BREADTH-FIRST SEARCH (BFS)
# ─────────────────────────────────────────────────────────────────────────────

def reconstruct_path(
    parents: Dict[str, Optional[str]],
    start: str,
    target: str,
) -> Optional[List[str]]:
    """Reconstruct path from start to target using a parent dictionary."""
    if target == start:
        return [start]
    if target not in parents or parents.get(target) is None:
        return None
    path: List[str] = []
    curr: Optional[str] = target
    seen: Set[str] = set()
    while curr is not None:
        if curr in seen:
            return None
        seen.add(curr)
        path.append(curr)
        if curr == start:
            path.reverse()
            return path
        curr = parents.get(curr)
    return None


def run_bfs_trace(g: GraphData, start: str) -> Dict[str, Any]:
    """
    Execute Breadth-First Search starting at `start`, recording every step
    with White → Grey → Black colors, FIFO Queue Q, distance d[v], parent p[v],
    discovery (tree) edges, and non-tree (cross) edges.
    """
    colors: Dict[str, str] = {v: "WHITE" for v in g.vertices}
    distances: Dict[str, Optional[int]] = {v: None for v in g.vertices}
    parents: Dict[str, Optional[str]] = {v: None for v in g.vertices}
    tree_edges: List[Tuple[str, str]] = []
    non_tree_edges: List[Tuple[str, str]] = []
    seen_undirected_nontree: Set[Tuple[str, str]] = set()
    visit_order: List[str] = []

    steps: List[Dict[str, Any]] = []

    def snapshot(
        action: str,
        explanation: str,
        q_list: List[str],
        current_u: Optional[str] = None,
        active_edge: Optional[Tuple[str, str]] = None,
    ) -> None:
        levels: Dict[int, List[str]] = {}
        for v in g.vertices:
            d = distances[v]
            if d is not None:
                levels.setdefault(d, []).append(v)
        steps.append(
            {
                "step_num": len(steps),
                "action": action,
                "explanation": explanation,
                "colors": dict(colors),
                "distances": dict(distances),
                "parents": dict(parents),
                "queue": list(q_list),
                "current_u": current_u,
                "active_edge": active_edge,
                "tree_edges": list(tree_edges),
                "non_tree_edges": list(non_tree_edges),
                "levels": {k: list(v) for k, v in sorted(levels.items())},
                "visit_order": list(visit_order),
            }
        )

    # Step 0: Initialize source
    colors[start] = "GREY"
    distances[start] = 0
    visit_order.append(start)
    queue: deque[str] = deque([start])

    snapshot(
        action=f"Initialize BFS at source `{start}`",
        explanation=(
            f"All vertices start WHITE with distance d = ∞. "
            f"Mark source **{start}** as **GREY**, set `d[{start}] = 0`, `p[{start}] = None`, "
            f"and enqueue **{start}** into FIFO Queue `Q`."
        ),
        q_list=list(queue),
        current_u=start,
    )

    while queue:
        u = queue.popleft()
        snapshot(
            action=f"Dequeue `{u}` (Level {distances[u]})",
            explanation=(
                f"Dequeue **{u}** from the front of `Q` (distance `d[{u}] = {distances[u]}`). "
                f"Now scanning all {'outgoing ' if g.directed else ''}neighbors of **{u}**: "
                f"{', '.join(nb for nb, _ in g.adj[u]) if g.adj[u] else 'none'}."
            ),
            q_list=list(queue),
            current_u=u,
        )

        for v, _ in g.adj[u]:
            if colors[v] == "WHITE":
                colors[v] = "GREY"
                distances[v] = (distances[u] or 0) + 1
                parents[v] = u
                tree_edges.append((u, v))
                queue.append(v)
                visit_order.append(v)
                snapshot(
                    action=f"Discover `{v}` via tree edge ({u}, {v})",
                    explanation=(
                        f"Neighbor **{v}** is **WHITE** (undiscovered). "
                        f"Color **{v}** **GREY**, set `d[{v}] = d[{u}] + 1 = {distances[v]}`, "
                        f"set parent `p[{v}] = {u}`, add **({u}, {v})** as a **Tree (Discovery) Edge**, "
                        f"and enqueue **{v}** at the back of `Q`."
                    ),
                    q_list=list(queue),
                    current_u=u,
                    active_edge=(u, v),
                )
            else:
                # Ignore traversing back along the undirected tree edge to parent
                if not g.directed and parents[u] == v:
                    continue
                if not g.directed:
                    pair = (u, v) if natural_sort_key(u) <= natural_sort_key(v) else (v, u)
                    if pair in seen_undirected_nontree:
                        continue
                    seen_undirected_nontree.add(pair)
                non_tree_edges.append((u, v))
                edge_kind = "Cross Edge" if not g.directed else "Non-Tree Edge"
                snapshot(
                    action=f"Skip visited `{v}` — {edge_kind} ({u}, {v})",
                    explanation=(
                        f"Neighbor **{v}** is already **{colors[v]}** (`d[{v}] = {distances[v]}`). "
                        f"Edge **({u}, {v})** is classified as a **{edge_kind}** and ignored for discovery."
                    ),
                    q_list=list(queue),
                    current_u=u,
                    active_edge=(u, v),
                )

        colors[u] = "BLACK"
        snapshot(
            action=f"Finish `{u}` → BLACK",
            explanation=(
                f"All neighbors of **{u}** have been examined. "
                f"Color **{u}** **BLACK** (fully explored)."
            ),
            q_list=list(queue),
            current_u=u,
        )

    unreachable = [v for v in g.vertices if distances[v] is None]
    summary_msg = (
        f"Queue `Q` is empty — BFS complete! Visited **{len(visit_order)}/{len(g.vertices)}** vertices "
        f"in order: `{' → '.join(visit_order)}`."
    )
    if unreachable:
        summary_msg += f" Unreachable from `{start}`: `{', '.join(unreachable)}`."

    snapshot(
        action="BFS Complete",
        explanation=summary_msg,
        q_list=[],
        current_u=None,
    )

    # Trace table rows for display & .docx export
    trace_rows = [
        {
            "Step": s["step_num"],
            "Action": s["action"],
            "Current u": s["current_u"] or "—",
            "FIFO Queue Q": "[" + ", ".join(s["queue"]) + "]" if s["queue"] else "∅",
            "Discovered Order": ", ".join(s["visit_order"]),
        }
        for s in steps
    ]

    return {
        "steps": steps,
        "trace_rows": trace_rows,
        "final_distances": distances,
        "final_parents": parents,
        "tree_edges": tree_edges,
        "non_tree_edges": non_tree_edges,
        "visit_order": visit_order,
        "unreachable": unreachable,
    }


# ─────────────────────────────────────────────────────────────────────────────
#  3. DEPTH-FIRST SEARCH (DFS) & EDGE CLASSIFICATION
# ─────────────────────────────────────────────────────────────────────────────

def run_dfs_trace(
    g: GraphData,
    start: str,
    complete_forest: bool = True,
) -> Dict[str, Any]:
    """
    Execute Depth-First Search with White → Yellow → Black coloring,
    Discovery/Finishing timestamps d[v] | f[v], full edge classification
    (Tree, Back, Forward, Cross), and automatic cycle detection.
    """
    colors: Dict[str, str] = {v: "WHITE" for v in g.vertices}
    disc: Dict[str, Optional[int]] = {v: None for v in g.vertices}
    fin: Dict[str, Optional[int]] = {v: None for v in g.vertices}
    parents: Dict[str, Optional[str]] = {v: None for v in g.vertices}
    edge_classes: Dict[Tuple[str, str], str] = {}  # (u, v) -> Tree/Back/Forward/Cross
    call_stack: List[str] = []
    detected_cycles: List[List[str]] = []
    tree_roots: List[str] = []
    time_counter = 0

    steps: List[Dict[str, Any]] = []

    def snapshot(
        action: str,
        explanation: str,
        current_u: Optional[str] = None,
        active_edge: Optional[Tuple[str, str]] = None,
        active_edge_type: Optional[str] = None,
    ) -> None:
        steps.append(
            {
                "step_num": len(steps),
                "action": action,
                "explanation": explanation,
                "time": time_counter,
                "colors": dict(colors),
                "disc": dict(disc),
                "fin": dict(fin),
                "parents": dict(parents),
                "edge_classes": dict(edge_classes),
                "call_stack": list(call_stack),
                "current_u": current_u,
                "active_edge": active_edge,
                "active_edge_type": active_edge_type,
                "detected_cycles": [list(c) for c in detected_cycles],
                "tree_roots": list(tree_roots),
            }
        )

    snapshot(
        action="Initialize DFS",
        explanation=(
            f"All vertices start **WHITE**, `time = 0`. "
            f"DFS will begin from **{start}**"
            + (
                " and continue on any remaining unvisited vertices (Complete DFS Forest)."
                if complete_forest
                else " (single-source component only)."
            )
        ),
    )

    def extract_cycle(u: str, ancestor: str) -> List[str]:
        """Reconstruct cycle path when a back edge (u, ancestor) is found."""
        path = [u]
        curr = parents[u]
        guard = 0
        while curr is not None and curr != ancestor and guard < len(g.vertices) + 2:
            path.append(curr)
            curr = parents[curr]
            guard += 1
        path.append(ancestor)
        path.reverse()
        path.append(ancestor)
        return path

    def dfs_visit(u: str, via_edge: Optional[Tuple[str, str]] = None) -> None:
        nonlocal time_counter
        time_counter += 1
        disc[u] = time_counter
        colors[u] = "YELLOW"
        call_stack.append(u)

        if via_edge is None:
            tree_roots.append(u)
            snapshot(
                action=f"Start DFS tree at `{u}` (d[{u}] = {time_counter})",
                explanation=(
                    f"Begin new DFS tree rooted at **{u}**. Color **{u}** **YELLOW** "
                    f"(active on recursion stack) and record discovery time `d[{u}] = {time_counter}`."
                ),
                current_u=u,
            )
        else:
            snapshot(
                action=f"Discover `{u}` via Tree Edge ({via_edge[0]}, {via_edge[1]})  [d={time_counter}]",
                explanation=(
                    f"Follow **Tree Edge ({via_edge[0]}, {via_edge[1]})** to unvisited vertex **{u}**. "
                    f"Color **{u}** **YELLOW** and set `d[{u}] = {time_counter}`."
                ),
                current_u=u,
                active_edge=via_edge,
                active_edge_type="Tree",
            )

        for v, _ in g.adj[u]:
            if colors[v] == "WHITE":
                parents[v] = u
                edge_classes[(u, v)] = "Tree"
                dfs_visit(v, via_edge=(u, v))
            else:
                if not g.directed:
                    # Undirected graph: skip immediate tree parent and already-classified reverse back edge
                    if parents[u] == v:
                        continue
                    if (v, u) in edge_classes:
                        continue
                    if colors[v] == "YELLOW":
                        edge_classes[(u, v)] = "Back"
                        cyc = extract_cycle(u, v)
                        detected_cycles.append(cyc)
                        snapshot(
                            action=f"Back Edge ({u}, {v}) — Cycle detected!",
                            explanation=(
                                f"Vertex **{v}** is currently **YELLOW** (an active ancestor of **{u}**). "
                                f"Edge **({u}, {v})** is a **Back Edge**, proving a cycle exists: "
                                f"`{' → '.join(cyc)}`."
                            ),
                            current_u=u,
                            active_edge=(u, v),
                            active_edge_type="Back",
                        )
                else:
                    # Directed graph: classify into Back, Forward, or Cross
                    if colors[v] == "YELLOW":
                        edge_classes[(u, v)] = "Back"
                        cyc = extract_cycle(u, v)
                        detected_cycles.append(cyc)
                        snapshot(
                            action=f"Back Edge ({u} → {v}) — Cycle detected!",
                            explanation=(
                                f"Target **{v}** is **YELLOW** (still active on the recursion stack → ancestor of **{u}**). "
                                f"Edge **({u} → {v})** is a **Back Edge**, which proves a directed cycle: "
                                f"`{' → '.join(cyc)}`."
                            ),
                            current_u=u,
                            active_edge=(u, v),
                            active_edge_type="Back",
                        )
                    elif colors[v] == "BLACK":
                        if (disc[u] or 0) < (disc[v] or 0):
                            edge_classes[(u, v)] = "Forward"
                            snapshot(
                                action=f"Forward Edge ({u} → {v})",
                                explanation=(
                                    f"Target **{v}** is **BLACK** and `d[{u}] ({disc[u]}) < d[{v}] ({disc[v]})`, "
                                    f"meaning **{v}** is a finished descendant of **{u}**. "
                                    f"Edge **({u} → {v})** is a **Forward Edge**."
                                ),
                                current_u=u,
                                active_edge=(u, v),
                                active_edge_type="Forward",
                            )
                        else:
                            edge_classes[(u, v)] = "Cross"
                            snapshot(
                                action=f"Cross Edge ({u} → {v})",
                                explanation=(
                                    f"Target **{v}** is **BLACK** and `d[{u}] ({disc[u]}) > d[{v}] ({disc[v]})`, "
                                    f"meaning **{v}** is neither an ancestor nor a descendant of **{u}**. "
                                    f"Edge **({u} → {v})** is a **Cross Edge**."
                                ),
                                current_u=u,
                                active_edge=(u, v),
                                active_edge_type="Cross",
                            )

        time_counter += 1
        fin[u] = time_counter
        colors[u] = "BLACK"
        call_stack.pop()
        snapshot(
            action=f"Finish `{u}` → BLACK  [f={time_counter}]",
            explanation=(
                f"All neighbors of **{u}** have been explored. "
                f"Color **{u}** **BLACK**, set finishing time `f[{u}] = {time_counter}`, "
                f"and backtrack" + (f" to **{call_stack[-1]}**." if call_stack else ".")
            ),
            current_u=u,
        )

    # Order vertices starting with `start`, then remaining vertices in natural order
    order = [start] + [v for v in g.vertices if v != start]
    for v in order:
        if colors[v] == "WHITE":
            dfs_visit(v, via_edge=None)
            if not complete_forest:
                break

    counts = {"Tree": 0, "Back": 0, "Forward": 0, "Cross": 0}
    for cls in edge_classes.values():
        counts[cls] = counts.get(cls, 0) + 1

    cycle_note = (
        f"**Cycle Detected** ({counts['Back']} back edge(s) found)."
        if counts["Back"] > 0
        else "**Acyclic** (no back edges found)."
    )
    snapshot(
        action="DFS Complete",
        explanation=(
            f"DFS traversal finished in `{time_counter}` time steps across **{len(tree_roots)}** DFS tree(s). "
            f"Edge summary — Tree: **{counts['Tree']}**, Back: **{counts['Back']}**, "
            f"Forward: **{counts['Forward']}**, Cross: **{counts['Cross']}**. {cycle_note}"
        ),
        current_u=None,
    )

    trace_rows = [
        {
            "Step": s["step_num"],
            "Time": s["time"],
            "Action": s["action"],
            "Active Vertex": s["current_u"] or "—",
            "Recursion Stack": " → ".join(s["call_stack"]) if s["call_stack"] else "∅",
        }
        for s in steps
    ]

    vertex_summary = [
        {
            "Vertex": v,
            "Discovery d(v)": disc[v] if disc[v] is not None else "—",
            "Finishing f(v)": fin[v] if fin[v] is not None else "—",
            "Parent": parents[v] or "Root / None",
            "Final Color": colors[v],
        }
        for v in g.vertices
    ]

    edge_summary = [
        {
            "Edge": f"{u} {'→' if g.directed else '—'} {v}",
            "Classification": cls,
        }
        for (u, v), cls in edge_classes.items()
    ]

    return {
        "steps": steps,
        "trace_rows": trace_rows,
        "vertex_summary": vertex_summary,
        "edge_summary": edge_summary,
        "edge_counts": counts,
        "has_cycle": counts["Back"] > 0,
        "detected_cycles": detected_cycles,
        "tree_roots": tree_roots,
    }


# ─────────────────────────────────────────────────────────────────────────────
#  4. TRANSITIVE CLOSURE (FLOYD-WARSHALL)
# ─────────────────────────────────────────────────────────────────────────────

def run_floyd_warshall_trace(
    g: GraphData,
    vertex_order: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Execute Floyd-Warshall Transitive Closure (Goodrich & Tamassia Sec. 14.4),
    computing G_0, G_1, ..., G_n round by round.
    """
    verts = list(vertex_order) if vertex_order else list(g.vertices)
    n = len(verts)
    idx_of = {v: i for i, v in enumerate(verts)}

    # Build initial directed edge set G_0
    reach: List[List[int]] = [[0] * n for _ in range(n)]
    edges_set: Set[Tuple[str, str]] = set()
    for u, v, _ in g.simple_edges:
        edges_set.add((u, v))
        reach[idx_of[u]][idx_of[v]] = 1
        if not g.directed:
            edges_set.add((v, u))
            reach[idx_of[v]][idx_of[u]] = 1

    steps: List[Dict[str, Any]] = []

    steps.append(
        {
            "round_k": 0,
            "vk": None,
            "verts": list(verts),
            "existing_edges": sorted(edges_set, key=lambda e: (idx_of[e[0]], idx_of[e[1]])),
            "new_edges": [],
            "supporting_edges": [],
            "matrix": copy.deepcopy(reach),
            "new_cells": set(),
            "action": "Initialize G₀ = G",
            "explanation": (
                f"Start with **G₀ = G** containing **{len(edges_set)}** directed edge(s). "
                f"Vertices are numbered `v₁ = {verts[0]}` through `v_{n} = {verts[-1]}`."
            ),
        }
    )

    total_added = 0
    for k in range(n):
        vk = verts[k]
        prev_edges = set(edges_set)
        new_edges: List[Tuple[str, str]] = []
        supporting_edges: Set[Tuple[str, str]] = set()
        new_cells: Set[Tuple[int, int]] = set()
        derivations: List[str] = []

        # Strictly follow Code Fragment 14.9: check G_{k-1} for (v_i, v_k) and (v_k, v_j)
        for i in range(n):
            if i == k or reach[i][k] == 0:
                continue
            for j in range(n):
                if j == k or i == j:
                    continue
                if reach[k][j] == 1 and reach[i][j] == 0:
                    vi, vj = verts[i], verts[j]
                    new_edges.append((vi, vj))
                    supporting_edges.add((vi, vk))
                    supporting_edges.add((vk, vj))
                    new_cells.add((i, j))
                    derivations.append(f"({vi}→{vk}) + ({vk}→{vj}) ⇒ **{vi}→{vj}**")

        for i, j in new_cells:
            reach[i][j] = 1
        for e in new_edges:
            edges_set.add(e)
        total_added += len(new_edges)

        if new_edges:
            preview = "; ".join(derivations[:8])
            if len(derivations) > 8:
                preview += f"; ... (+{len(derivations) - 8} more)"
            explanation = (
                f"**Round k = {k + 1} (Pivot v_{k + 1} = {vk}):** "
                f"Added **{len(new_edges)}** new closure edge(s) routed through **{vk}**: {preview}."
            )
        else:
            explanation = (
                f"**Round k = {k + 1} (Pivot v_{k + 1} = {vk}):** "
                f"No new edges discovered via **{vk}** (so **G_{k + 1} = G_{k}**)."
            )

        steps.append(
            {
                "round_k": k + 1,
                "vk": vk,
                "verts": list(verts),
                "existing_edges": sorted(prev_edges, key=lambda e: (idx_of[e[0]], idx_of[e[1]])),
                "new_edges": sorted(new_edges, key=lambda e: (idx_of[e[0]], idx_of[e[1]])),
                "supporting_edges": sorted(supporting_edges, key=lambda e: (idx_of[e[0]], idx_of[e[1]])),
                "matrix": copy.deepcopy(reach),
                "new_cells": set(new_cells),
                "action": f"Round k = {k + 1}: Pivot v{k + 1} = {vk} (+{len(new_edges)} edges)",
                "explanation": explanation,
            }
        )

    trace_rows = [
        {
            "Round": f"G_{s['round_k']}",
            "Pivot Vertex (v_k)": s["vk"] or "— (Initial)",
            "New Closure Edges Added": (
                ", ".join(f"{u}→{v}" for u, v in s["new_edges"])
                if s["new_edges"]
                else "None"
            ),
            "Total Edges in G_k": len(s["existing_edges"]) + len(s["new_edges"]),
        }
        for s in steps
    ]

    return {
        "steps": steps,
        "trace_rows": trace_rows,
        "verts": verts,
        "initial_edge_count": len(steps[0]["existing_edges"]),
        "total_added": total_added,
        "final_edge_count": len(edges_set),
    }


# ─────────────────────────────────────────────────────────────────────────────
#  5. DIRECTED ACYCLIC GRAPHS (DAG) & TOPOLOGICAL SORT (KAHN'S ALGORITHM)
# ─────────────────────────────────────────────────────────────────────────────

def run_topological_sort_trace(
    g: GraphData,
    tie_breaker: str = "Alphabetical",
) -> Dict[str, Any]:
    """
    Execute Topological Sort (Kahn's Algorithm — Goodrich & Tamassia Code Fragment 14.11)
    tracking live `incount`, `ready`, and growing `topo` order at every step.
    """
    incount: Dict[str, int] = {v: len(g.in_adj[v]) for v in g.vertices}
    ready: List[str] = [v for v in g.vertices if incount[v] == 0]
    topo: List[str] = []
    ranks: Dict[str, int] = {}
    removed_vertices: Set[str] = set()
    removed_edges: List[Tuple[str, str]] = []

    steps: List[Dict[str, Any]] = []

    def snapshot(
        action: str,
        explanation: str,
        active_vertex: Optional[str] = None,
        active_edges: Optional[List[Tuple[str, str]]] = None,
        cycle_vertices: Optional[List[str]] = None,
    ) -> None:
        steps.append(
            {
                "step_num": len(steps),
                "action": action,
                "explanation": explanation,
                "incount": dict(incount),
                "ready": list(ready),
                "topo": list(topo),
                "ranks": dict(ranks),
                "removed_vertices": set(removed_vertices),
                "removed_edges": list(removed_edges),
                "active_vertex": active_vertex,
                "active_edges": list(active_edges or []),
                "cycle_vertices": list(cycle_vertices or []),
            }
        )

    snapshot(
        action="Initialize incount & ready list",
        explanation=(
            f"Compute initial in-degree `incount[v]` for all {len(g.vertices)} vertices. "
            f"Vertices with `incount == 0` are placed in `ready`: "
            f"`[{', '.join(ready)}]`" if ready else
            "Compute initial in-degree `incount[v]` for all vertices. "
            "No vertex has `incount == 0` — the graph immediately contains a directed cycle!"
        ),
    )

    while ready:
        if tie_breaker == "Alphabetical":
            ready.sort(key=natural_sort_key)
            u = ready.pop(0)
        elif tie_breaker == "Queue (FIFO)":
            u = ready.pop(0)
        else:
            # Textbook Code Fragment 14.11 uses Python list .pop() (Stack / LIFO)
            u = ready.pop()

        topo.append(u)
        ranks[u] = len(topo)
        removed_vertices.add(u)

        outgoing = [(u, v) for v, _ in g.adj[u]]
        newly_ready: List[str] = []
        updates_desc: List[str] = []

        for _, v in outgoing:
            incount[v] -= 1
            removed_edges.append((u, v))
            updates_desc.append(f"`incount[{v}] → {incount[v]}`")
            if incount[v] == 0:
                ready.append(v)
                newly_ready.append(v)

        exp = (
            f"Pop **{u}** from `ready` and assign topological rank **#{ranks[u]}**. "
        )
        if updates_desc:
            exp += f"Remove outgoing edges and decrement neighbors: {', '.join(updates_desc)}."
        else:
            exp += f"**{u}** has no outgoing edges."
        if newly_ready:
            exp += f" Newly unconstrained (added to `ready`): **{', '.join(newly_ready)}**."

        snapshot(
            action=f"Order `{u}` (Rank #{ranks[u]})",
            explanation=exp,
            active_vertex=u,
            active_edges=outgoing,
        )

    is_dag = len(topo) == len(g.vertices)
    cycle_vertices = [v for v in g.vertices if v not in ranks]

    if is_dag:
        final_exp = (
            f"All **{len(g.vertices)}** vertices ordered! Graph is a valid **DAG**. "
            f"Topological ordering: `{' → '.join(topo)}`."
        )
    else:
        final_exp = (
            f"**Cycle Detected — Not a DAG!** `ready` became empty after ordering only "
            f"**{len(topo)}/{len(g.vertices)}** vertices. Remaining vertices trapped in or "
            f"dependent on a directed cycle: **{', '.join(cycle_vertices)}**."
        )

    snapshot(
        action="Topological Sort Complete" if is_dag else "Stopped — Directed Cycle Detected",
        explanation=final_exp,
        active_vertex=None,
        cycle_vertices=cycle_vertices,
    )

    trace_rows = [
        {
            "Step": s["step_num"],
            "Action": s["action"],
            "Selected u": s["active_vertex"] or "—",
            "Ready List": "[" + ", ".join(s["ready"]) + "]" if s["ready"] else "∅",
            "Topological Order (topo)": " → ".join(s["topo"]) if s["topo"] else "∅",
        }
        for s in steps
    ]

    return {
        "steps": steps,
        "trace_rows": trace_rows,
        "is_dag": is_dag,
        "topo_order": topo,
        "cycle_vertices": cycle_vertices,
    }


# ─────────────────────────────────────────────────────────────────────────────
#  6. SHORTEST PATHS — DIJKSTRA'S ALGORITHM
# ─────────────────────────────────────────────────────────────────────────────

def run_dijkstra_trace(g: GraphData, start: str) -> Dict[str, Any]:
    """
    Execute Dijkstra's Single-Source Shortest-Path Algorithm with step-by-step
    Cloud (S) extraction, Edge Relaxation, Priority Queue (Q) distance table
    history, and Shortest-Path Tree construction.
    """
    if g.has_negative_weights:
        return {
            "error": (
                "Dijkstra's algorithm requires all edge weights to be **non-negative** "
                "(w(u, v) ≥ 0). With negative edge weights, the greedy assumption "
                "(Proposition 14.23) breaks because a later path could reduce the distance "
                "to a vertex already finalized in the cloud S."
            ),
            "negative_edges": g.negative_edges,
            "steps": [],
            "trace_rows": [],
        }

    dist: Dict[str, float] = {v: math.inf for v in g.vertices}
    dist[start] = 0.0
    parents: Dict[str, Optional[str]] = {v: None for v in g.vertices}
    cloud: List[str] = []
    cloud_set: Set[str] = set()
    q_set: Set[str] = set(g.vertices)

    # Progressive Q-table history matching the lecture slides
    q_table_history: List[Dict[str, str]] = []
    steps: List[Dict[str, Any]] = []

    def make_q_row(iteration_label: str, extracted: Optional[str] = None) -> Dict[str, str]:
        row: Dict[str, str] = {"Iteration": iteration_label}
        for v in g.vertices:
            if v == extracted:
                row[v] = f"★ {fmt_num(dist[v])}"
            elif v in cloud_set:
                row[v] = "✓"
            else:
                row[v] = fmt_num(dist[v])
        row["Visited Cloud (S)"] = "{ " + ", ".join(cloud) + " }" if cloud else "∅"
        return row

    def snapshot(
        action: str,
        explanation: str,
        current_u: Optional[str] = None,
        relaxed_edges: Optional[List[Tuple[str, str]]] = None,
        checked_edges: Optional[List[Tuple[str, str]]] = None,
        relax_details: Optional[List[str]] = None,
    ) -> None:
        spt_edges = [
            (parents[v], v)
            for v in g.vertices
            if parents[v] is not None
        ]
        steps.append(
            {
                "step_num": len(steps),
                "action": action,
                "explanation": explanation,
                "dist": dict(dist),
                "parents": dict(parents),
                "cloud": list(cloud),
                "q_remaining": sorted(q_set, key=natural_sort_key),
                "current_u": current_u,
                "relaxed_edges": list(relaxed_edges or []),
                "checked_edges": list(checked_edges or []),
                "relax_details": list(relax_details or []),
                "spt_edges": spt_edges,
                "q_table_history": copy.deepcopy(q_table_history),
            }
        )

    # Step 0: Initialization
    q_table_history.append(make_q_row("Init"))
    snapshot(
        action=f"Initialize Dijkstra at source `{start}`",
        explanation=(
            f"Set `D[{start}] = 0` and `D[v] = ∞` for all other vertices. "
            f"Priority Queue `Q` contains all {len(g.vertices)} vertices; Visited Cloud `S = ∅`."
        ),
        current_u=start,
    )

    iteration = 0
    while q_set:
        # Select vertex u in Q with minimum D[u] (tie-break alphabetically)
        u = min(q_set, key=lambda v: (dist[v], natural_sort_key(v)))
        if math.isinf(dist[u]):
            remaining = sorted(q_set, key=natural_sort_key)
            snapshot(
                action="Stop — Remaining vertices unreachable",
                explanation=(
                    f"All remaining vertices in `Q` ({', '.join(remaining)}) have distance `∞` "
                    f"and cannot be reached from **{start}**."
                ),
                current_u=None,
            )
            break

        iteration += 1
        q_set.remove(u)
        cloud.append(u)
        cloud_set.add(u)

        # Record extraction row
        q_table_history.append(make_q_row(f"Extract #{iteration} ({u})", extracted=u))
        snapshot(
            action=f"Extract min `{u}` (D[{u}] = {fmt_num(dist[u])}) → Cloud S",
            explanation=(
                f"Extract **{u}** from Priority Queue `Q` with smallest distance "
                f"`D[{u}] = {fmt_num(dist[u])}` and pull **{u}** into the finalized Cloud "
                f"`S = {{{', '.join(cloud)}}}`."
            ),
            current_u=u,
        )

        # Relax all outgoing edges from u to vertices outside Cloud S
        relaxed_edges: List[Tuple[str, str]] = []
        checked_edges: List[Tuple[str, str]] = []
        relax_details: List[str] = []

        for v, w in g.adj[u]:
            if v in cloud_set:
                relax_details.append(f"({u}→{v}, w={fmt_num(w)}): skipped — `{v}` already in Cloud S.")
                continue
            checked_edges.append((u, v))
            cand = dist[u] + w
            old_d = dist[v]
            if cand < old_d:
                dist[v] = cand
                parents[v] = u
                relaxed_edges.append((u, v))
                relax_details.append(
                    f"({u}→{v}, w={fmt_num(w)}): **{fmt_num(dist[u])} + {fmt_num(w)} = {fmt_num(cand)} "
                    f"< {fmt_num(old_d)}** → **RELAXED** `D[{v}] = {fmt_num(cand)}`, `parent[{v}] = {u}`."
                )
            else:
                relax_details.append(
                    f"({u}→{v}, w={fmt_num(w)}): {fmt_num(dist[u])} + {fmt_num(w)} = {fmt_num(cand)} "
                    f"≥ {fmt_num(old_d)} → no improvement."
                )

        if checked_edges or relax_details:
            if relaxed_edges:
                q_table_history.append(make_q_row(f"After relax({u})"))
                exp = (
                    f"Relax neighbors of **{u}**: updated **{len(relaxed_edges)}** distance estimate(s): "
                    + ", ".join(f"`D[{v}] = {fmt_num(dist[v])}`" for _, v in relaxed_edges)
                    + "."
                )
            else:
                exp = (
                    f"Check neighbors of **{u}**: no distance estimates improved."
                )
            snapshot(
                action=f"Relax outgoing edges from `{u}`",
                explanation=exp,
                current_u=u,
                relaxed_edges=relaxed_edges,
                checked_edges=checked_edges,
                relax_details=relax_details,
            )

    # Final summary step
    snapshot(
        action="Dijkstra Complete",
        explanation=(
            f"Shortest paths from **{start}** finalized! Cloud `S = {{{', '.join(cloud)}}}` "
            f"covers **{len(cloud)}/{len(g.vertices)}** vertices."
        ),
        current_u=None,
    )

    # Final shortest-path summary table
    final_rows: List[Dict[str, str]] = []
    for v in g.vertices:
        path = reconstruct_path(parents, start, v)
        final_rows.append(
            {
                "Target Vertex": v,
                "Shortest Distance D[v]": fmt_num(dist[v]),
                "Predecessor": parents[v] or ("Source" if v == start else "—"),
                "Shortest Path": " → ".join(path) if path else "Unreachable",
            }
        )

    trace_rows = [
        {
            "Step": s["step_num"],
            "Action": s["action"],
            "Active u": s["current_u"] or "—",
            "Visited Cloud S": "{ " + ", ".join(s["cloud"]) + " }" if s["cloud"] else "∅",
            "Distances D": ", ".join(f"{v}:{fmt_num(s['dist'][v])}" for v in g.vertices),
        }
        for s in steps
    ]

    return {
        "error": None,
        "steps": steps,
        "trace_rows": trace_rows,
        "final_rows": final_rows,
        "final_dist": dist,
        "final_parents": parents,
        "cloud": cloud,
    }


# ─────────────────────────────────────────────────────────────────────────────
#  WORD (.DOCX) EXAM TRACE EXPORTER
# ─────────────────────────────────────────────────────────────────────────────

def _set_cell_shading(cell: Any, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def _set_table_borders(table: Any, color_hex: str = "CBD5E1") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{color_hex}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{color_hex}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color_hex}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def build_trace_docx(
    algo_name: str,
    g: GraphData,
    trace_rows: List[Dict[str, Any]],
    final_summary: str,
    extra_table_title: Optional[str] = None,
    extra_table_rows: Optional[List[Dict[str, Any]]] = None,
) -> bytes:
    """Build a polished, exam-ready .docx study summary and return its bytes."""
    doc = docx.Document()

    # Margins
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    # Title
    title_p = doc.add_paragraph()
    title_run = title_p.add_run(f"Graph Algorithms Helper — {algo_name}")
    title_run.bold = True
    title_run.font.size = Pt(18)
    title_run.font.color.rgb = RGBColor(0x1E, 0x3A, 0x5F)

    # Graph metadata summary
    meta_p = doc.add_paragraph()
    meta_run = meta_p.add_run(
        f"Graph Type: {'Directed' if g.directed else 'Undirected'}  |  "
        f"{'Weighted' if g.weighted else 'Unweighted'}  |  "
        f"|V| = {len(g.vertices)}  |  |E| = {len(g.simple_edges)}"
    )
    meta_run.font.size = Pt(10)
    meta_run.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    edges_preview = ", ".join(
        f"{u}{'→' if g.directed else '-'}{v}" + (f"({fmt_num(w)})" if g.weighted else "")
        for u, v, w in g.simple_edges
    )
    edges_p = doc.add_paragraph()
    edges_p.add_run("Vertices: ").bold = True
    edges_p.add_run(", ".join(g.vertices) + "\n")
    edges_p.add_run("Edges: ").bold = True
    edges_p.add_run(edges_preview or "None")
    for r in edges_p.runs:
        r.font.size = Pt(9.5)

    # Helper to render a styled table
    def add_styled_table(heading: str, rows: List[Dict[str, Any]]) -> None:
        if not rows:
            return
        h = doc.add_heading(heading, level=2)
        for run in h.runs:
            run.font.color.rgb = RGBColor(0x1F, 0x6A, 0xA5)

        cols = list(rows[0].keys())
        table = doc.add_table(rows=1 + len(rows), cols=len(cols))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(table)

        # Header row
        hdr_cells = table.rows[0].cells
        for j, col_name in enumerate(cols):
            hdr_cells[j].text = str(col_name)
            _set_cell_shading(hdr_cells[j], "1E3A5F")
            for p in hdr_cells[j].paragraphs:
                for run in p.runs:
                    run.bold = True
                    run.font.size = Pt(9)
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

        # Data rows
        for i, row_data in enumerate(rows):
            row_cells = table.rows[i + 1].cells
            bg = "F8FAFC" if i % 2 == 1 else "FFFFFF"
            for j, col_name in enumerate(cols):
                row_cells[j].text = str(row_data.get(col_name, ""))
                _set_cell_shading(row_cells[j], bg)
                for p in row_cells[j].paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(8.5)

    add_styled_table("Step-by-Step Trace", trace_rows)

    if extra_table_title and extra_table_rows:
        add_styled_table(extra_table_title, extra_table_rows)

    # Final Result Summary
    h_res = doc.add_heading("Final Result Summary", level=2)
    for run in h_res.runs:
        run.font.color.rgb = RGBColor(0x0F, 0x76, 0x6E)

    res_p = doc.add_paragraph()
    res_run = res_p.add_run(final_summary)
    res_run.font.size = Pt(10.5)
    res_run.bold = True

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()
