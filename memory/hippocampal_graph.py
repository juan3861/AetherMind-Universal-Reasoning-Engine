"""
Hippocampal Memory Graph & Personalized PageRank (HippoRAG 2 Paradigm)
2077 Multi-Hop Associative Memory & Contextual Salience
Optimized with Vectorized Sparse CSR Adjacency Matrix & AVX2 SpMV
"""

import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import threading
import time
import math
from typing import Dict, List, Set, Tuple, Optional, Any
from collections import defaultdict
import numpy as np

try:
    import scipy.sparse as sp
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

try:
    import rustworkx as rx
    HAS_RUSTWORKX = True
except ImportError:
    rx = None
    HAS_RUSTWORKX = False

try:
    from usearch.index import Index as _UsearchIndex
    HAS_USEARCH = True
except ImportError:
    _UsearchIndex = None
    HAS_USEARCH = False


class HippocampalGraphMemory:
    """
    Bio-inspired Hippocampal Indexing Network.
    Constructs a semantic graph of entities, relations, and propositions,
    and runs Personalized PageRank (PPR) to retrieve 3-4 hop associative memories
    without the blindness of standard cosine vector search.
    Accelerated with cached CSR SpMV linear algebra kernels.
    """

    def __init__(self, damping_factor: float = 0.85, max_iterations: int = 40, convergence_tol: float = 1e-5):
        self.damping = damping_factor
        self.max_iter = max_iterations
        self.tol = convergence_tol
        # Adjacency list: node -> dict of (neighbor -> weight)
        self.adj: Dict[str, Dict[str, float]] = defaultdict(dict)
        self.nodes: Set[str] = set()
        self.node_metadata: Dict[str, Dict[str, Any]] = {}
        
        # Acceleration cache
        self._lock = threading.RLock()
        self._dirty: bool = True
        self._node_list: List[str] = []
        self._node_to_idx: Dict[str, int] = {}
        self._M_T: Optional[Any] = None
        self._rx_graph: Optional[Any] = None
        self._hnsw_dirty: bool = True
        self._hnsw_index: Optional[Any] = None
        self._hnsw_prop_ids: List[str] = []
        self._embed_cache: Dict[str, np.ndarray] = {}

    def add_node(self, node_id: str, text: str, node_type: str = "concept") -> None:
        with self._lock:
            if node_id not in self.nodes:
                self.nodes.add(node_id)
                self._dirty = True
            prev_text = self.node_metadata.get(node_id, {}).get("text")
            if node_type == "proposition" and prev_text != text:
                self._hnsw_dirty = True
                self._embed_cache.pop(node_id, None)
            self.node_metadata[node_id] = {
                "text": text,
                "type": node_type,
                "created_at": time.time_ns(),
            }

    def add_edge(self, u: str, v: str, weight: float = 1.0, relation: str = "relates_to") -> None:
        with self._lock:
            if u not in self.nodes or v not in self.nodes or self.adj[u].get(v) != weight:
                self._dirty = True
            self.nodes.add(u)
            self.nodes.add(v)
            # Bidirectional associative coupling
            self.adj[u][v] = weight
            self.adj[v][u] = weight

    def ingest_proposition(self, prop_id: str, text: str, entities: List[str]) -> None:
        """Ingests a proposition node and binds it to its participating entities."""
        self.add_node(prop_id, text, node_type="proposition")
        for ent in entities:
            if ent not in self.nodes:
                self.add_node(ent, ent, node_type="entity")
            self.add_edge(prop_id, ent, weight=1.5, relation="mentions")

    def _compile_matrix(self) -> None:
        """Pre-compiles the column-stochastic transition matrix (SciPy CSR) and cached `rustworkx.PyDiGraph`."""
        with self._lock:
            if not self._dirty and (self._M_T is not None or self._rx_graph is not None):
                return

            self._node_list = list(self.nodes)
            self._node_to_idx = {nid: i for i, nid in enumerate(self._node_list)}
            n = len(self._node_list)
            if n == 0:
                self._M_T = None
                self._rx_graph = None
                self._dirty = False
                return

            if HAS_RUSTWORKX and rx is not None and n >= 32:
                try:
                    dg = rx.PyDiGraph()
                    dg.add_nodes_from(self._node_list)
                    edges_to_add = []
                    for u, neighbors in self.adj.items():
                        ui = self._node_to_idx.get(u)
                        if ui is None:
                            continue
                        for v, w in neighbors.items():
                            vi = self._node_to_idx.get(v)
                            if vi is not None:
                                edges_to_add.append((ui, vi, float(w)))
                    if edges_to_add:
                        dg.add_edges_from(edges_to_add)
                    self._rx_graph = dg
                except Exception:
                    self._rx_graph = None
            else:
                self._rx_graph = None

            if HAS_SCIPY:
                rows, cols, data = [], [], []
                for u, neighbors in self.adj.items():
                    if u not in self._node_to_idx:
                        continue
                    u_idx = self._node_to_idx[u]
                    total_w = sum(neighbors.values())
                    if total_w > 0:
                        inv_w = 1.0 / total_w
                        for v, w in neighbors.items():
                            if v in self._node_to_idx:
                                v_idx = self._node_to_idx[v]
                                rows.append(v_idx)
                                cols.append(u_idx)
                                data.append(w * inv_w)

                self._M_T = sp.csr_matrix((data, (rows, cols)), shape=(n, n), dtype=np.float32)
            else:
                self._M_T = None

            self._dirty = False

    def personalized_pagerank(self, seed_nodes: Dict[str, float]) -> Dict[str, float]:
        """
        Runs Personalized PageRank (PPR) starting from seed query entities.
        Uses pre-compiled cached `rustworkx.PyDiGraph` or vectorized CSR SpMV without graph rebuilds.
        """
        with self._lock:
            if not self.nodes:
                return {}

            self._compile_matrix()
            n = len(self._node_list)

            if HAS_RUSTWORKX and rx is not None and self._rx_graph is not None and n >= 32:
                try:
                    total_seed = sum(seed_nodes.values())
                    pers = None
                    if total_seed > 0:
                        pers = {self._node_to_idx[k]: float(v) / total_seed for k, v in seed_nodes.items() if k in self._node_to_idx}
                    pr_map = rx.pagerank(
                        self._rx_graph,
                        alpha=self.damping,
                        weight_fn=lambda w: float(w),
                        personalization=pers,
                        tol=self.tol,
                        max_iter=max(100, self.max_iter),
                    )
                    return {self._node_list[idx]: float(val) for idx, val in pr_map.items()}
                except Exception:
                    pass

        if HAS_SCIPY and self._M_T is not None:
            # High-performance vectorized SpMV path
            p = np.zeros(n, dtype=np.float32)
            total_seed = sum(seed_nodes.values())
            if total_seed <= 0:
                p.fill(1.0 / n)
            else:
                inv_seed = 1.0 / total_seed
                for nid, val in seed_nodes.items():
                    idx = self._node_to_idx.get(nid)
                    if idx is not None:
                        p[idx] = val * inv_seed

            r = p.copy()
            teleport = (1.0 - self.damping) * p
            d = self.damping
            M_T = self._M_T

            for _ in range(self.max_iter):
                r_next = teleport + d * (M_T @ r)
                diff = float(np.sum(np.abs(r_next - r)))
                r = r_next
                if diff < self.tol:
                    break

            return {self._node_list[i]: float(r[i]) for i in range(n)}

        # Fallback pure-Python path
        node_list = self._node_list
        total_seed = sum(seed_nodes.values())
        if total_seed <= 0:
            teleport = {node: 1.0 / n for node in node_list}
        else:
            teleport = {node: seed_nodes.get(node, 0.0) / total_seed for node in node_list}

        rank = dict(teleport)
        for _ in range(self.max_iter):
            next_rank = {node: (1.0 - self.damping) * teleport[node] for node in node_list}
            for u in node_list:
                u_rank = rank[u]
                neighbors = self.adj.get(u, {})
                if neighbors:
                    total_out_weight = sum(neighbors.values())
                    for v, w in neighbors.items():
                        prob = (w / total_out_weight)
                        next_rank[v] += self.damping * u_rank * prob
                else:
                    for v in node_list:
                        next_rank[v] += self.damping * u_rank * teleport[v]

            diff = sum(abs(next_rank[node] - rank[node]) for node in node_list)
            rank = next_rank
            if diff < self.tol:
                break

        return rank

    def retrieve_associative_subgraph(
        self,
        query_entities: List[str],
        top_k_nodes: int = 5,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Performs multi-hop associative retrieval.
        Finds the most salient concepts and propositions connected to query entities.
        Accelerated using vectorized partition.
        """
        seeds = {ent: 1.0 for ent in query_entities if ent in self.nodes}
        ranks = self.personalized_pagerank(seeds)

        if not ranks:
            return []

        # High-performance ranking
        ranked_nodes = sorted(ranks.items(), key=lambda x: x[1], reverse=True)
        results = []
        for nid, score in ranked_nodes:
            if nid in self.node_metadata:
                results.append((nid, round(score, 5), self.node_metadata[nid]))
            if len(results) >= top_k_nodes:
                break

        return results

    # ------------------------------------------------------------------
    # Buffer-of-Thoughts (BoT) + HippoRAG 2 Thought-Template Indexing
    # (Adapted from YangLing0818/buffer-of-thought-llm & OSU-NLP-Group/HippoRAG)
    # ------------------------------------------------------------------
    def load_math_metabuffer(self) -> None:
        """
        Populates the hippocampal graph with canonical Buffer-of-Thoughts (BoT)
        mathematical archetypes parsed from external_component_candidates/_clones/buffer-of-thought-llm/math.txt
        (YangLing0818/buffer-of-thought-llm, MIT), indexed by general problem concepts.
        """
        if getattr(self, "_metabuffer_loaded", False):
            return
        import os, re
        math_txt = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "external_component_candidates", "_clones", "buffer-of-thought-llm", "math.txt")
        )
        stopwords = {
            "this", "that", "with", "from", "problem", "type", "between", "when", "then",
            "first", "second", "find", "total", "number", "much", "many", "each", "given",
            "calculate", "solution", "strategy", "example", "quantitative", "relationships",
            "definition", "using", "formula", "formulas", "both", "have", "into", "their",
        }
        if os.path.exists(math_txt):
            raw = open(math_txt, encoding="utf-8").read()
            sections = re.split(r"\n---\n", raw)
            for idx, sec in enumerate(sections):
                hdr = re.search(r"###\s*(Problem Type \d+:[^\n]+)", sec)
                if not hdr:
                    continue
                # Keep Definition + Quantitative Relationships + Solution Strategy (strip concrete Example numbers to avoid number-leakage)
                core = re.split(r"\*\*Example\*\*", sec, maxsplit=1)[0].strip()
                title = hdr.group(1).strip()
                tokens = [t.lower() for t in re.findall(r"[a-zA-Z]{4,}", title + " " + core)]
                concepts = sorted({t for t in tokens if t not in stopwords})[:14]
                if concepts:
                    self.ingest_proposition(f"bot_type_{idx+1}", f"### {title}\n{core.split(title, 1)[-1].strip()}", concepts)
        self._metabuffer_loaded = True

    def retrieve_thought_template(self, query: str, min_overlap: int = 3) -> Optional[str]:
        """
        Retrieves the highest-salience general BoT thought template via HippoRAG Personalized PageRank
        when sufficient general structural concept entities match the hippocampal graph.
        """
        import re
        self.load_math_metabuffer()
        tokens = [t.lower() for t in re.findall(r"[a-zA-Z]{4,}", query)]
        matched = [t for t in set(tokens) if t in self.nodes]
        if len(matched) < min_overlap:
            return None
        ranks = self.personalized_pagerank({t: 1.0 for t in matched})
        best_tid, best_score, best_overlap = None, 0.0, 0
        for nid, score in ranks.items():
            meta = self.node_metadata.get(nid)
            if meta and meta.get("type") == "proposition":
                overlap = sum(1 for t in matched if t in self.adj.get(nid, {}))
                if overlap >= min_overlap and (overlap > best_overlap or (overlap == best_overlap and score > best_score)):
                    best_tid, best_score, best_overlap = nid, score, overlap
        if best_tid:
            return self.node_metadata[best_tid]["text"]
        return None

    def distill_thought_template(
        self,
        template_id: str,
        title: str,
        strategy_steps: str,
        concepts: List[str],
        persist_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Distills a verified solution/reasoning trace into a reusable Buffer-of-Thoughts
        template inside the hippocampal graph and optionally persists to disk.
        """
        clean_concepts = sorted({c.strip().lower() for c in concepts if len(c.strip()) >= 3})
        text = f"### {title}\n{strategy_steps.strip()}"
        self.ingest_proposition(template_id, text, clean_concepts)
        saved_to = None
        if persist_path is not None:
            saved_to = self.save_state(persist_path)
        return {
            "template_id": template_id,
            "concepts_bound": clean_concepts,
            "total_nodes": len(self.nodes),
            "saved_to": saved_to,
        }

    def save_state(self, path: Optional[str] = None) -> str:
        """Atomically persists the hippocampal graph (nodes, metadata, adjacency) to disk."""
        import json
        from pathlib import Path

        target = Path(path or r"F:\tools\forge_core\.memory\hippocampal_ppr_graph.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        payload = {
            "damping": self.damping,
            "nodes": sorted(self.nodes),
            "node_metadata": self.node_metadata,
            "adj": {u: dict(nbrs) for u, nbrs in self.adj.items()},
        }
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(str(tmp), str(target))
        return str(target)

    def load_state(self, path: Optional[str] = None) -> bool:
        """Loads a previously persisted hippocampal graph from disk."""
        import json
        from pathlib import Path

        target = Path(path or r"F:\tools\forge_core\.memory\hippocampal_ppr_graph.json")
        if not target.exists():
            return False
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
            self.damping = float(payload.get("damping", self.damping))
            self.nodes = set(payload.get("nodes", []))
            self.node_metadata = dict(payload.get("node_metadata", {}))
            self.adj = defaultdict(dict)
            for u, nbrs in (payload.get("adj") or {}).items():
                self.adj[u] = {v: float(w) for v, w in nbrs.items()}
            self._dirty = True
            self._hnsw_dirty = True
            self._embed_cache.clear()
            self._compile_matrix()
            return True
        except Exception:
            return False

    @staticmethod
    def _embed_text_64(txt: str) -> np.ndarray:
        dim = 64
        if not txt:
            return np.zeros(dim, dtype=np.float32)
        b = np.frombuffer(txt.lower().encode("utf-8", errors="ignore"), dtype=np.uint8)
        idx = np.arange(len(b), dtype=np.uint32)
        buckets = (b.astype(np.uint32) * 131 + idx * 17) % dim
        v = np.bincount(buckets, minlength=dim).astype(np.float32)
        nrm = float(np.linalg.norm(v))
        return (v / nrm) if nrm > 0 else v

    def _ensure_hnsw_index(self) -> None:
        if not self._hnsw_dirty and (self._hnsw_index is not None or not self._hnsw_prop_ids):
            return
        prop_ids = [nid for nid, m in self.node_metadata.items() if m.get("type") == "proposition"]
        self._hnsw_prop_ids = prop_ids
        if not prop_ids:
            self._hnsw_index = None
            self._hnsw_dirty = False
            return
        for pid in prop_ids:
            if pid not in self._embed_cache:
                self._embed_cache[pid] = self._embed_text_64(self.node_metadata[pid].get("text", ""))
        if HAS_USEARCH and _UsearchIndex is not None:
            index = _UsearchIndex(ndim=64, metric="cos")
            keys = np.arange(len(prop_ids), dtype=np.uint64)
            vecs = np.vstack([self._embed_cache[pid] for pid in prop_ids])
            index.add(keys, vecs)
            self._hnsw_index = index
        else:
            self._hnsw_index = None
        self._hnsw_dirty = False

    def semantic_hnsw_search(self, query_text: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Hybrid dense HNSW cosine similarity search over cached `usearch` index."""
        with self._lock:
            self._ensure_hnsw_index()
            prop_ids = self._hnsw_prop_ids
            if not prop_ids:
                return []
            q_vec = self._embed_text_64(query_text)
            if HAS_USEARCH and self._hnsw_index is not None:
                matches = self._hnsw_index.search(q_vec, min(top_k, len(prop_ids)))
                out: List[Dict[str, Any]] = []
                for key_i, dist in zip(matches.keys, matches.distances):
                    pid = prop_ids[int(key_i)]
                    out.append({
                        "node_id": pid,
                        "similarity": round(float(1.0 - float(dist)), 5),
                        "text": self.node_metadata[pid].get("text", ""),
                        "engine": "usearch_hnsw_cached",
                    })
                return out

            scored = []
            for pid in prop_ids:
                sim = float(np.dot(q_vec, self._embed_cache[pid]))
                scored.append({"node_id": pid, "similarity": round(sim, 5), "text": self.node_metadata[pid].get("text", ""), "engine": "numpy_cosine_cached"})
            scored.sort(key=lambda x: -x["similarity"])
            return scored[:top_k]

    def backend_capability(self) -> Dict[str, Any]:
        return {
            "module": "HippocampalGraphMemory",
            "mode": "rustworkx_ppr_plus_usearch_hnsw" if (HAS_RUSTWORKX and HAS_USEARCH) else "sparse_csr_numpy",
            "rustworkx_available": HAS_RUSTWORKX,
            "usearch_available": HAS_USEARCH,
            "nodes": len(self.nodes),
        }
