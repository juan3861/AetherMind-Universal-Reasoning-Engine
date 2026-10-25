"""
Hippocampal Memory Graph & Personalized PageRank (HippoRAG 2 Paradigm)
2077 Multi-Hop Associative Memory & Contextual Salience
"""

import time
import math
from typing import Dict, List, Set, Tuple, Optional, Any
from collections import defaultdict


class HippocampalGraphMemory:
    """
    Bio-inspired Hippocampal Indexing Network.
    Constructs a semantic graph of entities, relations, and propositions,
    and runs Personalized PageRank (PPR) to retrieve 3-4 hop associative memories
    without the blindness of standard cosine vector search.
    """

    def __init__(self, damping_factor: float = 0.85, max_iterations: int = 40, convergence_tol: float = 1e-5):
        self.damping = damping_factor
        self.max_iter = max_iterations
        self.tol = convergence_tol
        # Adjacency list: node -> dict of (neighbor -> weight)
        self.adj: Dict[str, Dict[str, float]] = defaultdict(dict)
        self.nodes: Set[str] = set()
        self.node_metadata: Dict[str, Dict[str, Any]] = {}

    def add_node(self, node_id: str, text: str, node_type: str = "concept") -> None:
        self.nodes.add(node_id)
        self.node_metadata[node_id] = {
            "text": text,
            "type": node_type,
            "created_at": time.time_ns(),
        }

    def add_edge(self, u: str, v: str, weight: float = 1.0, relation: str = "relates_to") -> None:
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

    def personalized_pagerank(self, seed_nodes: Dict[str, float]) -> Dict[str, float]:
        """
        Runs Personalized PageRank (PPR) starting from seed query entities.
        R_{t+1} = (1 - d) * p_seed + d * (M * R_t)
        """
        if not self.nodes:
            return {}

        n = len(self.nodes)
        node_list = list(self.nodes)

        # Normalize seed vector (teleport probability)
        total_seed = sum(seed_nodes.values())
        if total_seed <= 0:
            # Uniform restart if no valid seeds
            teleport = {node: 1.0 / n for node in node_list}
        else:
            teleport = {node: seed_nodes.get(node, 0.0) / total_seed for node in node_list}

        # Initialize rank vector with teleport distribution
        rank = dict(teleport)

        for _ in range(self.max_iter):
            next_rank = {node: (1.0 - self.damping) * teleport[node] for node in node_list}

            # Distribute rank along outgoing edges
            for u in node_list:
                u_rank = rank[u]
                neighbors = self.adj.get(u, {})
                if neighbors:
                    total_out_weight = sum(neighbors.values())
                    for v, w in neighbors.items():
                        prob = (w / total_out_weight)
                        next_rank[v] += self.damping * u_rank * prob
                else:
                    # Dangling node redistributes to teleport
                    for v in node_list:
                        next_rank[v] += self.damping * u_rank * teleport[v]

            # Check convergence L1 norm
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
        """
        seeds = {ent: 1.0 for ent in query_entities if ent in self.nodes}
        ranks = self.personalized_pagerank(seeds)

        # Filter and rank by PPR score, excluding query seeds themselves if desired
        ranked_nodes = sorted(ranks.items(), key=lambda x: x[1], reverse=True)
        results = []
        for nid, score in ranked_nodes:
            if nid in self.node_metadata:
                results.append((nid, round(score, 5), self.node_metadata[nid]))
            if len(results) >= top_k_nodes:
                break

        return results
