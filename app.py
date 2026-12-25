"""
Graph Algorithms Helper — Streamlit Web Application
====================================================
An interactive visual learning and exam-preparation utility for undergraduate
Data Structures & Algorithms (DSA) students studying Graph Algorithms
(Goodrich & Tamassia Chapter 14, Sections 14.1–14.6 & CLRS conventions).

Run locally:   streamlit run app.py
Deploy:        Push to GitHub → connect to Streamlit Community Cloud
"""

from __future__ import annotations

import html
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from graph_logic import (
    GraphData,
    analyze_graph_fundamentals,
    build_trace_docx,
    fmt_num,
    parse_edge_list,
    reconstruct_path,
    run_bfs_trace,
    run_dfs_trace,
    run_dijkstra_trace,
    run_floyd_warshall_trace,
    run_topological_sort_trace,
)
from presets import PRESETS, get_preset, get_preset_names
from visualizer import (
    compute_layout,
    draw_base_graph,
    draw_bfs_step,
    draw_dfs_step,
    draw_dijkstra_step,
    draw_floyd_warshall_step,
    draw_topo_step,
)


# ─────────────────────────────────────────────────────────────────────────────
#  PAGE CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Graph Algorithms Helper",
    page_icon="🕸️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ─────────────────────────────────────────────────────────────────────────────
#  THEME-SAFE CUSTOM CSS (LIGHT & DARK MODE COMPATIBLE)
# ─────────────────────────────────────────────────────────────────────────────

st.markdown(
    """
<style>
    /* ── Header banner ── */
    .hero-banner {
        background: linear-gradient(135deg, #1d4ed8 0%, #0f766e 55%, #1e293b 100%);
        padding: 1.85rem 2.2rem;
        border-radius: 16px;
        margin-bottom: 1.25rem;
        text-align: center;
        box-shadow: 0 6px 20px rgba(15, 23, 42, 0.14);
    }
    .hero-banner h1 {
        color: #ffffff !important;
        font-size: 2.05rem;
        margin: 0 0 0.35rem 0;
        letter-spacing: -0.3px;
    }
    .hero-banner p {
        color: #dbeafe;
        font-size: 1.0rem;
        margin: 0;
    }

    /* ── Theme-safe step explanation box ── */
    .step-card {
        background: rgba(37, 99, 235, 0.08);
        border-left: 4px solid #2563eb;
        border-top: 1px solid rgba(148, 163, 184, 0.25);
        border-right: 1px solid rgba(148, 163, 184, 0.25);
        border-bottom: 1px solid rgba(148, 163, 184, 0.25);
        padding: 0.9rem 1.2rem;
        border-radius: 0 10px 10px 0;
        margin: 0.65rem 0 0.95rem 0;
    }
    .step-card .step-kicker {
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        color: #2563eb;
        margin-bottom: 0.25rem;
    }

    /* ── Result / Highlight cards ── */
    .result-box {
        background: rgba(16, 185, 129, 0.10);
        border-left: 4px solid #10b981;
        border-top: 1px solid rgba(16, 185, 129, 0.25);
        border-right: 1px solid rgba(16, 185, 129, 0.25);
        border-bottom: 1px solid rgba(16, 185, 129, 0.25);
        padding: 0.85rem 1.2rem;
        border-radius: 0 10px 10px 0;
        margin: 0.75rem 0;
    }
    .result-box .lbl {
        color: #10b981;
        font-weight: 700;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .result-box .val {
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 1.08rem;
        font-weight: 600;
        margin-top: 0.25rem;
        word-break: break-word;
    }

    /* ── Queue / Stack / Set pill chips ── */
    .pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.4rem;
        align-items: center;
        margin: 0.35rem 0 0.65rem 0;
    }
    .pill {
        display: inline-block;
        padding: 0.22rem 0.68rem;
        border-radius: 999px;
        font-size: 0.84rem;
        font-weight: 600;
        font-family: 'Consolas', 'Courier New', monospace;
        border: 1px solid rgba(148, 163, 184, 0.45);
        background: rgba(148, 163, 184, 0.12);
    }
    .pill-blue {
        background: rgba(37, 99, 235, 0.14);
        border-color: rgba(37, 99, 235, 0.45);
        color: #3b82f6;
    }
    .pill-teal {
        background: rgba(13, 148, 136, 0.14);
        border-color: rgba(13, 148, 136, 0.45);
        color: #14b8a6;
    }
    .pill-amber {
        background: rgba(217, 119, 6, 0.15);
        border-color: rgba(217, 119, 6, 0.45);
        color: #d97706;
    }
    .pill-rose {
        background: rgba(225, 29, 72, 0.14);
        border-color: rgba(225, 29, 72, 0.45);
        color: #e11d48;
    }

    /* ── Compact status badges ── */
    .meta-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
        margin-bottom: 0.6rem;
    }

    /* ── Tab spacing ── */
    .stTabs [data-baseweb="tab-list"] { gap: 6px; }
    .stTabs [data-baseweb="tab"] { padding: 8px 16px; font-weight: 600; }

    /* Hide Streamlit footer chrome */
    footer { visibility: hidden; }
</style>
""",
    unsafe_allow_html=True,
)


