"""
Meta-Cortex Reverse Proxy Server Launcher
Runs OpenAI-Compatible API on http://localhost:8000
"""

import sys
import os
import argparse
import uvicorn

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from proxy.meta_cortex_proxy import MetaCortexProxy


def main():
    parser = argparse.ArgumentParser(description="Meta-Cortex 2077 Reverse Proxy Server")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default 8000)")
    parser.add_argument("--upstream", type=str, default="http://localhost:8080/v1", help="Upstream llama-server/SGLang address")
    args = parser.parse_args()

    proxy = MetaCortexProxy(upstream_url=args.upstream)
    print(f"================================================================================")
    print(f" [AETHERMIND] META-CORTEX OPENAI-COMPATIBLE REVERSE PROXY RUNNING")
    print(f" -> Listening at: http://{args.host}:{args.port}/v1/chat/completions")
    print(f" -> Upstream LLM: {args.upstream}")
    print(f" -> Interceptors: OptiLLM TTC, HippoRAG 2 Memory, Z3 SMT Unsat-Core & GenPRM")
    print(f"================================================================================")

    uvicorn.run(proxy.app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
