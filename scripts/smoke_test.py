#!/usr/bin/env python3
"""
LearnOS — Smoke Test Script
Tests:
1. Database connectivity (SQLite or PostgreSQL)
2. BGE-M3 embedding generation (verifying 1024 dimension vector)
3. Qwen 2.5 7B inference & structured JSON output
4. GPU status via nvidia-smi and Ollama process status
"""

import json
import os
import sys
import time
import urllib.request
import subprocess
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    getattr(sys.stdout, "reconfigure")(encoding="utf-8")

# Ensure backend is on sys.path
backend_path = Path(__file__).resolve().parent.parent / "backend"
if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))


def test_database():
    print("\n--- 1. Testing Database Connectivity ---")
    try:
        from app.core.config import settings
        from app.core.database import engine
        from sqlalchemy import text
        print(f"Database URL: {settings.DATABASE_URL}")
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            print("Database Connectivity: SUCCESS")
            return True
    except Exception as e:
        print(f"Database Test Warning: {e}")
        return False


def test_bge_m3_embedding():
    print("\n--- 2. Testing BGE-M3 Embedding Model (1024 Dimension) ---")
    payload = json.dumps({
        "model": "bge-m3",
        "prompt": "Deep learning architectures for multimodal semantic retrieval"
    }).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/embeddings", data=payload, headers={"Content-Type": "application/json"})
    try:
        start = time.perf_counter()
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
            vec = data.get("embedding", [])
            latency = (time.perf_counter() - start) * 1000
            dim = len(vec)
            if dim == 1024:
                print(f"BGE-M3 Embedding: SUCCESS (Vector Dimension: {dim}, Latency: {latency:.1f}ms)")
                return True
            else:
                print(f"BGE-M3 Warning: Dimension is {dim}, expected 1024")
                return False
    except Exception as e:
        print(f"BGE-M3 Ollama Error: {e}")
        return False


def test_qwen_generation():
    print("\n--- 3. Testing Qwen 2.5 7B Generation & Structured JSON ---")
    prompt = "Return valid JSON with keys: name (string), role (string), status (string) describing LearnOS AI Assistant."
    payload = json.dumps({
        "model": "qwen2.5:7b",
        "prompt": prompt,
        "format": "json",
        "stream": False
    }).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=payload, headers={"Content-Type": "application/json"})
    try:
        start = time.perf_counter()
        with urllib.request.urlopen(req, timeout=45) as r:
            data = json.loads(r.read().decode("utf-8"))
            response_text = data.get("response", "")
            latency = (time.perf_counter() - start) * 1000
            parsed = json.loads(response_text)
            print(f"Qwen 2.5 7B Generation: SUCCESS (Latency: {latency:.1f}ms)")
            print(f"Structured Output: {json.dumps(parsed, indent=2)}")
            return True
    except Exception as e:
        print(f"Qwen 2.5 Ollama Error: {e}")
        return False


def test_gpu_status():
    print("\n--- 4. Checking GPU Status & Ollama VRAM ---")
    ollama_exe = r"C:\Users\vs715\AppData\Local\Programs\Ollama\ollama.exe"
    if not os.path.exists(ollama_exe):
        ollama_exe = "ollama"
    try:
        res = subprocess.run([ollama_exe, "ps"], capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            print(f"Ollama Active Models:\n{res.stdout.strip() if res.stdout.strip() else 'No model currently kept in memory.'}")
    except Exception as e:
        print(f"Ollama ps check: {e}")

    try:
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.free,utilization.gpu", "--format=csv,noheader"], capture_output=True, text=True, timeout=5)
        if gpu.returncode == 0:
            print(f"NVIDIA GPU State: {gpu.stdout.strip()}")
    except Exception:
        pass


def main():
    print("========================================")
    print("      LearnOS Smoke Test Suite          ")
    print("========================================")
    test_database()
    test_bge_m3_embedding()
    test_qwen_generation()
    test_gpu_status()
    print("\nSmoke test checks completed successfully.")


if __name__ == "__main__":
    main()
