# 🕸️ Graph Algorithms Helper

An interactive, step-by-step **Streamlit** visual learning and exam-preparation utility for undergraduate **Data Structures & Algorithms (DSA)** students studying Graph Algorithms (aligned with Goodrich & Tamassia *Data Structures and Algorithms in Python*, Chapter 14 Sections 14.1–14.6, and standard CLRS lecture conventions).

---

## Included Modules & Topics

1. **Graph Fundamentals & Representations**
   - Live graph properties: Directed/Undirected, Weighted/Unweighted, Simple/Non-simple, Sparsity/Density, Connectivity (Connected, Weakly/Strongly Connected), and Structure Classification (Tree, Forest, DAG, Cyclic).
   - Automatic degree table and Handshaking Lemma verification ($\sum \text{deg}(v) = 2|E|$ and $\sum \text{in-deg} = \sum \text{out-deg} = |E|$).
   - Live side-by-side views of **Edge List**, **Adjacency List**, **Adjacency Map**, and **Adjacency Matrix**, plus the complete Time & Space Complexity table (Table 14.1).
2. **Breadth-First Search (BFS)**
   - Step-by-step **White → Grey → Black** vertex coloring, live **FIFO Queue (`Q`)**, distances `d[v]`, parents `p[v]`, Tree vs. Cross edge highlighting, BFS Tree isolation, and shortest hop-path reconstruction.
3. **Depth-First Search (DFS) & Edge Classification**
   - Step-by-step **White → Yellow → Black** coloring with **`d | f` timestamps** rendered directly on every node.
   - Full **DFS Forest** support, color-coded **Tree / Back / Forward / Cross** edges, live recursion stack, and automatic **Cycle Detection**.
4. **Transitive Closure (Floyd-Warshall)**
   - Step-by-step rounds from $G_0 \to G_n$, highlighting pivot vertex $v_k$, supporting edges $(v_i, v_k)$ and $(v_k, v_j)$, newly discovered closure edges $(v_i, v_j)$, and the live reachability matrix.
5. **DAGs & Topological Ordering (Kahn's Algorithm)**
   - Live `incount` labels, `ready` list (`incount == 0`), growing topological ordering, configurable tie-breaking rules to explore multiple valid orderings, and automatic directed cycle detection.
6. **Shortest Paths (Dijkstra's Algorithm)**
   - Step-by-step **Cloud (`S`)** extraction, **Edge Relaxation** (`D[u] + w(u, v) < D[v]`), live progressive **Priority Queue (`Q`)** distance trace table, negative-weight validation warning, and Shortest-Path Tree reconstruction.
7. **Exam Study Export**
   - Download clean, formatted **Word (`.docx`)** trace summaries for every algorithm.

---

## Project Structure

```text
graph_algorithms_helper/
├── app.py              # Main Streamlit UI, CSS, session state, and 6 interactive tabs
├── graph_logic.py      # Graph parser, analysis, step-by-step algorithm engines & .docx exporter
├── visualizer.py       # Pure-Python Matplotlib + NetworkX renderers (no OS binary dependencies)
├── presets.py          # Built-in lecture & textbook preset graphs with fixed coordinates
├── requirements.txt    # Minimal pip dependencies
└── README.md           # Setup & deployment guide
```

---

## Running Locally

```bash
# 1. Extract the zip and enter the project folder
cd graph_algorithms_helper

# 2. (Optional) Create and activate a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Launch the Streamlit app
streamlit run app.py
```

---

## Deploying to Streamlit Community Cloud

1. Create a new GitHub repository and push all 6 files (`app.py`, `graph_logic.py`, `visualizer.py`, `presets.py`, `requirements.txt`, `README.md`) to the root of the repository.
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **New app**, select your repository and branch, and set **Main file path** to `app.py`.
4. Click **Deploy!** — no system packages (`packages.txt`) or Graphviz binaries are required.

---

## Custom Graph Input Syntax

Enter one edge (or isolated vertex) per line in the sidebar editor:

```text
# Directed weighted examples
A -> B : 10
A->C(3)
B C 1

# Undirected unweighted examples
r - s
w - t

# Isolated vertex
Z
```