# ─────────────────────────────────────────────────────────────────────────────
#  SESSION STATE INITIALIZATION & PRESET CALLBACKS
# ─────────────────────────────────────────────────────────────────────────────

DEFAULT_PRESET = get_preset_names()[0]


def _load_preset_into_state(preset_name: str) -> None:
    """Populate sidebar widgets from a selected preset."""
    cfg = get_preset(preset_name)
    st.session_state["directed_toggle"] = cfg["directed"]
    st.session_state["weighted_toggle"] = cfg["weighted"]
    st.session_state["edges_input"] = cfg["edges_text"]
    st.session_state["preferred_start"] = cfg["start"]
    st.session_state["preset_positions"] = cfg["positions"]
    st.session_state["trace_cache"] = {}
    for k in ("bfs_step", "dfs_step", "fw_step", "topo_step", "dijk_step"):
        st.session_state[k] = 0


def _on_preset_change() -> None:
    sel = st.session_state.get("preset_selector", DEFAULT_PRESET)
    if sel in PRESETS:
        _load_preset_into_state(sel)


if "initialized" not in st.session_state:
    st.session_state["initialized"] = True
    st.session_state["preset_selector"] = DEFAULT_PRESET
    st.session_state["last_graph_sig"] = None
    st.session_state["trace_cache"] = {}
    _load_preset_into_state(DEFAULT_PRESET)


# ─────────────────────────────────────────────────────────────────────────────
#  REUSABLE UI HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _set_step(key: str, value: int) -> None:
    st.session_state[key] = value


def _delta_step(key: str, delta: int, max_idx: int) -> None:
    curr = int(st.session_state.get(key, 0))
    st.session_state[key] = max(0, min(max_idx, curr + delta))


def render_step_controls(step_key: str, total_steps: int) -> int:
    """
    Render synchronized First / Prev / Next / Final buttons + Step Slider.
    Uses on_click callbacks so button presses never conflict with slider state.
    """
    max_idx = max(0, total_steps - 1)
    curr = int(st.session_state.get(step_key, 0))
    curr = max(0, min(max_idx, curr))
    st.session_state[step_key] = curr

    c1, c2, c3, c4, c5 = st.columns([1.0, 1.15, 3.6, 1.15, 1.25], vertical_alignment="bottom")
    with c1:
        st.button(
            "⏮ Start",
            key=f"{step_key}_btn_first",
            on_click=_set_step,
            args=(step_key, 0),
            disabled=(curr == 0),
            width="stretch",
        )
    with c2:
        st.button(
            "◀ Prev",
            key=f"{step_key}_btn_prev",
            on_click=_delta_step,
            args=(step_key, -1, max_idx),
            disabled=(curr == 0),
            width="stretch",
        )
    with c3:
        if max_idx > 0:
            st.slider(
                "Step",
                min_value=0,
                max_value=max_idx,
                key=step_key,
                label_visibility="collapsed",
            )
        else:
            st.caption("Single step (0 / 0)")
    with c4:
        st.button(
            "Next ▶",
            key=f"{step_key}_btn_next",
            on_click=_delta_step,
            args=(step_key, 1, max_idx),
            disabled=(curr >= max_idx),
            width="stretch",
        )
    with c5:
        st.button(
            "Final ⏭",
            key=f"{step_key}_btn_last",
            on_click=_set_step,
            args=(step_key, max_idx),
            disabled=(curr >= max_idx),
            type="primary",
            width="stretch",
        )

    return int(st.session_state[step_key])


