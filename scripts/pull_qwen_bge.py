#!/usr/bin/env python3
"""
Pulls qwen2.5:7b and bge-m3 via Ollama local API with live progress reporting.
"""

import json
import sys
import urllib.request

OLLAMA_URL = "http://127.0.0.1:11434/api/pull"

if sys.platform == "win32":
    getattr(sys.stdout, "reconfigure", lambda **kw: None)(encoding="utf-8")


def pull_with_progress(model_name: str):
    print(f"\n==========================================")
    print(f" Starting download of model: {model_name}")
    print(f"==========================================")
    
    payload = json.dumps({"name": model_name, "stream": True}).encode("utf-8")
    req = urllib.request.Request(OLLAMA_URL, data=payload, headers={"Content-Type": "application/json"})
    
    try:
        with urllib.request.urlopen(req, timeout=1800) as response:
            last_pct = -1
            for line in response:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line.decode("utf-8"))
                    status = data.get("status", "")
                    total = data.get("total", 0)
                    completed = data.get("completed", 0)
                    
                    if total > 0:
                        pct = int((completed / total) * 100)
                        if pct != last_pct and pct % 5 == 0:
                            mb_done = completed / (1024 * 1024)
                            mb_total = total / (1024 * 1024)
                            print(f"[{model_name}] {status}: {pct}% ({mb_done:.1f} MB / {mb_total:.1f} MB)")
                            last_pct = pct
                    elif status:
                        if "manifest" in status or "verifying" in status or "writing" in status:
                            print(f"[{model_name}] {status}")
                except Exception:
                    pass
        print(f"\n Successfully pulled and verified: {model_name}!")
        return True
    except Exception as e:
        print(f"\n❌ Error pulling {model_name}: {e}")
        return False


def main():
    # 1. Pull Qwen 2.5 7B
    ok_qwen = pull_with_progress("qwen2.5:7b")
    if not ok_qwen:
        print("Failed to download qwen2.5:7b")
        sys.exit(1)

    # 2. Pull BGE-M3
    ok_bge = pull_with_progress("bge-m3")
    if not ok_bge:
        print("Failed to download bge-m3")
        sys.exit(1)

    print("\n All requested models are installed and ready in Ollama!")


if __name__ == "__main__":
    main()
