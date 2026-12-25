"""
visualizer.py — Deterministic NetworkX + Matplotlib graph rendering engine
for Graph Algorithms Helper.

Uses pure Python (Matplotlib Agg backend + NetworkX) with zero OS-level
binary dependencies (no Graphviz executable required) so it deploys cleanly
on Streamlit Community Cloud.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Set, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import networkx as nx

from graph_logic import GraphData, fmt_num


# ─────────────────────────────────────────────────────────────────────────────
#  LAYOUT & GEOMETRY HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def compute_layout(
    g: GraphData,
    preset_positions: Optional[Dict[str, Tuple[float, float]]] = None,
) -> Dict[str, Tuple[float, float]]:
    """
    Compute deterministic 2D positions for all vertices so nodes never jump
    between algorithm steps.
    """
    if not g.vertices:
        return {}

    if preset_positions and all(v in preset_positions for v in g.vertices):
        raw_pos = {v: preset_positions[v] for v in g.vertices}
    else:
        nxg = nx.DiGraph() if g.directed else nx.Graph()
        for v in g.vertices:
            nxg.add_node(v)
        for u, v, _ in g.simple_edges:
            nxg.add_edge(u, v)

        n = len(g.vertices)
        if n == 1:
            raw_pos = {g.vertices[0]: (0.0, 0.0)}
        elif n == 2:
            raw_pos = {g.vertices[0]: (-0.6, 0.0), g.vertices[1]: (0.6, 0.0)}
        elif n <= 6 and len(g.simple_edges) >= n - 1:
            raw_pos = nx.circular_layout(nxg)
        else:
            k_val = 1.6 / math.sqrt(max(n, 2))
            raw_pos = nx.spring_layout(nxg, seed=42, k=k_val, iterations=80)

    # Normalize cleanly to [0, 2.4] x [0, 1.5] preserving aspect feel
    xs = [float(p[0]) for p in raw_pos.values()]
    ys = [float(p[1]) for p in raw_pos.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 1e-6)
    span_y = max(max_y - min_y, 1e-6)

    norm_pos: Dict[str, Tuple[float, float]] = {}
    for v, (x, y) in raw_pos.items():
        nx_val = ((float(x) - min_x) / span_x) * 2.4 if max_x > min_x else 1.2
        ny_val = ((float(y) - min_y) / span_y) * 1.45 if max_y > min_y else 0.72
        norm_pos[v] = (nx_val, ny_val)
    return norm_pos


def _create_canvas(
    pos: Dict[str, Tuple[float, float]],
    title: str,
    figsize: Tuple[float, float] = (8.8, 5.2),
) -> Tuple[plt.Figure, plt.Axes]:
    """Create a clean, light-card Matplotlib canvas that stays readable in Light & Dark themes."""
    fig, ax = plt.subplots(figsize=figsize, dpi=150)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")

    if pos:
        xs = [p[0] for p in pos.values()]
        ys = [p[1] for p in pos.values()]
        pad_x = 0.42
        pad_y = 0.38
        ax.set_xlim(min(xs) - pad_x, max(xs) + pad_x)
        ax.set_ylim(min(ys) - pad_y, max(ys) + pad_y)
    else:
        ax.set_xlim(-1, 1)
        ax.set_ylim(-1, 1)

    ax.set_title(title, fontsize=12.5, fontweight="bold", color="#0F172A", pad=12)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor("#E2E8F0")
        spine.set_linewidth(1.1)

    return fig, ax


def _curve_rad(
    u: str,
    v: str,
    directed: bool,
    all_edge_pairs: Set[Tuple[str, str]],
    extra_curve: float = 0.0,
) -> float:
    """Return arc curvature so bidirectional directed edges never overlap."""
    if directed and (v, u) in all_edge_pairs:
        return 0.22 + extra_curve
    return extra_curve


def _draw_edge(
    ax: plt.Axes,
    pos: Dict[str, Tuple[float, float]],
    u: str,
    v: str,
    directed: bool,
    color: str = "#64748B",
    width: float = 1.8,
    style: str = "solid",
    alpha: float = 0.9,
    rad: float = 0.0,
    zorder: int = 2,
    arrowsize: float = 16.0,
    shrink: float = 19.0,
) -> None:
    """Draw a single directed or undirected edge with optional curvature."""
    p1 = pos[u]
    p2 = pos[v]
    arrowstyle = "-|>" if directed else "-"
    patch = mpatches.FancyArrowPatch(
        p1,
        p2,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle=arrowstyle,
        mutation_scale=arrowsize,
        linewidth=width,
        linestyle=style,
        color=color,
        alpha=alpha,
        shrinkA=shrink,
        shrinkB=shrink,
        zorder=zorder,
    )
    ax.add_patch(patch)


def _draw_edge_label(
    ax: plt.Axes,
    pos: Dict[str, Tuple[float, float]],
    u: str,
    v: str,
    label: str,
    rad: float = 0.0,
    color: str = "#0F172A",
    bg: str = "#FFFFFF",
    fontsize: float = 9.0,
    zorder: int = 6,
) -> None:
    """Place an edge weight label accurately on a straight or curved edge."""
    x1, y1 = pos[u]
    x2, y2 = pos[v]
    mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist > 1e-6:
        # Matplotlib arc3 with positive rad bends to the right of u -> v vector
        # (i.e. along (dy, -dx) normalized by 0.5 * rad * dist)
        if abs(rad) > 1e-4:
            offset = 0.5 * rad * dist
            mx += (dy / dist) * offset
            my += (-dx / dist) * offset
        else:
            # Slight perpendicular lift so label doesn't sit directly on thin line
            mx += (-dy / dist) * 0.055
            my += (dx / dist) * 0.055

    ax.text(
        mx,
        my,
        label,
        fontsize=fontsize,
        fontweight="bold",
        color=color,
        ha="center",
        va="center",
        zorder=zorder,
        bbox=dict(
            boxstyle="round,pad=0.16",
            facecolor=bg,
            edgecolor="none",
            alpha=0.88,
        ),
    )


def _draw_node(
    ax: plt.Axes,
    xy: Tuple[float, float],
    text: str,
    facecolor: str = "#EFF6FF",
    edgecolor: str = "#1E3A8A",
    textcolor: str = "#0F172A",
    radius: float = 0.135,
    linewidth: float = 2.0,
    fontsize: float = 10.5,
    halo_color: Optional[str] = None,
    dashed: bool = False,
    zorder: int = 4,
) -> None:
    """Draw a crisp circular vertex with optional outer highlight halo."""
    if halo_color:
        halo = mpatches.Circle(
            xy,
            radius=radius * 1.24,
            facecolor="none",
            edgecolor=halo_color,
            linewidth=3.2,
            alpha=0.85,
            zorder=zorder - 0.5,
        )
        ax.add_patch(halo)

    circle = mpatches.Circle(
        xy,
        radius=radius,
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=linewidth,
        linestyle="--" if dashed else "-",
        zorder=zorder,
    )
    ax.add_patch(circle)
    ax.text(
        xy[0],
        xy[1],
        text,
        fontsize=fontsize,
        fontweight="bold",
        color=textcolor,
        ha="center",
        va="center",
        zorder=zorder + 1,
    )


def _draw_node_badge(
    ax: plt.Axes,
    xy: Tuple[float, float],
    badge_text: str,
    bg: str = "#FEF3C7",
    border: str = "#D97706",
    fg: str = "#92400E",
    offset_y: float = 0.195,
    fontsize: float = 8.5,
) -> None:
    """Draw a compact pill badge directly above a vertex."""
    ax.text(
        xy[0],
        xy[1] + offset_y,
        badge_text,
        fontsize=fontsize,
        fontweight="bold",
        color=fg,
        ha="center",
        va="center",
        zorder=8,
        bbox=dict(
            boxstyle="round,pad=0.2",
            facecolor=bg,
            edgecolor=border,
            linewidth=1.0,
            alpha=0.96,
        ),
    )


def _add_legend(ax: plt.Axes, handles: List[Any], ncol: int = 4) -> None:
    """Render a clean bottom legend outside the graph area."""
    ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.02),
        ncol=ncol,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        fontsize=8.5,
        handlelength=2.0,
        columnspacing=1.2,
    )


# ─────────────────────────────────────────────────────────────────────────────
#  1. BASE GRAPH PREVIEW (FUNDAMENTALS TAB)
# ─────────────────────────────────────────────────────────────────────────────

def draw_base_graph(
    g: GraphData,
    pos: Dict[str, Tuple[float, float]],
    start_vertex: Optional[str] = None,
) -> plt.Figure:
    """Render the input graph with clean topology, edge weights, and start highlight."""
    title = (
        f"{'Directed' if g.directed else 'Undirected'} "
        f"{'Weighted' if g.weighted else 'Unweighted'} Graph  "
        f"(|V|={len(g.vertices)}, |E|={len(g.simple_edges)})"
    )
    fig, ax = _create_canvas(pos, title)
    edge_pairs = {(u, v) for u, v, _ in g.simple_edges}

    for u, v, w in g.simple_edges:
        rad = _curve_rad(u, v, g.directed, edge_pairs)
        is_neg = g.weighted and w < 0
        e_color = "#DC2626" if is_neg else "#475569"
        _draw_edge(ax, pos, u, v, g.directed, color=e_color, width=2.0, rad=rad)
        if g.weighted:
            _draw_edge_label(
                ax,
                pos,
                u,
                v,
                fmt_num(w),
                rad=rad,
                color="#DC2626" if is_neg else "#0F766E",
            )

    # Indicate self-loops visually if present
    for u, _, _ in g.self_loops:
        if u in pos:
            loop = mpatches.Circle(
                (pos[u][0], pos[u][1] + 0.14),
                radius=0.09,
                facecolor="none",
                edgecolor="#D97706",
                linewidth=1.8,
                linestyle="--",
                zorder=1.5,
            )
            ax.add_patch(loop)

    for v in g.vertices:
        is_start = v == start_vertex
        _draw_node(
            ax,
            pos[v],
            v,
            facecolor="#DBEAFE" if is_start else "#EFF6FF",
            edgecolor="#1D4ED8" if is_start else "#334155",
            halo_color="#2563EB" if is_start else None,
        )

    handles = [
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#DBEAFE", markeredgecolor="#1D4ED8", label=f"Start Vertex ({start_vertex})"),
        mlines.Line2D([], [], color="#475569", lw=2, label="Edge"),
    ]
    if g.has_negative_weights:
        handles.append(mlines.Line2D([], [], color="#DC2626", lw=2, label="Negative-Weight Edge"))
    if g.has_self_loops:
        handles.append(mlines.Line2D([], [], color="#D97706", lw=1.8, ls="--", label="Self-Loop (non-simple)"))
    _add_legend(ax, handles, ncol=len(handles))
    fig.tight_layout()
    return fig


# ─────────────────────────────────────────────────────────────────────────────
#  2. BFS STEP VISUALIZER
# ─────────────────────────────────────────────────────────────────────────────

def draw_bfs_step(
    g: GraphData,
    pos: Dict[str, Tuple[float, float]],
    step: Dict[str, Any],
    show_tree_only: bool = False,
    highlight_path: Optional[List[str]] = None,
) -> plt.Figure:
    """Render a BFS step using White / Grey / Black vertex coloring and level badges."""
    title = f"BFS — Step {step['step_num']}: {step['action']}"
    fig, ax = _create_canvas(pos, title)

    edge_pairs = {(u, v) for u, v, _ in g.simple_edges}
    tree_set: Set[Tuple[str, str]] = set(step["tree_edges"])
    nontree_set: Set[Tuple[str, str]] = set(step["non_tree_edges"])
    active_edge = step.get("active_edge")

    path_edges: Set[Tuple[str, str]] = set()
    if highlight_path and len(highlight_path) >= 2:
        for a, b in zip(highlight_path[:-1], highlight_path[1:]):
            path_edges.add((a, b))
            if not g.directed:
                path_edges.add((b, a))

    # Draw base/unexplored edges first
    if not show_tree_only:
        for u, v, _ in g.simple_edges:
            in_tree = (u, v) in tree_set or (not g.directed and (v, u) in tree_set)
            in_nt = (u, v) in nontree_set or (not g.directed and (v, u) in nontree_set)
            if in_tree or in_nt:
                continue
            rad = _curve_rad(u, v, g.directed, edge_pairs)
            _draw_edge(ax, pos, u, v, g.directed, color="#CBD5E1", width=1.6, rad=rad, alpha=0.85, zorder=1.5)

        # Draw non-tree (cross) edges in dashed magenta/pink
        for u, v in step["non_tree_edges"]:
            rad = _curve_rad(u, v, g.directed, edge_pairs)
            is_active = active_edge == (u, v)
            _draw_edge(
                ax,
                pos,
                u,
                v,
                directed=True if g.directed else False,
                color="#EC4899",
                width=2.8 if is_active else 2.0,
                style="--",
                rad=rad,
                zorder=2.5,
            )

    # Draw tree (discovery) edges as bold directed discovery arrows
    for u, v in step["tree_edges"]:
        rad = _curve_rad(u, v, g.directed, edge_pairs)
        in_hl = (u, v) in path_edges
        is_active = active_edge == (u, v)
        e_color = "#10B981" if in_hl else ("#DC2626" if is_active else "#2563EB")
        _draw_edge(
            ax,
            pos,
            u,
            v,
            directed=True,
            color=e_color,
            width=3.6 if (in_hl or is_active) else 2.7,
            rad=rad,
            zorder=3.2,
            arrowsize=17.5,
        )

    # Draw nodes with White / Grey / Black convention
    color_styles = {
        "WHITE": ("#FFFFFF", "#334155", "#0F172A"),
        "GREY": ("#94A3B8", "#1E293B", "#0F172A"),
        "BLACK": ("#0F172A", "#0F172A", "#FFFFFF"),
    }
    for v in g.vertices:
        col = step["colors"][v]
        fc, ec, tc = color_styles[col]
        is_curr = v == step.get("current_u")
        in_hl_node = bool(highlight_path and v in highlight_path)
        halo = "#10B981" if in_hl_node else ("#F59E0B" if is_curr else None)
        _draw_node(ax, pos[v], v, facecolor=fc, edgecolor=ec, textcolor=tc, halo_color=halo)

        d_val = step["distances"][v]
        d_txt = f"d={d_val}" if d_val is not None else "d=∞"
        _draw_node_badge(
            ax,
            pos[v],
            d_txt,
            bg="#DBEAFE" if d_val is not None else "#F1F5F9",
            border="#2563EB" if d_val is not None else "#94A3B8",
            fg="#1E3A8A" if d_val is not None else "#64748B",
        )

    handles = [
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#FFFFFF", markeredgecolor="#334155", label="WHITE (Unvisited)"),
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#94A3B8", markeredgecolor="#1E293B", label="GREY (In Queue)"),
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#0F172A", markeredgecolor="#0F172A", label="BLACK (Explored)"),
        mlines.Line2D([], [], color="#2563EB", lw=2.8, label="Tree Edge"),
        mlines.Line2D([], [], color="#EC4899", lw=2.0, ls="--", label="Non-Tree / Cross"),
    ]
    if highlight_path:
        handles.append(mlines.Line2D([], [], color="#10B981", lw=3.4, label="Shortest Hop Path"))
    _add_legend(ax, handles, ncol=3)
    fig.tight_layout()
    return fig


# ─────────────────────────────────────────────────────────────────────────────
#  3. DFS & EDGE CLASSIFICATION VISUALIZER
# ─────────────────────────────────────────────────────────────────────────────

DFS_EDGE_COLORS = {
    "Tree": "#DC2626",      # Red
    "Back": "#16A34A",      # Green
    "Forward": "#9333EA",   # Purple
    "Cross": "#2563EB",     # Blue
}


def draw_dfs_step(
    g: GraphData,
    pos: Dict[str, Tuple[float, float]],
    step: Dict[str, Any],
) -> plt.Figure:
    """Render a DFS step with White / Yellow / Black nodes, d|f timestamps, and classified edges."""
    title = f"DFS — Step {step['step_num']} (time = {step['time']}): {step['action']}"
    fig, ax = _create_canvas(pos, title, figsize=(9.2, 5.4))

    edge_pairs = {(u, v) for u, v, _ in g.simple_edges}
    edge_classes: Dict[Tuple[str, str], str] = step["edge_classes"]
    active_edge = step.get("active_edge")

    # Draw unclassified edges in muted grey
    for u, v, _ in g.simple_edges:
        classified = (u, v) in edge_classes or (not g.directed and (v, u) in edge_classes)
        if classified:
            continue
        rad = _curve_rad(u, v, g.directed, edge_pairs)
        _draw_edge(ax, pos, u, v, g.directed, color="#CBD5E1", width=1.6, rad=rad, alpha=0.85, zorder=1.5)

    # Draw classified edges with color coding
    for (u, v), cls in edge_classes.items():
        rad = _curve_rad(u, v, g.directed, edge_pairs)
        is_active = active_edge == (u, v)
        col = DFS_EDGE_COLORS.get(cls, "#475569")
        style = "--" if cls in ("Back", "Forward", "Cross") else "solid"
        _draw_edge(
            ax,
            pos,
            u,
            v,
            directed=True if (g.directed or cls == "Tree") else False,
            color=col,
            width=3.5 if is_active else (2.7 if cls == "Tree" else 2.2),
            style=style,
            rad=rad,
            zorder=3.2 if is_active else 2.6,
            arrowsize=17.5,
        )

    # Draw nodes showing vertex name + d|f timestamps
    node_styles = {
        "WHITE": ("#FFFFFF", "#334155", "#0F172A"),
        "YELLOW": ("#FDE047", "#B45309", "#0F172A"),
        "BLACK": ("#0F172A", "#0F172A", "#FFFFFF"),
    }
    for v in g.vertices:
        col = step["colors"][v]
        fc, ec, tc = node_styles[col]
        d_val = step["disc"][v]
        f_val = step["fin"][v]
        ts = f"{d_val if d_val is not None else '–'} | {f_val if f_val is not None else '–'}"
        label = f"{v}\n{ts}"
        is_curr = v == step.get("current_u")
        _draw_node(
            ax,
            pos[v],
            label,
            facecolor=fc,
            edgecolor=ec,
            textcolor=tc,
            radius=0.155,
            fontsize=8.8,
            halo_color="#F97316" if is_curr else None,
        )

    handles = [
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#FFFFFF", markeredgecolor="#334155", label="WHITE"),
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#FDE047", markeredgecolor="#B45309", label="YELLOW (Active)"),
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#0F172A", markeredgecolor="#0F172A", label="BLACK (Finished)"),
        mlines.Line2D([], [], color=DFS_EDGE_COLORS["Tree"], lw=2.8, label="Tree Edge"),
        mlines.Line2D([], [], color=DFS_EDGE_COLORS["Back"], lw=2.3, ls="--", label="Back Edge (Cycle)"),
    ]
    if g.directed:
        handles.extend(
            [
                mlines.Line2D([], [], color=DFS_EDGE_COLORS["Forward"], lw=2.3, ls="--", label="Forward Edge"),
                mlines.Line2D([], [], color=DFS_EDGE_COLORS["Cross"], lw=2.3, ls="--", label="Cross Edge"),
            ]
        )
    _add_legend(ax, handles, ncol=4)
    fig.tight_layout()
    return fig


# ─────────────────────────────────────────────────────────────────────────────
#  4. FLOYD-WARSHALL TRANSITIVE CLOSURE VISUALIZER
# ─────────────────────────────────────────────────────────────────────────────

def draw_floyd_warshall_step(
    g: GraphData,
    pos: Dict[str, Tuple[float, float]],
    step: Dict[str, Any],
) -> plt.Figure:
    """Render Floyd-Warshall round G_k highlighting pivot v_k, supporting edges, and new closure edges."""
    k = step["round_k"]
    vk = step["vk"]
    verts = step["verts"]
    title = (
        r"Floyd-Warshall Transitive Closure — $G_0$ (Initial Graph)"
        if k == 0
        else f"Floyd-Warshall — Round k = {k}: Pivot $v_{{{k}}}$ = {vk}  (+{len(step['new_edges'])} new edges)"
    )
    fig, ax = _create_canvas(pos, title)

    existing_set = set(step["existing_edges"])
    new_set = set(step["new_edges"])
    support_set = set(step["supporting_edges"])
    all_pairs = existing_set | new_set

    # Draw existing non-supporting edges
    for u, v in step["existing_edges"]:
        if (u, v) in support_set:
            continue
        rad = _curve_rad(u, v, True, all_pairs)
        _draw_edge(ax, pos, u, v, directed=True, color="#94A3B8", width=1.4, alpha=0.65, rad=rad, zorder=1.5, arrowsize=13.0)

    # Draw supporting edges (v_i -> v_k) and (v_k -> v_j) as dashed amber/blue
    for u, v in step["supporting_edges"]:
        rad = _curve_rad(u, v, True, all_pairs)
        _draw_edge(ax, pos, u, v, directed=True, color="#D97706", width=2.4, style="--", alpha=0.95, rad=rad, zorder=2.6, arrowsize=16.0)

    # Draw newly added closure edges (v_i -> v_j) as thick emerald arrows
    for u, v in step["new_edges"]:
        rad = _curve_rad(u, v, True, all_pairs, extra_curve=0.06 if (v, u) not in all_pairs else 0.0)
        _draw_edge(ax, pos, u, v, directed=True, color="#059669", width=3.3, alpha=0.98, rad=rad, zorder=3.5, arrowsize=18.5)

    for idx, v in enumerate(verts, start=1):
        is_pivot = v == vk
        _draw_node(
            ax,
            pos[v],
            v,
            facecolor="#FEF08A" if is_pivot else "#EFF6FF",
            edgecolor="#CA8A04" if is_pivot else "#334155",
            halo_color="#EAB308" if is_pivot else None,
        )
        _draw_node_badge(
            ax,
            pos[v],
            f"$v_{{{idx}}}$",
            bg="#FEF9C3" if is_pivot else "#F1F5F9",
            border="#CA8A04" if is_pivot else "#94A3B8",
            fg="#854D0E" if is_pivot else "#475569",
        )

    handles = [
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#FEF08A", markeredgecolor="#CA8A04", label=f"Pivot $v_k$ ({vk or 'None'})"),
        mlines.Line2D([], [], color="#94A3B8", lw=1.6, label=r"Existing Edge in $G_{k-1}$"),
        mlines.Line2D([], [], color="#D97706", lw=2.4, ls="--", label=r"Supporting ($v_i \to v_k$, $v_k \to v_j$)"),
        mlines.Line2D([], [], color="#059669", lw=3.2, label=r"New Closure Edge ($v_i \to v_j$)"),
    ]
    _add_legend(ax, handles, ncol=2)
    fig.tight_layout()
    return fig


# ─────────────────────────────────────────────────────────────────────────────
#  5. TOPOLOGICAL SORT (KAHN'S ALGORITHM) VISUALIZER
# ─────────────────────────────────────────────────────────────────────────────

def draw_topo_step(
    g: GraphData,
    pos: Dict[str, Tuple[float, float]],
    step: Dict[str, Any],
) -> plt.Figure:
    """Render a Kahn's Topological Sort step showing live incount, ready nodes, ranks, and dashed removed edges."""
    title = f"Topological Sort — Step {step['step_num']}: {step['action']}"
    fig, ax = _create_canvas(pos, title)

    edge_pairs = {(u, v) for u, v, _ in g.simple_edges}
    removed_edges = set(step["removed_edges"])
    active_edges = set(step["active_edges"])
    removed_verts = set(step["removed_vertices"])
    ready_set = set(step["ready"])
    cycle_set = set(step["cycle_vertices"])
    active_v = step.get("active_vertex")

    for u, v, _ in g.simple_edges:
        rad = _curve_rad(u, v, True, edge_pairs)
        if (u, v) in active_edges:
            _draw_edge(ax, pos, u, v, True, color="#2563EB", width=3.1, rad=rad, zorder=3.0, arrowsize=17.5)
        elif (u, v) in removed_edges:
            _draw_edge(ax, pos, u, v, True, color="#CBD5E1", width=1.4, style="--", alpha=0.75, rad=rad, zorder=1.5, arrowsize=13.0)
        else:
            in_cyc = u in cycle_set and v in cycle_set
            _draw_edge(
                ax,
                pos,
                u,
                v,
                True,
                color="#DC2626" if in_cyc else "#475569",
                width=2.5 if in_cyc else 2.0,
                rad=rad,
                zorder=2.4,
            )

    for v in g.vertices:
        if v == active_v:
            fc, ec, tc, halo, dashed = "#FDE047", "#B45309", "#0F172A", "#2563EB", False
        elif v in removed_verts:
            fc, ec, tc, halo, dashed = "#F1F5F9", "#94A3B8", "#64748B", None, True
        elif v in cycle_set:
            fc, ec, tc, halo, dashed = "#FEE2E2", "#DC2626", "#991B1B", "#DC2626", False
        elif v in ready_set:
            fc, ec, tc, halo, dashed = "#CCFBF1", "#0D9488", "#115E59", "#14B8A6", False
        else:
            fc, ec, tc, halo, dashed = "#FFFFFF", "#334155", "#0F172A", None, False

        _draw_node(ax, pos[v], v, facecolor=fc, edgecolor=ec, textcolor=tc, halo_color=halo, dashed=dashed)

        if v in step["ranks"]:
            badge_txt = f"Rank #{step['ranks'][v]}"
            _draw_node_badge(ax, pos[v], badge_txt, bg="#DCFCE7", border="#16A34A", fg="#166534")
        else:
            inc = step["incount"][v]
            _draw_node_badge(
                ax,
                pos[v],
                f"in={inc}",
                bg="#CCFBF1" if inc == 0 else ("#FEE2E2" if v in cycle_set else "#F1F5F9"),
                border="#0D9488" if inc == 0 else ("#DC2626" if v in cycle_set else "#64748B"),
                fg="#115E59" if inc == 0 else ("#991B1B" if v in cycle_set else "#334155"),
            )

    handles = [
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#CCFBF1", markeredgecolor="#0D9488", label="Ready (in=0)"),
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#FDE047", markeredgecolor="#B45309", label="Selected Now"),
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#F1F5F9", markeredgecolor="#94A3B8", label="Ordered (Removed)"),
        mlines.Line2D([], [], color="#CBD5E1", lw=1.6, ls="--", label="Removed Edge"),
    ]
    if cycle_set:
        handles.append(mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#FEE2E2", markeredgecolor="#DC2626", label="Blocked (Cycle)"))
    _add_legend(ax, handles, ncol=3)
    fig.tight_layout()
    return fig


# ─────────────────────────────────────────────────────────────────────────────
#  6. DIJKSTRA'S SHORTEST PATH VISUALIZER
# ─────────────────────────────────────────────────────────────────────────────

def draw_dijkstra_step(
    g: GraphData,
    pos: Dict[str, Tuple[float, float]],
    step: Dict[str, Any],
    highlight_path: Optional[List[str]] = None,
    show_spt_only: bool = False,
) -> plt.Figure:
    """Render a Dijkstra step with Cloud S (rose), Unvisited Q (yellow), D[v] labels, and relaxation arrows."""
    title = f"Dijkstra's Algorithm — Step {step['step_num']}: {step['action']}"
    fig, ax = _create_canvas(pos, title)

    edge_pairs = {(u, v) for u, v, _ in g.simple_edges}
    cloud_set = set(step["cloud"])
    spt_set = set(step["spt_edges"])
    relaxed_set = set(step["relaxed_edges"])
    checked_set = set(step["checked_edges"])
    curr_u = step.get("current_u")

    path_edges: Set[Tuple[str, str]] = set()
    if highlight_path and len(highlight_path) >= 2:
        for a, b in zip(highlight_path[:-1], highlight_path[1:]):
            path_edges.add((a, b))
            if not g.directed:
                path_edges.add((b, a))

    # Draw edges
    for u, v, w in g.simple_edges:
        in_spt = (u, v) in spt_set or (not g.directed and (v, u) in spt_set)
        in_relaxed = (u, v) in relaxed_set or (not g.directed and (v, u) in relaxed_set)
        in_checked = (u, v) in checked_set or (not g.directed and (v, u) in checked_set)
        in_path = (u, v) in path_edges

        if show_spt_only and not (in_spt or in_path):
            continue

        rad = _curve_rad(u, v, g.directed, edge_pairs)
        draw_dir = g.directed
        eu, ev = u, v

        # Orient SPT / relaxed arrows along discovery direction even on undirected graphs
        if not g.directed and (v, u) in spt_set:
            eu, ev = v, u
            draw_dir = True
        elif not g.directed and (u, v) in spt_set:
            draw_dir = True
        if not g.directed and (v, u) in relaxed_set:
            eu, ev = v, u
            draw_dir = True
        elif not g.directed and (u, v) in relaxed_set:
            draw_dir = True

        if in_path:
            color, width, style, z = "#059669", 3.8, "solid", 3.8
        elif in_relaxed:
            color, width, style, z = "#DC2626", 3.4, "solid", 3.5
        elif in_checked:
            color, width, style, z = "#F59E0B", 2.4, "--", 2.8
        elif in_spt:
            color, width, style, z = "#1D4ED8", 2.9, "solid", 3.0
        else:
            color, width, style, z = "#94A3B8", 1.6, "solid", 1.6

        _draw_edge(
            ax,
            pos,
            eu,
            ev,
            directed=draw_dir,
            color=color,
            width=width,
            style=style,
            rad=rad,
            zorder=z,
            arrowsize=17.5 if width >= 2.8 else 14.5,
        )
        _draw_edge_label(
            ax,
            pos,
            u,
            v,
            fmt_num(w),
            rad=rad,
            color="#DC2626" if in_relaxed else ("#059669" if in_path else "#0F766E"),
        )

    # Draw vertices: Rose/Pink for Cloud S, Yellow for Unvisited Q (matches slide deck!)
    for v in g.vertices:
        in_cloud = v in cloud_set
        in_hl = bool(highlight_path and v in highlight_path)
        fc = "#FECDD3" if in_cloud else "#FEF08A"
        ec = "#BE123C" if in_cloud else "#A16207"
        halo = "#059669" if in_hl else ("#2563EB" if v == curr_u else None)
        _draw_node(ax, pos[v], v, facecolor=fc, edgecolor=ec, textcolor="#0F172A", halo_color=halo)

        d_str = fmt_num(step["dist"][v])
        _draw_node_badge(
            ax,
            pos[v],
            f"D={d_str}",
            bg="#FFE4E6" if in_cloud else "#FEF9C3",
            border="#BE123C" if in_cloud else "#CA8A04",
            fg="#9F1239" if in_cloud else "#854D0E",
        )

    handles = [
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#FECDD3", markeredgecolor="#BE123C", label="Visited Cloud (S)"),
        mlines.Line2D([], [], color="none", marker="o", markersize=9, markerfacecolor="#FEF08A", markeredgecolor="#A16207", label="Unvisited (Q)"),
        mlines.Line2D([], [], color="#DC2626", lw=3.2, label="Relaxed Edge"),
        mlines.Line2D([], [], color="#1D4ED8", lw=2.8, label="Shortest-Path Tree"),
    ]
    if highlight_path:
        handles.append(mlines.Line2D([], [], color="#059669", lw=3.6, label="Selected Shortest Path"))
    _add_legend(ax, handles, ncol=3)
    fig.tight_layout()
    return fig