def render_step_explanation(step_idx: int, total_steps: int, action: str, explanation: str) -> None:
    """Render a theme-safe explanation box for the current algorithm step."""
    safe_action = html.escape(action)
    st.markdown(
        f"""
        <div class="step-card">
            <div class="step-kicker">Step {step_idx} of {total_steps - 1} · {safe_action}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(explanation)


def render_pills(items: List[str], empty_label: str = "∅ (Empty)", style_class: str = "pill-blue") -> None:
    """Render a horizontal list of styled pill badges."""
    if not items:
        st.markdown(
            f'<div class="pill-row"><span class="pill">{html.escape(empty_label)}</span></div>',
            unsafe_allow_html=True,
        )
        return
    pills_html = "".join(
        f'<span class="pill {style_class}">{html.escape(str(item))}</span>'
        for item in items
    )
    st.markdown(f'<div class="pill-row">{pills_html}</div>', unsafe_allow_html=True)


def render_figure(fig: plt.Figure) -> None:
    """Render a Matplotlib figure cleanly and close it immediately to avoid memory leaks."""
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def get_cached_trace(cache_key: Tuple[Any, ...], compute_fn: Any, *args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Retrieve or compute an algorithm trace stored in session_state."""
    cache: Dict[Tuple[Any, ...], Dict[str, Any]] = st.session_state.setdefault("trace_cache", {})
    if cache_key not in cache:
        cache[cache_key] = compute_fn(*args, **kwargs)
    return cache[cache_key]


# ─────────────────────────────────────────────────────────────────────────────
#  SIDEBAR — PRESETS & CUSTOM GRAPH BUILDER
# ─────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 🛠️ Graph Builder")

    preset_options = get_preset_names()
    selected_preset = st.selectbox(
        "Exam / Lecture Preset",
        options=preset_options,
        key="preset_selector",
        on_change=_on_preset_change,
        help="Pick a built-in textbook/slide example, or edit the edges below to create your own graph.",
    )

    preset_cfg = get_preset(selected_preset)
    st.caption(preset_cfg["description"])
    if st.button("↺ Reset to Selected Preset", width="stretch"):
        _load_preset_into_state(selected_preset)
        st.rerun()

    st.divider()

    col_d, col_w = st.columns(2)
    with col_d:
        directed = st.toggle("Directed", key="directed_toggle")
    with col_w:
        weighted = st.toggle("Weighted", key="weighted_toggle")

    edges_text = st.text_area(
        "Edges (one per line)",
        key="edges_input",
        height=230,
        help=(
            "Accepted formats:\n"
            "• A -> B : 10  or  A->B(10)\n"
            "• A - B  or  A B 5  or  A, B, 5\n"
            "• Z  (isolated vertex)\n"
            "• # comment"
        ),
    )

    # Parse graph live
    graph, parse_errors, parse_warnings = parse_edge_list(
        edges_text,
        directed=directed,
        weighted=weighted,
    )

    start_vertex: Optional[str] = None
    if graph is not None:
        pref = st.session_state.get("preferred_start")
        default_idx = graph.vertices.index(pref) if pref in graph.vertices else 0
        start_vertex = st.selectbox(
            "Start / Source Vertex",
            options=graph.vertices,
            index=default_idx,
            help="Source vertex used by BFS, DFS, and Dijkstra's Algorithm.",
        )
        st.session_state["preferred_start"] = start_vertex

        st.divider()
        st.markdown("**Quick Graph Status**")
        st.markdown(
            f'<div class="meta-strip">'
            f'<span class="pill pill-blue">{"Directed" if graph.directed else "Undirected"}</span>'
            f'<span class="pill pill-teal">{"Weighted" if graph.weighted else "Unweighted"}</span>'
            f'<span class="pill">|V| = {len(graph.vertices)}</span>'
            f'<span class="pill">|E| = {len(graph.simple_edges)}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )

    if parse_warnings:
        for w_msg in parse_warnings:
            st.warning(w_msg)


# ─────────────────────────────────────────────────────────────────────────────
#  STATE INVALIDATION ON GRAPH / START CHANGE
# ─────────────────────────────────────────────────────────────────────────────

if graph is not None and start_vertex is not None:
    current_sig = (graph.signature(), start_vertex)
    if st.session_state.get("last_graph_sig") != current_sig:
        st.session_state["last_graph_sig"] = current_sig
        st.session_state["trace_cache"] = {}
        for k in ("bfs_step", "dfs_step", "fw_step", "topo_step", "dijk_step"):
            st.session_state[k] = 0


# ─────────────────────────────────────────────────────────────────────────────
#  HERO BANNER
# ─────────────────────────────────────────────────────────────────────────────

st.markdown(
    """
    <div class="hero-banner">
        <h1>🕸️ Graph Algorithms Helper</h1>
        <p>
            Interactive visual tracer for DSA Graph Algorithms ·
            Representations · BFS · DFS & Edge Classification ·
            Floyd-Warshall · Topological Sort · Dijkstra
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)


if graph is None or start_vertex is None:
    st.error("⚠️ Please fix the graph input in the sidebar to continue:")
    for err in parse_errors:
        st.markdown(f"- {err}")
    st.stop()


# Compute deterministic layout once per rerun (uses preset fixed positions when vertices match)
preset_pos = st.session_state.get("preset_positions")
pos = compute_layout(graph, preset_pos)


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN NAVIGATION TABS (6 CORE TOPICS)
# ─────────────────────────────────────────────────────────────────────────────

(
    tab_fund,
    tab_bfs,
    tab_dfs,
    tab_fw,
    tab_topo,
    tab_dijk,
) = st.tabs(
    [
        "📐 Fundamentals & Representations",
        "🌊 BFS",
        "🧭 DFS & Edges",
        "🔗 Floyd-Warshall",
        "📋 DAG & Topological Sort",
        "🛣️ Dijkstra Shortest Paths",
    ]
)


# ═════════════════════════════════════════════════════════════════════════════
#  TAB 1 — GRAPH FUNDAMENTALS & REPRESENTATIONS
# ═════════════════════════════════════════════════════════════════════════════

with tab_fund:
    fund = get_cached_trace(("fund", graph.signature()), analyze_graph_fundamentals, graph)

    # Top KPI strip
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Vertices |V|", fund["num_vertices"])
    m2.metric("Simple Edges |E|", fund["num_edges"])
    m3.metric("Density", f"{fund['density']:.2f}", help=f"{fund['sparsity_label']} (max simple edges = {fund['max_edges']})")
    m4.metric("Graph Type", "Simple" if fund["is_simple"] else "Non-Simple")
    m5.metric("Acyclic?", "Yes" if not fund["has_cycle"] else "No (Cyclic)")

    col_vis, col_props = st.columns([1.35, 1.0], gap="medium")

    with col_vis:
        render_figure(draw_base_graph(graph, pos, start_vertex=start_vertex))

    with col_props:
        st.markdown("#### Graph Classification & Properties")
        st.markdown(
            "\n".join(
                [
                    f"- **Orientation:** {'Directed (Digraph)' if graph.directed else 'Undirected'}",
                    f"- **Edge Weights:** {'Weighted' if graph.weighted else 'Unweighted'}",
                    f"- **Simplicity:** {'Simple (no self-loops or parallel edges)' if fund['is_simple'] else 'Non-simple (contains self-loops or parallel edges)'}",
                    f"- **Sparsity:** **{fund['sparsity_label']}** (`|E| = {fund['num_edges']}` out of max `{fund['max_edges']}`)",
                    f"- **Connectivity:** **{fund['connectivity_status']}**",
                    f"- **Structure:** **{fund['structure_type']}**",
                ]
            )
        )

        # Handshaking Lemma Verification Box
        hs = fund["handshaking"]
        st.markdown(
            f"""
            <div class="result-box">
                <div class="lbl">✓ {html.escape(hs['prop_name'])}</div>
                <div class="val">{html.escape(hs['formula'])}</div>
                <div style="margin-top:0.3rem; font-size:0.9rem;">
                    {html.escape(hs['lhs'])} &nbsp;=&nbsp; {html.escape(hs['rhs'])}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if len(fund["components"]) > 1:
            comp_str = "  |  ".join("{" + ", ".join(c) + "}" for c in fund["components"])
            st.info(f"**Components ({len(fund['components'])}):** {comp_str}")

        st.markdown("#### Vertex Degrees")
        st.dataframe(pd.DataFrame(fund["degree_rows"]), width="stretch", hide_index=True)

    st.divider()
    st.markdown("### Side-by-Side Graph Representations (Sec. 14.2)")

    r1, r2 = st.columns(2, gap="medium")
    with r1:
        st.markdown("**1. Edge List Structure** *(Space: O(n + m))*")
        if fund["edge_list_rows"]:
            st.dataframe(pd.DataFrame(fund["edge_list_rows"]), width="stretch", hide_index=True)
        else:
            st.info("No edges in the graph.")

        st.markdown("**3. Adjacency Map Structure** *(Space: O(n + m))*")
        st.dataframe(pd.DataFrame(fund["adj_map_rows"]), width="stretch", hide_index=True)

    with r2:
        st.markdown("**2. Adjacency List Structure** *(Space: O(n + m))*")
        st.dataframe(pd.DataFrame(fund["adj_list_rows"]), width="stretch", hide_index=True)

        st.markdown("**4. Adjacency Matrix Structure** *(Space: O(n²))*")
        mat_df = pd.DataFrame(fund["matrix_dict"], index=fund["matrix_vertices"])
        st.dataframe(mat_df, width="stretch")

    st.divider()
    st.markdown("### Time & Space Complexity Comparison (Table 14.1)")
    st.dataframe(pd.DataFrame(fund["complexity_table"]), width="stretch", hide_index=True)


# ═════════════════════════════════════════════════════════════════════════════
#  TAB 2 — BREADTH-FIRST SEARCH (BFS)
# ═════════════════════════════════════════════════════════════════════════════

with tab_bfs:
    bfs = get_cached_trace(("bfs", graph.signature(), start_vertex), run_bfs_trace, graph, start_vertex)
    steps = bfs["steps"]

    step_idx = render_step_controls("bfs_step", len(steps))
    cur = steps[step_idx]

    render_step_explanation(step_idx, len(steps), cur["action"], cur["explanation"])

    # Controls for BFS tree isolation & shortest hop-path highlighting
    opt_c1, opt_c2 = st.columns([1.2, 2.0], vertical_alignment="center")
    with opt_c1:
        show_bfs_tree = st.toggle("Show BFS Tree Only", value=False, key="bfs_tree_only")
    with opt_c2:
        bfs_target = st.selectbox(
            "Highlight Shortest Hop Path from Source to:",
            options=["(None)"] + graph.vertices,
            key="bfs_target_sel",
        )

    bfs_hl_path: Optional[List[str]] = None
    if bfs_target != "(None)":
        bfs_hl_path = reconstruct_path(cur["parents"], start_vertex, bfs_target)

    col_graph, col_state = st.columns([1.45, 1.0], gap="medium")
    with col_graph:
        render_figure(
            draw_bfs_step(
                graph,
                pos,
                cur,
                show_tree_only=show_bfs_tree,
                highlight_path=bfs_hl_path,
            )
        )

    with col_state:
        st.markdown("#### FIFO Queue `Q` (Front → Back)")
        render_pills(cur["queue"], empty_label="∅ (Queue Empty)", style_class="pill-blue")

        st.markdown("#### Discovery Order So Far")
        render_pills(cur["visit_order"], empty_label="∅", style_class="pill-teal")

        st.markdown("#### Vertex State Table (`color`, `d[v]`, `p[v]`)")
        bfs_v_rows = [
            {
                "Vertex": v,
                "Color": cur["colors"][v],
                "Distance d[v]": str(cur["distances"][v]) if cur["distances"][v] is not None else "∞",
                "Parent p[v]": cur["parents"][v] or ("Source" if v == start_vertex else "—"),
            }
            for v in graph.vertices
        ]
        st.dataframe(pd.DataFrame(bfs_v_rows), width="stretch", hide_index=True)

        if bfs_target != "(None)":
            if bfs_hl_path:
                hops = len(bfs_hl_path) - 1
                st.markdown(
                    f"""
                    <div class="result-box">
                        <div class="lbl">Shortest Hop Path ({html.escape(start_vertex)} → {html.escape(bfs_target)})</div>
                        <div class="val">{html.escape(" → ".join(bfs_hl_path))} &nbsp;({hops} edge{'s' if hops != 1 else ''})</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.warning(f"Vertex `{bfs_target}` has not been reached from `{start_vertex}` at this step.")

    with st.expander("📋 Full BFS Step-by-Step Trace Table & Export", expanded=False):
        st.dataframe(pd.DataFrame(bfs["trace_rows"]), width="stretch", hide_index=True)
        final_bfs_text = (
            f"BFS from {start_vertex} visited {len(bfs['visit_order'])}/{len(graph.vertices)} vertices: "
            f"{' → '.join(bfs['visit_order'])}."
        )
        docx_bfs = build_trace_docx(
            f"Breadth-First Search (Source: {start_vertex})",
            graph,
            bfs["trace_rows"],
            final_bfs_text,
            extra_table_title="Final Vertex Distances & Parents",
            extra_table_rows=[
                {
                    "Vertex": v,
                    "Level d[v]": str(bfs["final_distances"][v]) if bfs["final_distances"][v] is not None else "∞",
                    "Parent p[v]": bfs["final_parents"][v] or ("Source" if v == start_vertex else "—"),
                }
                for v in graph.vertices
            ],
        )
        st.download_button(
            "📄 Download Trace Summary (.docx)",
            data=docx_bfs,
            file_name=f"bfs_trace_{start_vertex}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            type="primary",
            width="stretch",
        )


# ═════════════════════════════════════════════════════════════════════════════
#  TAB 3 — DEPTH-FIRST SEARCH (DFS) & EDGE CLASSIFICATION
# ═════════════════════════════════════════════════════════════════════════════

with tab_dfs:
    dfs_opt_col, dfs_info_col = st.columns([1.2, 2.2], vertical_alignment="center")
    with dfs_opt_col:
        complete_forest = st.toggle(
            "Complete DFS Forest (restart on unvisited vertices)",
            value=True,
            key="dfs_forest_toggle",
        )
    with dfs_info_col:
        if not graph.directed:
            st.caption("ℹ️ In an **undirected graph**, DFS produces only **Tree** and **Back** edges (no Forward or Cross edges).")
        else:
            st.caption("ℹ️ In a **directed graph**, DFS classifies edges into **Tree** (red), **Back** (green), **Forward** (purple), and **Cross** (blue).")

    if st.session_state.get("last_dfs_forest") != complete_forest:
        st.session_state["last_dfs_forest"] = complete_forest
        st.session_state["dfs_step"] = 0

    dfs = get_cached_trace(
        ("dfs", graph.signature(), start_vertex, complete_forest),
        run_dfs_trace,
        graph,
        start_vertex,
        complete_forest,
    )
    dfs_steps = dfs["steps"]

    dfs_idx = render_step_controls("dfs_step", len(dfs_steps))
    dcur = dfs_steps[dfs_idx]

    render_step_explanation(dfs_idx, len(dfs_steps), dcur["action"], dcur["explanation"])

    # Cycle detection banner
    if dcur["detected_cycles"]:
        cyc_previews = "  |  ".join(" → ".join(c) for c in dcur["detected_cycles"][:3])
        st.error(f"🔄 **Cycle Detected via Back Edge!** Example cycle(s): `{cyc_previews}`")
    elif dfs_idx == len(dfs_steps) - 1:
        st.success("✅ **Acyclic:** No back edges were found during DFS.")

    col_dg, col_ds = st.columns([1.45, 1.0], gap="medium")
    with col_dg:
        render_figure(draw_dfs_step(graph, pos, dcur))

    with col_ds:
        st.markdown("#### Active Recursion Stack")
        render_pills(dcur["call_stack"], empty_label="∅ (Stack Empty)", style_class="pill-amber")

        # Live edge classification counts
        cur_counts = {"Tree": 0, "Back": 0, "Forward": 0, "Cross": 0}
        for cls in dcur["edge_classes"].values():
            cur_counts[cls] = cur_counts.get(cls, 0) + 1

        ec1, ec2, ec3, ec4 = st.columns(4)
        ec1.metric("Tree", cur_counts["Tree"])
        ec2.metric("Back", cur_counts["Back"])
        ec3.metric("Forward", cur_counts["Forward"])
        ec4.metric("Cross", cur_counts["Cross"])

        st.markdown("#### Timestamps `d(v) | f(v)`")
        ts_rows = [
            {
                "Vertex": v,
                "Color": dcur["colors"][v],
                "d(v)": str(dcur["disc"][v]) if dcur["disc"][v] is not None else "—",
                "f(v)": str(dcur["fin"][v]) if dcur["fin"][v] is not None else "—",
                "Parent": dcur["parents"][v] or ("Root" if v in dcur["tree_roots"] else "—"),
            }
            for v in graph.vertices
        ]
        st.dataframe(pd.DataFrame(ts_rows), width="stretch", hide_index=True)

        if dcur["edge_classes"]:
            st.markdown("#### Classified Edges So Far")
            cls_rows = [
                {"Edge": f"{u} {'→' if graph.directed else '—'} {v}", "Type": cls}
                for (u, v), cls in dcur["edge_classes"].items()
            ]
            st.dataframe(pd.DataFrame(cls_rows), width="stretch", hide_index=True, height=190)

    with st.expander("📋 Full DFS Trace Table & Export", expanded=False):
        st.dataframe(pd.DataFrame(dfs["trace_rows"]), width="stretch", hide_index=True)
        final_dfs_text = (
            f"DFS completed across {len(dfs['tree_roots'])} tree(s). "
            f"Tree: {dfs['edge_counts']['Tree']}, Back: {dfs['edge_counts']['Back']}, "
            f"Forward: {dfs['edge_counts']['Forward']}, Cross: {dfs['edge_counts']['Cross']}. "
            f"Cycle detected: {'Yes' if dfs['has_cycle'] else 'No'}."
        )
        docx_dfs = build_trace_docx(
            f"Depth-First Search (Start: {start_vertex})",
            graph,
            dfs["trace_rows"],
            final_dfs_text,
            extra_table_title="Final Vertex Discovery & Finishing Times",
            extra_table_rows=dfs["vertex_summary"],
        )
        st.download_button(
            "📄 Download Trace Summary (.docx)",
            data=docx_dfs,
            file_name=f"dfs_trace_{start_vertex}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            type="primary",
            width="stretch",
        )


# ═════════════════════════════════════════════════════════════════════════════
#  TAB 4 — TRANSITIVE CLOSURE (FLOYD-WARSHALL)
# ═════════════════════════════════════════════════════════════════════════════

with tab_fw:
    if not graph.directed:
        st.info(
            "ℹ️ **Note:** Transitive Closure (Floyd-Warshall, Sec. 14.4) is defined for **directed graphs**. "
            "Because the current graph is undirected, each undirected edge `{u, v}` is shown below as a "
            "bidirectional pair `(u → v)` and `(v → u)`. Try the **Floyd-Warshall Flight Network** preset for a classic directed example!"
        )

    fw = get_cached_trace(("fw", graph.signature()), run_floyd_warshall_trace, graph)
    fw_steps = fw["steps"]

    fw_idx = render_step_controls("fw_step", len(fw_steps))
    fcur = fw_steps[fw_idx]

    render_step_explanation(fw_idx, len(fw_steps), fcur["action"], fcur["explanation"])

    col_fg, col_fm = st.columns([1.35, 1.05], gap="medium")
    with col_fg:
        render_figure(draw_floyd_warshall_step(graph, pos, fcur))

    with col_fm:
        verts = fcur["verts"]
        st.markdown(f"#### Reachability Matrix — $G_{{{fcur['round_k']}}}$")
        mat = fcur["matrix"]
        new_cells = fcur["new_cells"]

        # Format cells marking newly added reachability entries with a star
        display_mat = {}
        for j, col_v in enumerate(verts):
            display_mat[col_v] = [
                "1 ★" if (i, j) in new_cells else str(mat[i][j])
                for i in range(len(verts))
            ]
        fw_df = pd.DataFrame(display_mat, index=verts)
        st.dataframe(fw_df, width="stretch")
        st.caption("`1 ★` indicates a new reachability edge discovered in this round via pivot $v_k$.")

        st.markdown("#### Newly Added Edges in This Round")
        if fcur["new_edges"]:
            render_pills([f"{u} → {v}" for u, v in fcur["new_edges"]], style_class="pill-teal")
        else:
            render_pills([], empty_label="No new edges added in this round")

        k1, k2, k3 = st.columns(3)
        k1.metric("Initial Edges (G₀)", fw["initial_edge_count"])
        k2.metric("Added This Round", len(fcur["new_edges"]))
        k3.metric("Total in G_k", len(fcur["existing_edges"]) + len(fcur["new_edges"]))

    with st.expander("📋 Full Floyd-Warshall Round Summary & Export", expanded=False):
        st.dataframe(pd.DataFrame(fw["trace_rows"]), width="stretch", hide_index=True)
        final_fw_text = (
            f"Floyd-Warshall completed in {len(verts)} rounds (O(n³)). "
            f"Started with {fw['initial_edge_count']} directed edges, added {fw['total_added']} closure edges, "
            f"ending with {fw['final_edge_count']} total edges in G*."
        )
        docx_fw = build_trace_docx(
            "Floyd-Warshall Transitive Closure",
            graph,
            fw["trace_rows"],
            final_fw_text,
        )
        st.download_button(
            "📄 Download Trace Summary (.docx)",
            data=docx_fw,
            file_name="floyd_warshall_trace.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            type="primary",
            width="stretch",
        )


# ═════════════════════════════════════════════════════════════════════════════
#  TAB 5 — DAGs & TOPOLOGICAL ORDERING (KAHN'S ALGORITHM)
# ═════════════════════════════════════════════════════════════════════════════

with tab_topo:
    if not graph.directed:
        st.warning(
            "⚠️ **Topological Ordering applies only to Directed Acyclic Graphs (DAGs).** "
            "Toggle **Directed** in the sidebar or select the **DAG / Course Prerequisites (A–H Directed)** preset."
        )
    else:
        tb_col, note_col = st.columns([1.4, 2.0], vertical_alignment="center")
        with tb_col:
            tie_breaker = st.selectbox(
                "Ready-List Selection Rule (for multiple valid orderings)",
                options=["Alphabetical", "Stack (LIFO — Textbook)", "Queue (FIFO)"],
                key="topo_tie_breaker",
                help="A DAG can have multiple valid topological orderings depending on which ready vertex (incount=0) is popped next.",
            )
        with note_col:
            st.caption(
                "ℹ️ Proposition 14.21: A directed graph has a topological ordering **if and only if** it is acyclic (a DAG). "
                "Kahn's algorithm runs in $O(n + m)$ time."
            )

        if st.session_state.get("last_topo_tb") != tie_breaker:
            st.session_state["last_topo_tb"] = tie_breaker
            st.session_state["topo_step"] = 0

        topo = get_cached_trace(
            ("topo", graph.signature(), tie_breaker),
            run_topological_sort_trace,
            graph,
            tie_breaker,
        )
        t_steps = topo["steps"]

        t_idx = render_step_controls("topo_step", len(t_steps))
        tcur = t_steps[t_idx]

        render_step_explanation(t_idx, len(t_steps), tcur["action"], tcur["explanation"])

        if t_idx == len(t_steps) - 1:
            if topo["is_dag"]:
                st.markdown(
                    f"""
                    <div class="result-box">
                        <div class="lbl">✓ Valid DAG — Final Topological Ordering</div>
                        <div class="val">{html.escape(" → ".join(topo["topo_order"]))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.error(
                    f"🔄 **Directed Cycle Detected — Not a DAG!** "
                    f"Could only order `{len(topo['topo_order'])}/{len(graph.vertices)}` vertices. "
                    f"Blocked vertices: `{', '.join(topo['cycle_vertices'])}`."
                )

        col_tg, col_ts = st.columns([1.45, 1.0], gap="medium")
        with col_tg:
            render_figure(draw_topo_step(graph, pos, tcur))

        with col_ts:
            st.markdown("#### `ready` List (`incount == 0`)")
            render_pills(tcur["ready"], empty_label="∅ (Empty)", style_class="pill-teal")

            st.markdown("#### Growing Topological Order (`topo`)")
            render_pills(tcur["topo"], empty_label="∅ (None ordered yet)", style_class="pill-blue")

            st.markdown("#### Live `incount` Table")
            inc_rows = [
                {
                    "Vertex": v,
                    "Current incount": "Done" if v in tcur["ranks"] else str(tcur["incount"][v]),
                    "Status": (
                        f"Ordered (#{tcur['ranks'][v]})"
                        if v in tcur["ranks"]
                        else (
                            "Blocked (Cycle)"
                            if v in tcur["cycle_vertices"]
                            else ("Ready (in=0)" if v in tcur["ready"] else "Waiting")
                        )
                    ),
                }
                for v in graph.vertices
            ]
            st.dataframe(pd.DataFrame(inc_rows), width="stretch", hide_index=True)

        with st.expander("📋 Full Topological Sort Trace & Export", expanded=False):
            st.dataframe(pd.DataFrame(topo["trace_rows"]), width="stretch", hide_index=True)
            final_topo_text = (
                f"Valid DAG — Topological Order ({tie_breaker}): {' → '.join(topo['topo_order'])}."
                if topo["is_dag"]
                else f"Not a DAG (Cycle Detected). Ordered {len(topo['topo_order'])}/{len(graph.vertices)} vertices; blocked: {', '.join(topo['cycle_vertices'])}."
            )
            docx_topo = build_trace_docx(
                f"Topological Sort ({tie_breaker})",
                graph,
                topo["trace_rows"],
                final_topo_text,
            )
            st.download_button(
                "📄 Download Trace Summary (.docx)",
                data=docx_topo,
                file_name="topological_sort_trace.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                type="primary",
                width="stretch",
            )


# ═════════════════════════════════════════════════════════════════════════════
#  TAB 6 — SHORTEST PATHS (DIJKSTRA'S ALGORITHM)
# ═════════════════════════════════════════════════════════════════════════════

with tab_dijk:
    if not graph.weighted:
        st.info(
            "ℹ️ The current graph is **Unweighted**, so every edge is treated as weight `1`. "
            "Toggle **Weighted** in the sidebar or select **Dijkstra Classic (A–E Directed Weighted)** to explore weighted relaxation!"
        )

    dijk = get_cached_trace(
        ("dijk", graph.signature(), start_vertex),
        run_dijkstra_trace,
        graph,
        start_vertex,
    )

    if dijk["error"]:
        st.error(f"🚫 **Cannot Run Dijkstra's Algorithm:** {dijk['error']}")
        neg_list = ", ".join(
            f"`{u} {'→' if graph.directed else '—'} {v}` (w = {fmt_num(w)})"
            for u, v, w in dijk["negative_edges"]
        )
        st.warning(f"Negative-weight edge(s) detected: {neg_list}. Update all weights to ≥ 0 in the sidebar.")
    else:
        dk_steps = dijk["steps"]
        dk_idx = render_step_controls("dijk_step", len(dk_steps))
        kcur = dk_steps[dk_idx]

        render_step_explanation(dk_idx, len(dk_steps), kcur["action"], kcur["explanation"])

        dk_o1, dk_o2 = st.columns([1.2, 2.0], vertical_alignment="center")
        with dk_o1:
            show_spt = st.toggle("Show Shortest-Path Tree Only", value=False, key="dijk_spt_only")
        with dk_o2:
            dijk_target = st.selectbox(
                "Reconstruct & Highlight Shortest Path to:",
                options=["(None)"] + graph.vertices,
                key="dijk_target_sel",
            )

        dijk_hl_path: Optional[List[str]] = None
        if dijk_target != "(None)":
            dijk_hl_path = reconstruct_path(kcur["parents"], start_vertex, dijk_target)

        col_kg, col_ks = st.columns([1.4, 1.05], gap="medium")
        with col_kg:
            render_figure(
                draw_dijkstra_step(
                    graph,
                    pos,
                    kcur,
                    highlight_path=dijk_hl_path,
                    show_spt_only=show_spt,
                )
            )

        with col_ks:
            st.markdown("#### Visited Cloud `S` (Finalized)")
            render_pills(kcur["cloud"], empty_label="∅ (None finalized yet)", style_class="pill-rose")

            st.markdown("#### Remaining Priority Queue `Q`")
            q_labels = [f"{v}: {fmt_num(kcur['dist'][v])}" for v in kcur["q_remaining"]]
            render_pills(q_labels, empty_label="∅ (Queue Empty)", style_class="pill-amber")

            if kcur["relax_details"]:
                st.markdown("#### Edge Relaxation Checks (`D[u] + w(u,v) < D[v]`)")
                for line in kcur["relax_details"]:
                    st.markdown(f"- {line}")

            if dijk_target != "(None)":
                if dijk_hl_path:
                    tot = fmt_num(kcur["dist"][dijk_target])
                    st.markdown(
                        f"""
                        <div class="result-box">
                            <div class="lbl">Shortest Path ({html.escape(start_vertex)} → {html.escape(dijk_target)})</div>
                            <div class="val">{html.escape(" → ".join(dijk_hl_path))} &nbsp;(Total Cost = {html.escape(tot)})</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                else:
                    st.warning(f"No path from `{start_vertex}` to `{dijk_target}` found at this step.")

        st.divider()
        st.markdown("#### Live Priority Queue (`Q`) Distance Trace Table")
        st.caption("`★` marks the minimum vertex extracted into Cloud `S` at that iteration; `✓` indicates already finalized in `S`.")
        st.dataframe(pd.DataFrame(kcur["q_table_history"]), width="stretch", hide_index=True)

        with st.expander("📋 Final Shortest Paths Table & Word (.docx) Export", expanded=(dk_idx == len(dk_steps) - 1)):
            st.dataframe(pd.DataFrame(dijk["final_rows"]), width="stretch", hide_index=True)
            summary_pairs = ", ".join(
                f"{v}={fmt_num(dijk['final_dist'][v])}" for v in graph.vertices
            )
            final_dk_text = (
                f"Dijkstra's Algorithm from source {start_vertex} finalized {len(dijk['cloud'])}/{len(graph.vertices)} vertices. "
                f"Shortest distances: {summary_pairs}."
            )
            docx_dk = build_trace_docx(
                f"Dijkstra's Shortest Paths (Source: {start_vertex})",
                graph,
                dijk["trace_rows"],
                final_dk_text,
                extra_table_title="Final Shortest Distances & Reconstructed Paths",
                extra_table_rows=dijk["final_rows"],
            )
            st.download_button(
                "📄 Download Trace Summary (.docx)",
                data=docx_dk,
                file_name=f"dijkstra_trace_{start_vertex}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                type="primary",
                width="stretch",
            )


# ─────────────────────────────────────────────────────────────────────────────
#  FOOTER
# ─────────────────────────────────────────────────────────────────────────────

st.divider()
st.markdown(
    "<div style='text-align:center; opacity:0.7; font-size:0.85rem; padding:0.4rem 0;'>"
    "Graph Algorithms Helper · Built with Python, NetworkX, Matplotlib & Streamlit for DSA Exam Prep"
    "</div>",
    unsafe_allow_html=True,
)
