# Codebase Assistant — Backend

FastAPI backend for **Codebase Assistant**, an AI assistant that answers questions about GitHub repositories using Retrieval-Augmented Generation (RAG).

## Requirements

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/)

## Setup

```bash
uv sync
```

## Run

```bash
uv run uvicorn app.main:app --reload
```

- API base URL: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs

## Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `GET` | `/about` | Project information |
| `POST` | `/repositories` | Register a GitHub repository URL |
| `GET` | `/repositories` | List repositories |
| `DELETE` | `/repositories/{repository_id}` | Delete a repository |

Most repository routes are currently placeholders and will be connected to the database and RAG pipeline in later phases.

## Project layout

```text
backend/
├── app/
│   ├── main.py               # FastAPI application, router registration
│   ├── api/routes/
│   │   ├── health.py
│   │   ├── about.py
│   │   ├── repositories.py
│   │   └── chat.py           # placeholder
│   └── schemas/
│       └── repository.py     # RepositoryCreate (github_url: HttpUrl)
├── pyproject.toml
└── uv.lock
```

## Example requests

```bash
curl http://127.0.0.1:8000/health

curl -X POST http://127.0.0.1:8000/repositories \
  -H "Content-Type: application/json" \
  -d '{"github_url": "https://github.com/mchati42/RAG_42"}'
```

For the full project description and roadmap, see the [root README](../README.md) and [`docs/README.md`](../docs/README.md).
