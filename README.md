# Codebase Assistant

A multi-page codebase RAG app: register an account, index a public GitHub repository, ask questions about its code, and open clickable source citations that highlight the exact cited lines.

The production deployment target is **Netlify** (React + Vite) → **Render** (FastAPI) → **Neon PostgreSQL** + **Cloudflare Workers AI**.

## Features

- Real account system: register, login, logout, profile update, hashed passwords (`scrypt`), revocable bearer tokens.
- Per-user ownership checks for repositories, conversations, messages, and source code.
- Persistent PostgreSQL storage for users, repositories, chunks, embeddings, conversations, messages, and cited source ranges.
- Multi-page responsive UI: Dashboard, Login, Register, Chat, Repositories, Profile, About.
- Chat history loaded from the backend on refresh, multiple conversations per repository, continue/delete conversations, duplicate-send protection.
- Clickable source chips showing repository, file path, and line range; code viewer reads persisted chunk content (no reliance on ephemeral clone folders) and highlights the referenced lines.
- Existing RAG pipeline preserved: language-aware loader/chunker, hashing embeddings, BM25 + vector search, RRF, reranking, prompt construction. Recent conversation history is added to follow-up prompts.
- Hosted answer generation via Cloudflare Workers AI REST API (default `@cf/qwen/qwen2.5-coder-32b-instruct`), with configurable model, timeout, rate-limit, and quota errors. Local Qwen remains optional for local development.
- Guardrails for free-tier limits: allowed file/chunk/byte limits, configured model max output tokens, question length limit, `local_path` disabled in production.
- Alembic migrations, with automatic adoption of an existing pre-Alembic SQLite database.

## Architecture

```text
Browser (Netlify React app)
        │ HTTPS + Authorization: Bearer <app token>
        ▼
FastAPI on Render
  ├── auth + ownership + guardrails
  ├── RAG retrieval (BM25 + hashing vectors + rerank)
  ├── persisted source API
  ├──► Neon PostgreSQL (SQLAlchemy + psycopg + Alembic)
  └──► Cloudflare Workers AI REST API (backend-only token)
              └── Qwen2.5-Coder-32B-Instruct
```

Only Render holds the Neon connection string and Cloudflare API token. The browser never talks to Neon or Cloudflare directly.

## Project structure

```text
├── backend/
│   ├── alembic/                  # 0001_initial migration
│   ├── alembic.ini
│   ├── app/
│   │   ├── api/dependencies.py   # auth and service dependencies
│   │   ├── api/routes/           # auth, repositories, chat, health, about
│   │   ├── core/config.py        # Settings
│   │   ├── database/             # models, engine, Alembic bootstrap
│   │   ├── rag/                  # loader, chunker, embeddings, hybrid, generator, context
│   │   ├── schemas/              # Pydantic request/response models
│   │   ├── services/             # auth, repository, GitHub clone, factory
│   │   └── main.py               # create_app()
│   ├── tests/                    # pytest/unittest suite
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/
│   ├── src/
│   │   ├── auth/AuthContext.jsx
│   │   ├── components/           # Layout, ProtectedRoute, SourceViewer, forms
│   │   ├── pages/                # Dashboard, Login, Register, Chat, Repositories, Profile, About
│   │   └── api.js
│   ├── public/_redirects
│   └── package.json
├── netlify.toml
├── render.yaml
├── .env.example
└── DEPLOYMENT.md
```

## Local development

### Backend

```bash
cd backend
uv sync
export GENERATOR_PROVIDER=workers_ai
export CLOUDFLARE_ACCOUNT_ID=...
export CLOUDFLARE_API_TOKEN=...
uv run uvicorn app.main:app --reload
```

Defaults use SQLite (`codebase_assistant.db`), in-memory vector store, synchronous indexing, and the offline hashing embedder. For local chat without Cloudflare credentials, set `GENERATOR_PROVIDER=local` and install local extras (`transformers`, `torch`, `accelerate`); those heavy packages are intentionally not default dependencies.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/health`, `/about`, `/repositories`, `/chat`, `/conversations`, and `/auth` to `http://127.0.0.1:8000`.

### Basic API flow

```bash
# Register and copy the returned token
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","name":"You","password":"password123"}'

TOKEN="paste-token-here"

curl -X POST http://127.0.0.1:8000/repositories \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"github_url":"https://github.com/owner/repo"}'

curl -X POST http://127.0.0.1:8000/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"repository_id":1,"question":"How does authentication work?"}'
```

