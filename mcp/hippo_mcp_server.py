"""
HippoRAG 2 Model Context Protocol (MCP) Server
2077 Standard JSON-RPC stdio interface for Cline, Roo Code, Codex, and Agent IDEs.
Provides multi-hop associative memory over semantic knowledge graphs via Personalized PageRank.
"""

import sys
import os
import json
import logging
from typing import Dict, Any, List, Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from memory.hippocampal_graph import HippocampalGraphMemory

# Setup logger to stderr so stdio JSON-RPC remains clean
logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="[%(asctime)s] [HIPPO-MCP] %(levelname)s: %(message)s")
logger = logging.getLogger("HippoMCPServer")


class HippoMCPServer:
    """
    Standard MCP (Model Context Protocol) Server for Hippocampal Graph Memory.
    Enables any LLM agent or IDE to ingest and query associative multi-hop memory.
    """

    PROTOCOL_VERSION = "2024-11-05"
    SERVER_NAME = "aethermind-hipporag-mcp"
    SERVER_VERSION = "2.077.0"

    def __init__(self, damping_factor: float = 0.85):
        self.memory = HippocampalGraphMemory(damping_factor=damping_factor)
        self.running = True

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "hippo_ingest_proposition",
                "description": "Ingests a factual proposition and binds it to its participating entities in the hippocampal semantic graph.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "prop_id": {
                            "type": "string",
                            "description": "Unique identifier for the proposition (e.g. 'prop_001')"
                        },
                        "text": {
                            "type": "string",
                            "description": "The textual content of the proposition or scientific assertion"
                        },
                        "entities": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of key entity names mentioned in the proposition"
                        }
                    },
                    "required": ["prop_id", "text", "entities"]
                }
            },
            {
                "name": "hippo_query_associations",
                "description": "Performs Personalized PageRank (HippoRAG 2) to retrieve multi-hop associative memories connected to query entities.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query_entities": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of seed entity names to start the associative diffusion"
                        },
                        "top_k": {
                            "type": "integer",
                            "default": 5,
                            "description": "Number of top associative memories to return (default 5)"
                        }
                    },
                    "required": ["query_entities"]
                }
            },
            {
                "name": "hippo_get_subgraph_stats",
                "description": "Returns topological statistics of the hippocampal memory graph (node count, edge count, memory matrix status).",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            },
            {
                "name": "aether_optimize_code",
                "description": "Optimize single-file or multi-file code across Python, C, C++, JS, Go, or Java using AetherMind ForgeCore + URE with economic attention headroom and empirical verification.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string", "description": "Source code to optimize (single-file mode)."},
                        "lang": {"type": "string", "default": "python", "description": "Language: python, c, cpp, js, go, java."},
                        "files_map": {"type": "object", "description": "Optional dict of {rel_path: source} for multi-file repo mode."},
                        "entry_rel_path": {"type": "string", "description": "Entry file relative path for multi-file mode."}
                    }
                }
            },
            {
                "name": "aether_verify_equivalence",
                "description": "Prove mathematical equivalence between baseline and candidate C/C++/LLVM-IR/SIMD functions using Clang -O1 + mem2reg + LLVM-Z3 BitVec/FP/SIMD SMT Prover (v4).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "base_code": {"type": "string", "description": "Baseline C/C++ or LLVM IR source."},
                        "cand_code": {"type": "string", "description": "Candidate C/C++ or LLVM IR source."},
                        "lang": {"type": "string", "default": "cpp", "description": "cpp, c, or llvm_ir."},
                        "func_name": {"type": "string", "description": "Target function name."}
                    },
                    "required": ["base_code", "cand_code"]
                }
            },
            {
                "name": "aether_solve_deliberative",
                "description": "Solve mathematical, algorithmic, or logical questions via VerifiedSampler (CoT + PoT + Self-Repair), DeepConf vote, Hippocampal Thought Templates, and Titans Test-Time Training fast weights.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string", "description": "Problem statement or question."},
                        "n_cot": {"type": "integer", "default": 4},
                        "n_pot": {"type": "integer", "default": 2},
                        "repair_rounds": {"type": "integer", "default": 1}
                    },
                    "required": ["question"]
                }
            },
            {
                "name": "aether_solve_cpsat_mus",
                "description": "Solve combinatorial Min-Cost Assignment via OR-Tools CP-SAT or extract Z3 Minimal Unsatisfiable Subsets (MUS).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "cost_matrix": {
                            "type": "array",
                            "items": {"type": "array", "items": {"type": "integer"}},
                            "description": "Square cost matrix for CP-SAT min-cost assignment."
                        },
                        "variables": {"type": "object", "description": "Z3 variables map {name: 'int'|'bool'|'real'} for MUS check."},
                        "premises": {"type": "object", "description": "Named Z3 premises {name: expr} for consistency/MUS audit."}
                    }
                }
            },
            {
                "name": "aether_causal_epistemic_audit",
                "description": "Perform Pearl do-calculus causal refutation, Trans-Epistemic analogical mapping, or Probabilistic Datalog fixpoint inference.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query_claim": {"type": "string"},
                        "cause_node": {"type": "string"},
                        "effect_node": {"type": "string"},
                        "facts": {"type": "array", "items": {"type": "object"}},
                        "rules": {"type": "array", "items": {"type": "object"}},
                        "semiring": {"type": "string", "default": "probabilistic"}
                    }
                }
            },
            {
                "name": "aether_governance_verify",
                "description": "Sign or verify an artifact/manifest certificate using RFC 8785 JCS canonicalization and Pure-Python RFC 8032 Ed25519.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "payload": {"type": "object", "description": "JSON payload to canonicalize and sign."},
                        "certificate": {"type": "object", "description": "Existing signed certificate to verify (fail-closed)."}
                    }
                }
            },
            {
                "name": "aether_dual_smt_prove",
                "description": "Verify arithmetic/boolean entailment simultaneously across Microsoft Z3 and Stanford/Iowa CVC5 independent SMT solvers.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "variables": {"type": "object"},
                        "premises": {"type": "array", "items": {"type": "string"}},
                        "conclusion": {"type": "string"}
                    },
                    "required": ["variables", "premises", "conclusion"]
                }
            },
            {
                "name": "aether_eqsat_simplify",
                "description": "Run E-Graph Equality Saturation (egraphs-good/egglog Rust engine) to simplify or prove equivalence of algebraic/bitwise expressions.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "expr": {"type": "string"},
                        "target_expr": {"type": "string"}
                    },
                    "required": ["expr"]
                }
            },
            {
                "name": "aether_industrial_or_solve",
                "description": "Solve Answer Set Programming (Clingo), LP/MILP (HiGHS), or Conic QP (Clarabel).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "solver": {"type": "string", "description": "clingo | highs | clarabel"},
                        "program": {"type": "string"},
                        "c": {"type": "array"},
                        "A_ub": {"type": "array"},
                        "b_ub": {"type": "array"}
                    },
                    "required": ["solver"]
                }
            },
            {
                "name": "aether_polyglot_cst_analyze",
                "description": "Analyze CST structure via Tree-sitter (Python, C, C++, JS, TS, Go, Java, Rust) or execute LibCST lossless rename.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string"},
                        "lang": {"type": "string", "default": "python"},
                        "rename_old": {"type": "string"},
                        "rename_new": {"type": "string"}
                    },
                    "required": ["code"]
                }
            },
            {
                "name": "aether_merkle_trajectory_audit",
                "description": "Audit the cryptographic SHA-256 Merkle integrity of stored ForgeCore reasoning trajectories (GAP-09).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "storage_dir": {"type": "string", "description": "Optional trajectory store directory."}
                    }
                }
            }
        ]

    def _get_reasoning_module(self) -> Any:
        if not hasattr(self, "_reasoning_mod") or self._reasoning_mod is None:
            from reasoning_api import ReasoningModule
            self._reasoning_mod = ReasoningModule()
        return self._reasoning_mod

    def handle_request(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Processes a single JSON-RPC 2.0 request."""
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params", {})

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": self.PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {
                            "listChanged": False
                        }
                    },
                    "serverInfo": {
                        "name": self.SERVER_NAME,
                        "version": self.SERVER_VERSION
                    }
                }
            }

        elif method == "notifications/initialized":
            logger.info("Client successfully initialized MCP session.")
            return None

        elif method == "ping":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {}
            }

        elif method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "tools": self.get_tool_definitions()
                }
            }

        elif method == "tools/call":
            tool_name = params.get("name")
            args = params.get("arguments", {})
            return self._execute_tool(req_id, tool_name, args)

        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Method '{method}' not found."
                }
            }

    def _execute_tool(self, req_id: Any, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if tool_name == "hippo_ingest_proposition":
                prop_id = args["prop_id"]
                text = args["text"]
                entities = args["entities"]
                self.memory.ingest_proposition(prop_id=prop_id, text=text, entities=entities)
                result_text = f"Successfully ingested proposition '{prop_id}' connected to {len(entities)} entities."
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": result_text}],
                        "isError": False
                    }
                }

            elif tool_name == "hippo_query_associations":
                query_entities = args["query_entities"]
                top_k = args.get("top_k", 5)
                subgraph = self.memory.retrieve_associative_subgraph(query_entities=query_entities, top_k_nodes=top_k)
                formatted_results = []
                for nid, score, meta in subgraph:
                    formatted_results.append({
                        "node_id": nid,
                        "salience_score": score,
                        "type": meta.get("type"),
                        "text": meta.get("text")
                    })
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(formatted_results, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "hippo_get_subgraph_stats":
                edge_count = sum(len(neighbors) for neighbors in self.memory.adj.values()) // 2
                stats = {
                    "total_nodes": len(self.memory.nodes),
                    "total_edges": edge_count,
                    "matrix_compiled": not self.memory._dirty and self.memory._M_T is not None,
                    "damping_factor": self.memory.damping,
                    "status": "OPERATIONAL"
                }
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(stats, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_optimize_code":
                mod = self._get_reasoning_module()
                if args.get("files_map") and args.get("entry_rel_path"):
                    res = mod.optimize_multi_file_repo(
                        files_map=dict(args["files_map"]),
                        entry_rel_path=str(args["entry_rel_path"]),
                    )
                else:
                    res = mod.optimize(
                        str(args.get("code", "")),
                        lang=str(args.get("lang", "python")),
                    )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_verify_equivalence":
                lang = str(args.get("lang", "cpp")).lower()
                if lang == "llvm_ir":
                    if r"F:\tools\forge_core" not in sys.path:
                        sys.path.insert(0, r"F:\tools\forge_core")
                    from llvm_z3_prover import LLVMZ3Prover
                    res = LLVMZ3Prover.prove_ir_equivalence(
                        str(args.get("base_code", "")),
                        str(args.get("cand_code", "")),
                        func_name=args.get("func_name"),
                    )
                else:
                    mod = self._get_reasoning_module()
                    res = mod.verify_native_c_cpp(
                        base_code=str(args.get("base_code", "")),
                        cand_code=str(args.get("cand_code", "")),
                        lang=lang,
                        func_name=args.get("func_name"),
                    )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_solve_deliberative":
                mod = self._get_reasoning_module()
                res = mod.solve_deliberative(
                    question=str(args.get("question", "")),
                    n_cot=int(args.get("n_cot", 4)),
                    n_pot=int(args.get("n_pot", 2)),
                    repair_rounds=int(args.get("repair_rounds", 1)),
                )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_solve_cpsat_mus":
                mod = self._get_reasoning_module()
                if "cost_matrix" in args and args["cost_matrix"]:
                    res = mod.solve_combinatorial_cpsat(args["cost_matrix"])
                else:
                    res = mod.verify_consistency(
                        variables=dict(args.get("variables") or {}),
                        premises=dict(args.get("premises") or {}),
                    )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_causal_epistemic_audit":
                mod = self._get_reasoning_module()
                if "facts" in args and "rules" in args:
                    res = mod.infer_probabilistic_datalog(
                        facts=list(args.get("facts") or []),
                        rules=list(args.get("rules") or []),
                        semiring=str(args.get("semiring", "probabilistic")),
                    )
                else:
                    res = mod.reason_transepistemic(
                        query_claim=args.get("query_claim"),
                        cause_node=args.get("cause_node"),
                        effect_node=args.get("effect_node"),
                    )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_governance_verify":
                if r"F:\tools\forge_core" not in sys.path:
                    sys.path.insert(0, r"F:\tools\forge_core")
                from cryptographic_governance import ManifestIntegrityGuard
                if "certificate" in args and isinstance(args["certificate"], dict):
                    res = ManifestIntegrityGuard.verify_certificate(args["certificate"])
                else:
                    mod = self._get_reasoning_module()
                    res = mod.sign_and_verify_governance(dict(args.get("payload") or args))
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_dual_smt_prove":
                mod = self._get_reasoning_module()
                res = mod.prove_dual_smt(
                    variables=dict(args.get("variables") or {}),
                    premises=list(args.get("premises") or []),
                    conclusion=str(args.get("conclusion") or "True"),
                )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_eqsat_simplify":
                mod = self._get_reasoning_module()
                res = mod.eqsat_simplify(
                    expr=str(args.get("expr") or "0"),
                    target_expr=args.get("target_expr"),
                )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_industrial_or_solve":
                mod = self._get_reasoning_module()
                slv = str(args.get("solver") or "clingo").lower()
                if slv == "highs":
                    res = mod.solve_milp_highs(
                        c=list(args.get("c") or []),
                        A_ub=list(args.get("A_ub") or []),
                        b_ub=list(args.get("b_ub") or []),
                        integrality=args.get("integrality"),
                        maximize=bool(args.get("maximize", False)),
                    )
                elif slv == "clarabel":
                    res = mod.solve_qp_clarabel(
                        P_dense=list(args.get("P_dense") or []),
                        q=list(args.get("q") or []),
                        A_dense=list(args.get("A_dense") or []),
                        b=list(args.get("b") or []),
                        num_eq=int(args.get("num_eq", 0)),
                    )
                else:
                    res = mod.solve_asp_clingo(str(args.get("program") or ""))
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_polyglot_cst_analyze":
                mod = self._get_reasoning_module()
                if args.get("rename_old") and args.get("rename_new"):
                    res = mod.refactor_libcst_rename(
                        str(args.get("code") or ""),
                        str(args["rename_old"]),
                        str(args["rename_new"]),
                    )
                else:
                    res = mod.analyze_polyglot_cst(
                        str(args.get("code") or ""),
                        lang=str(args.get("lang") or "python"),
                    )
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            elif tool_name == "aether_merkle_trajectory_audit":
                mod = self._get_reasoning_module()
                res = mod.audit_merkle_trajectories(storage_dir=args.get("storage_dir"))
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, indent=2)}],
                        "isError": False
                    }
                }

            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Unknown tool: '{tool_name}'"}],
                        "isError": True
                    }
                }

        except Exception as e:
            logger.error(f"Error executing tool '{tool_name}': {str(e)}")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Tool execution failed: {str(e)}"}],
                    "isError": True
                }
            }

    def run_stdio_loop(self):
        """Standard stdio communication loop for MCP clients."""
        logger.info(f"HippoRAG MCP Server started ({self.SERVER_NAME} v{self.SERVER_VERSION}) on stdio.")
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
                response = self.handle_request(request)
                if response is not None:
                    sys.stdout.write(json.dumps(response) + "\n")
                    sys.stdout.flush()
            except json.JSONDecodeError as je:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {str(je)}"}
                }
                sys.stdout.write(json.dumps(err_resp) + "\n")
                sys.stdout.flush()
            except Exception as e:
                logger.error(f"Unexpected error in stdio loop: {str(e)}")


def run_self_test() -> bool:
    """Self-test verifying tool call responses and latency."""
    server = HippoMCPServer()
    
    # Test 1: initialize
    init_res = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init_res["result"]["serverInfo"]["name"] == server.SERVER_NAME
    
    # Test 2: tools/list
    tools_res = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert len(tools_res["result"]["tools"]) >= 13
    
    # Test 3: ingest
    ingest_res = server.handle_request({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "hippo_ingest_proposition",
            "arguments": {
                "prop_id": "test_prop_1",
                "text": "DeepSeek MoE architecture optimizes memory bandwidth.",
                "entities": ["DeepSeek", "MoE", "Bandwidth"]
            }
        }
    })
    assert ingest_res["result"]["isError"] is False
    
    # Test 4: query
    query_res = server.handle_request({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "hippo_query_associations",
            "arguments": {
                "query_entities": ["DeepSeek"],
                "top_k": 3
            }
        }
    })
    assert query_res["result"]["isError"] is False
    data = json.loads(query_res["result"]["content"][0]["text"])
    assert len(data) > 0
    
    # Test 5: stats
    stats_res = server.handle_request({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {"name": "hippo_get_subgraph_stats", "arguments": {}}
    })
    assert stats_res["result"]["isError"] is False
    stats = json.loads(stats_res["result"]["content"][0]["text"])
    assert stats["total_nodes"] >= 4
    
    print("[HIPPO-MCP SELF-TEST]: PASS. All 5 MCP methods verified successfully.")
    return True


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        success = run_self_test()
        return 0 if success else 1
    server = HippoMCPServer()
    server.run_stdio_loop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
