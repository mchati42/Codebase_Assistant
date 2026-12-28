# Codebase Assistant — Learning Roadmap

This roadmap is our step-by-step plan.

We build one small part at a time.
We understand each part before moving on.
We keep the first version simple.

---

## Project Goal

A user gives a GitHub repository URL.
The user asks a question about the code.
The app finds the most relevant code and gives an answer with sources.

Each answer must show:

- file path
- line numbers
- code that supports the answer

If there is not enough information, the app must say so.

---

## Current Status

Done:

- [x] FastAPI backend scaffold
- [x] `GET /health`
- [x] `GET /about`
- [x] `POST /repositories` indexes a local path or GitHub URL
- [x] `GET /repositories` lists indexed repositories
- [x] `GET /repositories/{id}` returns one repository
- [x] `DELETE /repositories/{id}` deletes a repository
- [x] `POST /chat` answers with sources
- [x] `uv` project setup
- [x] `.gitignore` and cache cleanup
- [x] Project roadmap (this file)
- [x] Repository loader
- [x] Code chunker with line metadata
- [x] BM25 lexical retriever
- [x] Context/prompt builder and Qwen generator
- [x] Repository service and API integration (persistent DB storage)
- [x] Embeddings + vector search (hashing/transformers + Qdrant/in-memory)
- [x] Hybrid retrieval + reranking (Phase 9)
- [x] PostgreSQL models and conversations persisted
- [x] Celery + Redis background indexing
- [x] RAG evaluation (Recall@k, MRR)
- [x] React frontend
- [x] Docker / Docker Compose setup
- [x] Automated tests for RAG components, API, persistence, background jobs

Next:

- [ ] Optional polish: Alembic migrations, auth/login, embedding model tuning

---

## How We Work

1. One small task at a time.
2. Write the code yourself.
3. Test each part before moving on.
4. Keep commits small with simple messages.
5. Do not add a new tool until we need it.

---

## Phase 1 — Repository Loader and File Filtering

**Goal:** Find only the source files in a repository.

**Learn:**

- `pathlib`
- generators (`yield`)
- type hints
- simple error handling

**Build:**

- [x] `backend/app/rag/loader.py`
- [x] `iter_source_files(root: Path) -> Iterator[Path]`
- [x] Skip `.git`, `node_modules`, `venv`, `.venv`, `__pycache__`, `dist`, `build`
- [x] Keep only code extensions
- [x] Return relative paths only
- [x] Test on `backend/` and one small repo

**Done when:** The loader lists clean relative source file paths and skips noise.

---

## Phase 2 — Code Chunking and Metadata

**Goal:** Split code files into small useful pieces with location data.

**Learn:**

- classes / dataclasses
- line ranges
- metadata and why citations need it

**Build:**

- [x] `backend/app/rag/chunker.py`
- [x] A `Chunk` model with:
  - [x] `path`
  - [x] `start_line`
  - [x] `end_line`
  - [x] `language`
  - [x] `text`
- [x] Simple line-based chunking first
- [x] Tests for line numbers and chunk size

**Done when:** Every chunk has the correct file path and line range.

---

## Phase 3 — Embeddings and In-Memory Vector Search

**Goal:** Turn chunks into vectors and find similar chunks.

**Learn:**

- what an embedding is
- cosine similarity
- why we store vectors

**Build:**

- [x] `backend/app/rag/embeddings.py`
- [x] `backend/app/rag/retriever.py`
- [x] Store `(chunk, vector)` in a Python list first
- [x] Implement cosine similarity
- [x] Return top-k chunks for a question

**Done when:** A question returns relevant code chunks from a small repo.

**Do not use Qdrant yet.**

---

## Phase 4 — End-to-End Retrieval Test (No LLM)

**Goal:** Make the whole retrieval pipeline work from start to finish.

**Build:**

- [x] Small script or test:
  `load -> filter -> chunk -> embed -> store -> search`
- [x] Print top 5 chunks with `path:start-end`
- [x] Check results by hand

**Done when:** Retrieval works and the results make sense.

---

## Phase 5 — LLM Answer with Sources

**Goal:** Generate an answer using only the retrieved code.

**Learn:**

- context construction
- prompt construction
- how to handle "not enough information"

**Build:**

- [x] `backend/app/rag/prompt.py` or `context.py`
- [x] `backend/app/rag/generator.py`
- [x] Ask the LLM to use only the given context
- [x] Return answer + sources
- [x] Say "not enough information" when context is weak