## API endpoints

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Health check |
| `GET` | `/about` | Public | Project info |
| `POST` | `/auth/register` | Public | Create account; returns bearer token + user |
| `POST` | `/auth/login` | Public | Login; returns bearer token + user |
| `POST` | `/auth/logout` | Bearer | Revoke current token |
| `GET` | `/auth/me` | Bearer | Current profile |
| `PATCH` | `/auth/me` | Bearer | Update display name |
| `POST` | `/repositories` | Bearer | Index `github_url` (or `local_path` only when enabled) |
| `GET` | `/repositories` | Bearer | List the current user's repositories |
| `GET` | `/repositories/{id}` | Bearer | Get one owned repository |
| `DELETE` | `/repositories/{id}` | Bearer | Delete owned repository + chunks/conversations |
| `GET` | `/repositories/{id}/source?path=&start_line=&end_line=` | Bearer | Persisted source chunks overlapping a line range |
| `POST` | `/chat` | Bearer | Ask a question; returns answer, sources, conversation id |
| `GET` | `/repositories/{id}/conversations` | Bearer | List owned conversations for a repository |
| `GET` | `/conversations/{id}` | Bearer | Conversation with messages and sources |
| `GET` | `/conversations/{id}/messages` | Bearer | Messages for an owned conversation |
| `DELETE` | `/conversations/{id}` | Bearer | Delete owned conversation and messages |

Other users' resources return `404` to avoid revealing their existence. Protected routes return `401` without a valid bearer token.

## Tests and evaluation

```bash
cd backend
uv run pytest -q
uv run python -m scripts.evaluate_retrieval
```

Retrieval evaluation on the backend repository (9 questions, k=5):

| Mode | Recall@5 | MRR |
| --- | --- | --- |
| BM25 | 0.889 | 0.704 |
| Vector | 0.778 | 0.704 |
| Hybrid + rerank | 0.889 | 0.726 |

Browser E2E was also run locally against Chrome with a stand-in generator: register, logout/login, profile update, GitHub indexing, chat, refresh persistence, follow-up, clickable source viewer, multiple/delete conversations, user isolation, and mobile layout all passed. The stand-in generator substitutes only the remote Workers AI call; real Cloudflare inference requires credentials and was not tested here.

## Configuration

See [`.env.example`](./.env.example). Important production values:

| Variable | Production value |
| --- | --- |
| `DATABASE_URL` | Neon pooled PostgreSQL URL (`postgresql://...` is normalized to `postgresql+psycopg://`) |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account id |
| `CLOUDFLARE_API_TOKEN` | Backend-only token with Workers AI permission |
| `GENERATOR_PROVIDER` | `workers_ai` |
| `GENERATOR_MODEL` | `@cf/qwen/qwen2.5-coder-32b-instruct` (configurable) |
| `CORS_ORIGINS` | Netlify site origin, e.g. `https://your-site.netlify.app` |
| `ALLOW_LOCAL_REPOSITORIES` | `false` |
| `EMBEDDING_PROVIDER` | `hashing` |

## Free-tier limitations (verify current provider docs before launch)

- **Render Free:** 512 MB RAM / 0.1 CPU, sleeps after 15 minutes idle and takes about a minute to wake, ephemeral disk, 750 instance hours/month.
- **Neon Free:** 1 GB storage, 100 CU-hours/month, 5 GB network transfer/month, scales to zero after 5 minutes idle.
- **Cloudflare Workers AI Free:** 10,000 Neurons/day shared across usage, resets 00:00 UTC. Qwen2.5-Coder-32B context is 32,768 tokens. A typical RAG request of a few thousand input tokens + hundreds of output tokens costs roughly 150–250 Neurons, so expect only dozens of answers per day on the free allocation. Exceeding it fails until reset unless Workers Paid is enabled.
- **Netlify Free (credit-based accounts):** 300 credits/month hard limit; plans/credits vary by account age.

These limits make the stack suitable for a hackathon demo or low-traffic portfolio app, not an unlimited public service.

## Deployment

See [`DEPLOYMENT.md`](./DEPLOYMENT.md) for the step-by-step Neon, Render, Cloudflare, and Netlify setup.
