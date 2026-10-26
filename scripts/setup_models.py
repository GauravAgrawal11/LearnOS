#!/usr/bin/env python3
"""
LearnOS — Model Setup & Verification Script
Reads config/models.yml and pulls required models via Ollama.
"""

import json
import sys
import urllib.request
from pathlib import Path

OLLAMA_BASE = "http://127.0.0.1:11434"


def check_ollama_alive() -> bool:
    try:
        req = urllib.request.Request(f"{OLLAMA_BASE}/api/tags")
        with urllib.request.urlopen(req, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def pull_model(name: str):
    print(f"\n--- Pulling Ollama Model: {name} ---")
    url = f"{OLLAMA_BASE}/api/pull"
    payload = json.dumps({"name": name, "stream": False}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            data = json.loads(r.read().decode())
            print(f"Result for {name}: {data.get('status', 'complete')}")
            return True
    except Exception as e:
        print(f"Failed to pull {name}: {e}")
        return False


def test_embedding(model_name: str = "bge-m3") -> bool:
    print(f"\n--- Testing Embedding Output Dimension for {model_name} ---")
    url = f"{OLLAMA_BASE}/api/embeddings"
    payload = json.dumps({"model": model_name, "prompt": "LearnOS local knowledge indexing"}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode())
            emb = data.get("embedding", [])
            print(f"Model {model_name} returned vector with dimension: {len(emb)}")
            if len(emb) == 1024:
                print(" Dimension matches configured EMBEDDING_DIMENSION (1024)")
                return True
            else:
                print(f"⚠️ Dimension mismatch: expected 1024, got {len(emb)}")
                return False
    except Exception as e:
        print(f"Embedding test error: {e}")
        return False


def test_structured_chat(model_name: str = "qwen2.5:7b") -> bool:
    print(f"\n--- Testing Structured JSON Output for {model_name} ---")
    url = f"{OLLAMA_BASE}/api/generate"
    schema = {
        "type": "object",
        "properties": {
            "standalone_question": {"type": "string"},
            "sub_queries": {"type": "array", "items": {"type": "string"}},
            "is_chit_chat": {"type": "boolean"},
        },
        "required": ["standalone_question", "sub_queries", "is_chit_chat"],
    }
    payload = json.dumps({
        "model": model_name,
        "prompt": "Rewrite the user question: 'what were the key equations?' in the context of neural networks.",
        "format": schema,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode())
            res_text = data.get("response", "")
            parsed = json.loads(res_text)
            print("Successfully received structured JSON from Qwen 2.5:")
            print(json.dumps(parsed, indent=2))
            return True
    except Exception as e:
        print(f"Structured chat test error: {e}")
        return False


def main():
    if not check_ollama_alive():
        print("❌ Error: Ollama is not running on http://127.0.0.1:11434")
        print("Please start the Ollama application first.")
        sys.exit(1)

    print("Ollama service detected online!")

    # Models to pull
    target_chat = "qwen2.5:7b"
    target_embed = "bge-m3"

    pull_model(target_chat)
    pull_model(target_embed)

    test_embedding(target_embed)
    test_structured_chat(target_chat)


if __name__ == "__main__":
    main()