**Done when:** Answers are correct and include file paths and line numbers.

---

## Phase 6 — FastAPI Integration

**Goal:** Connect the RAG pipeline to the API.

**Learn:**

- request and response schemas
- service layer
- basic error handling in FastAPI

**Build:**

- [x] Repository service that loads and indexes a local repo
- [x] Connect `POST /repositories` to the service
- [x] Add `POST /chat` endpoint
- [x] Chat request: question + repository id
- [x] Chat response: answer + sources
- [x] Return clear errors for bad input

**Done when:** You can call the API and get an answer with sources.

---

## Phase 7 — Save Data with PostgreSQL

**Goal:** Store repositories, conversations, and messages.

**Only start this when the API works.**

**Learn:**

- tables and relationships
- SQLAlchemy or similar ORM
- migrations

**Build:**

- [x] PostgreSQL setup
- [x] Connection setup
- [x] Tables: `repositories`, `conversations`, `messages`
- [x] Save repository info and chat history

**Done when:** Data survives a server restart.

---

## Phase 8 — Replace In-Memory Store with Qdrant

**Goal:** Store vectors in a real vector database.

**Learn:**

- collections and points
- payload metadata
- vector search filters

**Build:**

- [x] Qdrant setup
- [x] Store chunk vectors + metadata
- [x] Search by vector
- [x] Keep the same retriever interface

**Done when:** Retrieval works the same as Phase 3, but uses Qdrant.

---

## Phase 9 — BM25, Hybrid Retrieval, and Reranking

**Goal:** Improve retrieval quality.

**Learn:**

- keyword search with BM25
- hybrid search
- score fusion
- reranking

**Build:**

- [x] BM25 index over chunk text
- [x] Run BM25 search and vector search
- [x] Combine results (hybrid)
- [x] Add reranking
- [x] Compare result quality

**Done when:** Hybrid search finds relevant code that vector search alone misses.

---

## Phase 10 — RAG Evaluation

**Goal:** Measure if retrieval and answers are good.

**Learn:**

- retrieval metrics (Recall@k, MRR)
- answer quality checks
- test datasets

**Build:**

- [x] Small question dataset for a test repo
- [x] Evaluate retrieval
- [x] Evaluate answers and citations
- [x] Save results

**Done when:** You can show numbers before and after a change.

---

## Phase 11 — Background Indexing (Redis + Celery)

**Goal:** Do not make the user wait during big repository indexing.

**Only start this when indexing is slow in real use.**

**Learn:**

- why background jobs exist
- task queue basics

**Build:**

- [x] Redis setup
- [x] Celery worker
- [x] Indexing task
- [x] Indexing status in API
- [x] Status in repository record

**Done when:** The API returns fast and indexing runs in the background.

---

## Phase 12 — Simple Frontend

**Goal:** A simple UI to use the app.

**Keep it very simple. No fancy design.**

**Build:**

- [x] React app with minimal setup
- [x] Form to add a repository
- [x] Repository list
- [x] Chat box
- [x] Show answer and sources
- [x] Show loading and errors

**Done when:** A user can add a repo, ask a question, and see sources.

---

## Phase 13 — Tests and Code Quality

**Goal:** Keep the project safe to change.

**Build:**

- [x] `pytest` setup
- [x] Tests for loader
- [x] Tests for chunker
- [x] Tests for retriever
- [x] API tests
- [x] Clean type hints and clear errors

**Done when:** Tests catch broken code before you push.

---

## Phase 14 — Docker and Deployment

**Goal:** Run all services in a simple, repeatable way.

**Build:**

- [x] Backend Dockerfile
- [x] Frontend Dockerfile
- [x] `docker-compose.yml`
- [x] Services: backend, frontend, PostgreSQL, Qdrant, Redis
- [x] `.env.example`
- [x] Test the full stack

**Done when:** One command starts the whole app.

---

## Milestones

### Milestone 1 — Retrieval works
Phases 1–4

### Milestone 2 — Answers with sources
Phases 5–6

### Milestone 3 — Real storage
Phases 7–8

### Milestone 4 — Better retrieval + evaluation
Phases 9–10

### Milestone 5 — Full app
Phases 11–14

---

## Do Not Start Yet

Do not add these before the simple pipeline works:

- Qdrant
- PostgreSQL
- Redis
- Celery
- React
- Docker
- Reranking
- Logins or auth

Keep the first version small.

---

## Right Now

All roadmap phases are implemented in the backend + frontend. See `REPORT.md` for the summary, test results, and remaining polish ideas.
