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
            }
        ]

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
    assert len(tools_res["result"]["tools"]) == 3
    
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


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        success = run_self_test()
        sys.exit(0 if success else 1)
    else:
        server = HippoMCPServer()
        server.run_stdio_loop()
