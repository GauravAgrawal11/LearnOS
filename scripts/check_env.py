#!/usr/bin/env python3
"""
LearnOS — Environment Check and Setup Script (Standard Library Only)
Usage:
    python scripts/check_env.py [--json] [--fix] [--install]
"""

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path

if sys.platform == "win32":
    getattr(sys.stdout, "reconfigure", lambda **kw: None)(encoding="utf-8")


def check_port(host: str, port: int) -> bool:
    """Returns True if the port is open/listening, False otherwise."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.6)
        return s.connect_ex((host, port)) == 0


def run_cmd(cmd: list[str]) -> tuple[bool, str]:
    """Runs a subprocess command safely."""
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        return res.returncode == 0, (res.stdout or res.stderr).strip()
    except Exception as e:
        return False, str(e)


def main():
    parser = argparse.ArgumentParser(description="LearnOS Environment Checker")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--fix", action="store_true", help="Attempt automatic fixes where possible")
    parser.add_argument("--install", action="store_true", help="Offer interactive installation of missing tools")
    args = parser.parse_args()

    results = []

    # 1. OS & Architecture
    os_name = platform.system()
    os_release = platform.release()
    results.append({
        "category": "System",
        "item": "Operating System",
        "status": "PASS",
        "version": f"{os_name} {os_release} ({platform.machine()})",
        "required": "Windows 10/11 (or WSL2) / Linux / macOS",
        "fix": "N/A"
    })

    # 2. Disk Space
    disk = shutil.disk_usage(".")
    free_gb = disk.free / (1024 ** 3)
    results.append({
        "category": "System",
        "item": "Free Disk Space",
        "status": "PASS" if free_gb >= 40 else "WARN",
        "version": f"{free_gb:.1f} GB free",
        "required": "≥ 40 GB free space for models & indexes",
        "fix": "Free disk space on this drive" if free_gb < 40 else "N/A"
    })

    # 3. Python Version
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = sys.version_info >= (3, 11)
    results.append({
        "category": "Tools",
        "item": "Python",
        "status": "PASS" if py_ok else "FAIL",
        "version": py_ver,
        "required": ">= 3.11 (Python 3.12 recommended)",
        "fix": "Install Python 3.12 from python.org" if not py_ok else "N/A"
    })

    # 4. Git
    git_ok, git_out = run_cmd(["git", "--version"])
    results.append({
        "category": "Tools",
        "item": "Git",
        "status": "PASS" if git_ok else "FAIL",
        "version": git_out if git_ok else "Not found",
        "required": "Git 2.x",
        "fix": "winget install Git.Git" if not git_ok else "N/A"
    })

    # 5. Node.js & NPM
    node_ok, node_out = run_cmd(["node", "--version"])
    if not node_ok:
        # Check portable node tool in repo
        portable_node = Path("backend/tools/node-v20.18.0-win-x64/node.exe")
        if portable_node.exists():
            node_ok = True
            node_out = f"v20.18.0 (portable at {portable_node})"
    results.append({
        "category": "Tools",
        "item": "Node.js",
        "status": "PASS" if node_ok else "FAIL",
        "version": node_out if node_ok else "Not found",
        "required": "Node.js >= 18 LTS",
        "fix": "Add backend/tools/node-v20.18.0-win-x64 to PATH or install Node LTS" if not node_ok else "N/A"
    })

    # 6. GPU & VRAM
    gpu_ok, gpu_out = run_cmd(["nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version", "--format=csv,noheader"])
    if gpu_ok:
        parts = [p.strip() for p in gpu_out.split(",")]
        gpu_name = parts[0] if len(parts) > 0 else "NVIDIA GPU"
        vram_total = parts[1] if len(parts) > 1 else "Unknown"
        vram_free = parts[2] if len(parts) > 2 else "Unknown"
        results.append({
            "category": "Hardware",
            "item": "NVIDIA GPU & VRAM",
            "status": "PASS",
            "version": f"{gpu_name} (Total: {vram_total}, Free: {vram_free})",
            "required": ">= 4-6 GB VRAM recommended for local LLM",
            "fix": "N/A"
        })
    else:
        results.append({
            "category": "Hardware",
            "item": "NVIDIA GPU",
            "status": "WARN",
            "version": "No GPU or nvidia-smi not in PATH",
            "required": "NVIDIA GPU (optional CPU fallback supported)",
            "fix": "Ensure NVIDIA GPU drivers are installed"
        })

    # 7. Docker
    docker_ok, docker_out = run_cmd(["docker", "--version"])
    results.append({
        "category": "Tools",
        "item": "Docker",
        "status": "PASS" if docker_ok else "WARN",
        "version": docker_out if docker_ok else "Docker not running or not in PATH",
        "required": "Docker Desktop (for Postgres & Qdrant containers)",
        "fix": "Start Docker Desktop or install from docker.com" if not docker_ok else "N/A"
    })

    # 8. Ollama API
    ollama_api_ok = False
    installed_models = []
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/tags")
        with urllib.request.urlopen(req, timeout=1.5) as res:
            if res.status == 200:
                ollama_api_ok = True
                data = json.loads(res.read().decode())
                installed_models = [m.get("name") for m in data.get("models", [])]
    except Exception:
        ollama_api_ok = False

    results.append({
        "category": "Services",
        "item": "Ollama Service (127.0.0.1:11434)",
        "status": "PASS" if ollama_api_ok else "WARN",
        "version": "Online" if ollama_api_ok else "Offline / Not started",
        "required": "Ollama running at http://127.0.0.1:11434",
        "fix": "Install Ollama from ollama.com and launch the application" if not ollama_api_ok else "N/A"
    })

    # 9. Target Models (qwen2.5:7b / qwen2.5:3b and bge-m3)
    has_qwen = any("qwen" in m.lower() for m in installed_models)
    has_bge = any("bge-m3" in m.lower() for m in installed_models)
    results.append({
        "category": "Models",
        "item": "Chat Model (Qwen 2.5)",
        "status": "PASS" if has_qwen else "WARN",
        "version": ", ".join([m for m in installed_models if "qwen" in m.lower()]) if has_qwen else "Not downloaded",
        "required": "qwen2.5:7b or qwen2.5:3b",
        "fix": "ollama pull qwen2.5:7b" if not has_qwen else "N/A"
    })
    results.append({
        "category": "Models",
        "item": "Embedding Model (BGE-M3)",
        "status": "PASS" if has_bge else "WARN",
        "version": "bge-m3 installed" if has_bge else "Not downloaded",
        "required": "bge-m3 (1024 dim)",
        "fix": "ollama pull bge-m3" if not has_bge else "N/A"
    })

    # 10. Port Availability Checks
    ports = [
        ("Web Frontend", "127.0.0.1", 3000),
        ("Backend API", "127.0.0.1", 8000),
        ("PostgreSQL", "127.0.0.1", 5432),
        ("Qdrant REST", "127.0.0.1", 6333),
        ("Ollama", "127.0.0.1", 11434),
    ]
    for name, host, p in ports:
        is_open = check_port(host, p)
        results.append({
            "category": "Ports",
            "item": f"Port {p} ({name})",
            "status": "INFO",
            "version": "In Use / Listening" if is_open else "Available",
            "required": "Available for LearnOS services",
            "fix": f"Port {p} is currently {'active' if is_open else 'free'}"
        })

    # Output JSON or Markdown
    if args.json:
        print(json.dumps(results, indent=2))
        return

    # Generate Markdown Report
    report_lines = [
        "# LearnOS — Environment Check Report",
        "",
        f"**Generated:** {platform.node()} ({platform.system()})",
        "",
        "| Category | Component | Status | Detected Version | Requirement | Recommended Fix |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in results:
        status_icon = " PASS" if r["status"] == "PASS" else (" WARN" if r["status"] == "WARN" else ("❌ FAIL" if r["status"] == "FAIL" else "ℹ️ INFO"))
        report_lines.append(f"| {r['category']} | {r['item']} | {status_icon} | {r['version']} | {r['required']} | {r['fix']} |")

    has_fail = any(r["status"] == "FAIL" for r in results)
    ready = "no" if has_fail else "yes"

    report_lines.append("")
    report_lines.append(f"**Ready for Part 2:** {ready}")

    report_content = "\n".join(report_lines)

    # Save to docs/ENVIRONMENT_REPORT.md
    docs_dir = Path("docs")
    docs_dir.mkdir(exist_ok=True)
    report_path = docs_dir / "ENVIRONMENT_REPORT.md"
    report_path.write_text(report_content, encoding="utf-8")

    # Print to console
    print(report_content)
    print(f"\nSaved environment report to {report_path}")


if __name__ == "__main__":
    main()
