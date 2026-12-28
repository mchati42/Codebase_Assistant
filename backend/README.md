# Codebase Assistant — Backend

FastAPI backend for **Codebase Assistant**, an AI assistant that answers questions about repositories using hybrid Retrieval-Augmented Generation (BM25 + vector search + reranking).

## Requirements

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/)
- Optional: `git` (GitHub URL indexing), PostgreSQL, Qdrant, Redis (full stack)

## Setup & run

```bash
uv sync
uv run uvicorn app.main:app --reload
```

- API base URL: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs

Defaults: SQLite DB, in-memory vector store, synchronous indexing, offline hashing embedder. Configure via environment variables (see [`.env.example`](../.env.example)).

## Full local stack (optional)

```bash
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/codebase_assistant
export QDRANT_URL=http://localhost:6333
export REDIS_URL=redis://localhost:6379/0
export USE_CELERY=true

uv run uvicorn app.main:app --reload
uv run celery -A app.workers.celery_app.celery_app worker --loglevel=info
```

## Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `GET` | `/about` | Project information |
| `POST` | `/auth/register`, `/auth/login`, `/auth/logout` | Account auth and token revocation |
| `GET/PATCH` | `/auth/me` | Current user profile |
| `POST` | `/repositories` | Index a repository from `local_path` or `github_url` |
| `GET` | `/repositories` | List indexed repositories |
| `GET` | `/repositories/{repository_id}` | Get one repository |
| `DELETE` | `/repositories/{repository_id}` | Delete owned repository, chunks, vectors, conversations |
| `GET` | `/repositories/{repository_id}/source` | Persisted source chunks for a path and line range |
| `POST` | `/chat` | Ask a question; returns `answer`, `sources`, `conversation_id` |
| `GET` | `/repositories/{repository_id}/conversations` | List conversations |
| `GET` | `/conversations/{conversation_id}` | Get owned conversation history |
| `GET` | `/conversations/{conversation_id}/messages` | Get owned conversation messages |
| `DELETE` | `/conversations/{conversation_id}` | Delete an owned conversation |

### Example

```bash
curl -X POST http://127.0.0.1:8000/repositories \
  -H "Content-Type: application/json" \
  -d '{"local_path": "/path/to/repo"}'

curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"repository_id": 1, "question": "where is the health endpoint?"}'
```

`POST /repositories` also accepts `{"github_url": "https://github.com/owner/repo"}`. With `USE_CELERY=true`, indexing runs in the background (`status`: `pending` → `indexing` → `ready` / `failed`); poll `GET /repositories/{id}` or `GET /repositories`.

The default cloud generator is Cloudflare Workers AI (`GENERATOR_PROVIDER=workers_ai`). Local Qwen inference is optional and requires installing `transformers`, `torch`, and `accelerate` separately.

## Project layout

```text
backend/
├── app/
│   ├── main.py                  # create_app() factory + app instance
│   ├── api/
│   │   ├── dependencies.py
│   │   └── routes/              # health, about, repositories, chat
│   ├── core/config.py           # pydantic-settings Settings
│   ├── database/
│   │   ├── connection.py        # engine/session factory + init_db
│   │   └── models.py            # User, AuthToken, Repository, CodeChunkRecord, Conversation, Message
│   ├── rag/
│   │   ├── loader.py
│   │   ├── chunker.py
│   │   ├── embeddings.py        # HashingEmbedder, TransformerEmbedder, cosine
│   │   ├── retriever.py         # BM25
│   │   ├── vector_store.py      # InMemoryVectorStore, QdrantVectorStore
│   │   ├── hybrid.py            # RRF + reranker
│   │   ├── context.py
│   │   ├── generator.py         # WorkersAIGenerator + optional QwenGenerator
│   │   └── evaluation.py        # Recall@k, MRR
│   ├── schemas/                 # Pydantic models
│   ├── services/
│   │   ├── repository_service.py
│   │   ├── github_service.py
│   │   └── service_factory.py
│   └── workers/                 # Celery app + index_repository task
├── evaluation/
│   ├── questions.json
│   └── results.json
├── scripts/
├── tests/
├── Dockerfile
├── pyproject.toml
└── uv.lock
```

## Tests

```bash
uv run pytest -q
# or
uv run python -m unittest discover -s tests -v
```

## Evaluation

```bash
uv run python -m scripts.evaluate_retrieval
uv run python -m scripts.evaluate_retrieval --output evaluation/results.json
```

## Demo scripts

```bash
uv run python -m scripts.demo_lexical_search "where is the health endpoint?" --root .
uv run python -m scripts.demo_answer "where is the health endpoint?" --root . --fake
```
