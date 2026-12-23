# Codebase Assistant

> An AI-powered assistant that helps developers understand large codebases using Retrieval-Augmented Generation (RAG).

## 📖 Overview

Understanding a large codebase is hard — especially when you join an existing project with thousands of files.

**Codebase Assistant** lets developers connect a GitHub repository and ask questions about its source code in natural language:

- *Where is user authentication implemented?*
- *How does the payment system work?*
- *Which files handle user registration?*
- *Explain how this function works.*

The application searches the repository, retrieves the most relevant code, and uses an LLM to generate answers with **file paths and line numbers** so developers can verify the result. If there isn't enough evidence, the assistant says so instead of guessing.

## 🚧 Project Status

The project is under active development:

- ✅ Backend scaffolded with **FastAPI** (`uv` project, health/about/repository routes)
- ✅ Repository request schema validated with **Pydantic**
- 🧭 Full roadmap and architecture: see [`docs/README.md`](./docs/README.md)
- 🎨 Frontend design: see [`docs/Codebase Assistant - Frontend design.pdf`](./docs/Codebase%20Assistant%20-%20Frontend%20design.pdf)
- ⏳ Frontend (React), PostgreSQL, Qdrant, RAG engine, Celery/Redis workers — planned

## 🧱 Planned Architecture

| Component | Technology |
| --- | --- |
| Frontend | React |
| Backend | Python, FastAPI |
| Main database | PostgreSQL |
| Vector database | Qdrant |
| Keyword search | BM25 |
| AI | LLM + embeddings |
| Background tasks | Celery + Redis |
| Repository integration | Git, GitHub API |
| Containers | Docker, Docker Compose |
| Testing | Pytest |

Expected workflow:

```text
GitHub repository
      │
      ▼
FastAPI backend ──► clone & read source files
      │                     │
      │                     ▼
      │              chunk + embed
      │                     │
      │              ┌──────┴───────┐
      │              ▼              ▼
      │           Qdrant           BM25
      │              └──────┬───────┘
      │                     ▼
      │              retrieve relevant chunks
      │                     │
      ▼                     ▼
   React UI ◄──── LLM answer + sources (file, lines)
```

## 📁 Repository Structure

```text
Codebase_Assistant/
├── backend/                  # FastAPI backend (in progress)
│   ├── app/
│   │   ├── main.py           # FastAPI app and router registration
│   │   ├── api/routes/       # health, about, repositories, chat (placeholder)
│   │   └── schemas/          # Pydantic request/response models
│   ├── pyproject.toml
│   └── uv.lock
└── docs/
    ├── README.md             # Full project specification and roadmap
    └── Codebase Assistant - Frontend design.pdf
```

## 🚀 Getting Started (Backend)

### Requirements

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/)

### Install & run

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/docs for the interactive Swagger UI.

### Available endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Health check → `{"status": "Ok"}` |
| `GET` | `/about` | Project info → `{"project": "Codebase Assistant"}` |
| `POST` | `/repositories` | Submit a GitHub repository URL (placeholder) |
| `GET` | `/repositories` | List repositories (placeholder) |
| `DELETE` | `/repositories/{repository_id}` | Delete a repository (placeholder) |

Example:

```bash
curl -X POST http://127.0.0.1:8000/repositories \
  -H "Content-Type: application/json" \
  -d '{"github_url": "https://github.com/mchati42/RAG_42"}'
```

More backend details: [`backend/README.md`](./backend/README.md).

## 🗺️ Roadmap

The full nine-phase roadmap is documented in [`docs/README.md`](./docs/README.md):

1. **Project setup** — backend, frontend, environment
2. **Backend API** — repository and chat endpoints
3. **Database** — PostgreSQL models
4. **Frontend** — React pages
5. **GitHub integration** — clone, read, filter source files
6. **RAG engine** — chunking, embeddings, BM25 + vector hybrid search, LLM answers with sources
7. **Background processing** — Redis + Celery indexing jobs
8. **Integration & testing** — end-to-end flow and automated tests
9. **Docker & deployment** — Dockerfiles and Docker Compose

## 🎯 Goal

> The goal is not just to make the application work — it's to understand how to build a complete full-stack RAG application.
