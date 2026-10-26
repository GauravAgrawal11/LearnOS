# LearnOS — Environment Check Report

**Generated:** Vivan (Windows)

| Category | Component | Status | Detected Version | Requirement | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |
| System | Operating System |  PASS | Windows 11 (AMD64) | Windows 10/11 (or WSL2) / Linux / macOS | N/A |
| System | Free Disk Space |  PASS | 61.9 GB free | ≥ 40 GB free space for models & indexes | N/A |
| Tools | Python |  PASS | 3.13.4 | >= 3.11 (Python 3.12 recommended) | N/A |
| Tools | Git |  PASS | git version 2.49.0.windows.1 | Git 2.x | N/A |
| Tools | Node.js |  PASS | v20.18.0 (portable at backend\tools\node-v20.18.0-win-x64\node.exe) | Node.js >= 18 LTS | N/A |
| Hardware | NVIDIA GPU & VRAM |  PASS | NVIDIA GeForce RTX 4050 Laptop GPU (Total: 6141 MiB, Free: 4858 MiB) | >= 4-6 GB VRAM recommended for local LLM | N/A |
| Tools | Docker |  WARN | Docker not running or not in PATH | Docker Desktop (for Postgres & Qdrant containers) | Start Docker Desktop or install from docker.com |
| Services | Ollama Service (127.0.0.1:11434) |  WARN | Offline / Not started | Ollama running at http://127.0.0.1:11434 | Install Ollama from ollama.com and launch the application |
| Models | Chat Model (Qwen 2.5) |  WARN | Not downloaded | qwen2.5:7b or qwen2.5:3b | ollama pull qwen2.5:7b |
| Models | Embedding Model (BGE-M3) |  WARN | Not downloaded | bge-m3 (1024 dim) | ollama pull bge-m3 |
| Ports | Port 3000 (Web Frontend) | ℹ️ INFO | Available | Available for LearnOS services | Port 3000 is currently free |
| Ports | Port 8000 (Backend API) | ℹ️ INFO | Available | Available for LearnOS services | Port 8000 is currently free |
| Ports | Port 5432 (PostgreSQL) | ℹ️ INFO | Available | Available for LearnOS services | Port 5432 is currently free |
| Ports | Port 6333 (Qdrant REST) | ℹ️ INFO | Available | Available for LearnOS services | Port 6333 is currently free |
| Ports | Port 11434 (Ollama) | ℹ️ INFO | Available | Available for LearnOS services | Port 11434 is currently free |

**Ready for Part 2:** yes