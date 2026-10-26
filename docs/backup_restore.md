# LearnOS Backup & Restore Guide (Module 10)

LearnOS is local-first: all project metadata, vectors, and relational states reside in PostgreSQL (`learnos` database), and all uploaded documents, media, extracted frames, and audio reside on disk under `data/`.

This guide outlines both **Project-level portability** (single-click ZIP export & import) and **Full local system backup/restore**.

---

## 1. Project-Level Backup & Export (Portable ZIP)

### Exporting a Project
LearnOS allows exporting any active project into a self-contained ZIP archive containing:
- `project.json`: Complete relational graph (resources, chunk metadata, embeddings, quizzes, flashcard SM-2 schedules, studio mind-maps, chat histories, citations, and memories).
- `notes/*.md`: Every note formatted as standard Markdown with YAML frontmatter.
- `manifest.json`: Checksum inventory of all archive contents.

**Via API:**
```bash
curl -X GET "http://127.0.0.1:8000/projects/{project_id}/export" -o my_project.zip
```

### Importing / Restoring a Project
You can import a project ZIP onto any LearnOS instance. LearnOS restores the project with unique IDs, avoiding foreign key conflicts, and re-links assets and chunks.

**Via API:**
```bash
curl -X POST "http://127.0.0.1:8000/projects/import" \
  -F "file=@my_project.zip" \
  -F "target_name=My Restored Project"
```

The server returns a structured import receipt:
```json
{
  "status": "success",
  "project_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "project_name": "My Restored Project",
  "counts": {
    "resources": 3,
    "chunks": 48,
    "notes": 2,
    "flashcards": 10,
    "quizzes": 1,
    "artifacts": 1,
    "chats": 2,
    "messages": 8,
    "memories": 4
  },
  "imported_at": "2026-10-27T00:00:00Z"
}
```

---

## 2. Full Local System Backup & Recovery

For disaster recovery or moving your entire workspace to a new computer:

### Step 1: Dump PostgreSQL & pgvector Database
Make sure Docker Compose is running:
```bash
# Windows PowerShell
docker exec -t learnos-db pg_dump -U postgres -d learnos --clean --if-exists > backup_learnos.sql

# Linux / macOS
docker exec -t learnos-db pg_dump -U postgres -d learnos --clean --if-exists > backup_learnos.sql
```

### Step 2: Archive Local Data Directory (`data/`)
The `data/` folder stores PDFs, extracted audio files, keyframe images, and thumbnails:
```bash
# Windows PowerShell (Compress-Archive)
Compress-Archive -Path .\data\* -DestinationPath .\backup_learnos_data.zip

# Linux / macOS (tar)
tar -czvf backup_learnos_data.tar.gz data/
```

---

## 3. Full Local System Restore

### Step 1: Initialize Clean Database
```bash
docker compose down -v
docker compose up -d
```
Wait a few seconds for PostgreSQL to report healthy:
```bash
docker compose ps
```

### Step 2: Restore Database Dump
```bash
# Windows PowerShell
Get-Content backup_learnos.sql | docker exec -i learnos-db psql -U postgres -d learnos

# Linux / macOS
cat backup_learnos.sql | docker exec -i learnos-db psql -U postgres -d learnos
```

### Step 3: Restore Data Directory
```bash
# Windows PowerShell
Expand-Archive -Path .\backup_learnos_data.zip -DestinationPath .\data -Force

# Linux / macOS
tar -xzvf backup_learnos_data.tar.gz
```

### Step 4: Verify System Integrity
Run the deep health probe to ensure all database connections, pgvector extensions, and files are accessible:
```bash
curl -X GET "http://127.0.0.1:8000/health/deep"
```
You should receive `status: "ok"` across DB, embeddings, and vector store.
