# Codebase Assistant

A multi-page codebase RAG app: register an account, index a public GitHub repository, ask questions about its code, and open clickable source citations that highlight the exact cited lines.

The free production deployment target (no credit card required) is **Netlify** (React + Vite) → **FastAPI Cloud** (FastAPI) → **Neon PostgreSQL** + a fast free LLM API (Pollinations by default; Gemini/Cloudflare/Groq optional). See [`DEPLOYMENT.md`](./DEPLOYMENT.md) for click-by-click steps.

## Quick start — run locally in one command

### Requirements
- Git
- `uv` (recommended) **or** Python 3.10+ with `venv`
- Node.js 20+ and `npm`
- Internet connection (for dependencies and the free LLM API)

### Run
```bash
git clone https://github.com/mchati42/Codebase_Assistant.git
cd Codebase_Assistant
./run.sh
```

Then open **http://localhost:5173** in your browser:
1. Click **Register** and create an account.
2. Add a repository: a public GitHub URL (or a local path while `ALLOW_LOCAL_REPOSITORIES=true`).
3. Wait until status is **ready**, then open **Chat** and ask a question.
4. Click a source chip to view and highlight the cited code lines.

`./run.sh` automatically:
- creates `backend/.env` from `.env.example` if missing (no API key needed — defaults to the free Pollinations LLM)
- installs backend and frontend dependencies if missing
- starts the backend on **http://localhost:8000** (API docs at `/docs`)
- starts the frontend on **http://localhost:5173**
- stops both servers cleanly when you press **Ctrl+C**

Local data uses SQLite (`backend/codebase_assistant.db`) and an in-memory vector store — no PostgreSQL, Redis, Qdrant, or Docker needed for local development.

### Manual start (alternative)
```bash
# Terminal 1 — backend
cd backend
uv sync
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```

For a fast local answer engine, `backend/.env` defaults to Pollinations (`GENERATOR_PROVIDER=openai_compatible`, `https://text.pollinations.ai/openai`, model `openai-fast`). You can switch to Gemini, Cloudflare Workers AI, Groq, GitHub Models, or the slow local Qwen model — see `.env.example` and `DEPLOYMENT.md`. Run backend tests with `cd backend && .venv/bin/python -m pytest -q`.

## Features

- Real account system: register, login, logout, profile update, hashed passwords (`scrypt`), revocable bearer tokens.
- Per-user ownership checks for repositories, conversations, messages, and source code.
- Persistent PostgreSQL storage for users, repositories, chunks, embeddings, conversations, messages, and cited source ranges.
- Multi-page responsive UI: Dashboard, Login, Register, Chat, Repositories, Profile, About.
- Chat history loaded from the backend on refresh, multiple conversations per repository, continue/delete conversations, duplicate-send protection.
- Clickable source chips showing repository, file path, and line range; code viewer reads persisted chunk content (no reliance on ephemeral clone folders) and highlights the referenced lines.
- Existing RAG pipeline preserved: language-aware loader/chunker, hashing embeddings, BM25 + vector search, RRF, reranking, prompt construction. Recent conversation history is added to follow-up prompts.
- Hosted answer generation via any OpenAI-compatible LLM endpoint: free Pollinations by default, with optional Gemini, Cloudflare Workers AI, Groq, GitHub Models, OpenRouter, or slow local Qwen. Includes configurable model, timeout, rate-limit, and quota errors.
- Guardrails for free-tier limits: allowed file/chunk/byte limits, configured model max output tokens, question length limit, `local_path` disabled in production.
- Alembic migrations, with automatic adoption of an existing pre-Alembic SQLite database.

## Architecture

```text
Browser (Netlify React app)
        │ HTTPS + Authorization: Bearer <app token>
        ▼
FastAPI on FastAPI Cloud (free Hobby plan)
  ├── auth + ownership + guardrails
  ├── RAG retrieval (BM25 + hashing vectors + rerank)
  ├── persisted source API
  ├──► Neon PostgreSQL (SQLAlchemy + psycopg + Alembic)
  └──► LLM API (Pollinations by default; Cloudflare/Gemini/Groq optional)
```

Only the backend holds secrets and talks to the database and LLM API. The browser never talks to them directly.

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
├── render.yaml                 # optional Render alternative (may require a card)
├── .env.example
└── DEPLOYMENT.md
```

## Local development (details)

### Backend

```bash
cd backend
uv sync
.venv/bin/uvicorn app.main:app --reload
```

Defaults use SQLite (`codebase_assistant.db`), in-memory vector store, synchronous indexing, offline hashing embeddings, and the free Pollinations LLM (no API key). To use another provider, edit `backend/.env` (see `.env.example`) — options include Gemini, Cloudflare Workers AI, Groq, GitHub Models, OpenRouter, or local Qwen (requires installing the optional `local` extras: `uv sync --extra local`).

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

Browser E2E was also run locally against Chrome with a stand-in generator: register, logout/login, profile update, GitHub indexing, chat, refresh persistence, follow-up, clickable source viewer, multiple/delete conversations, user isolation, and mobile layout all passed. The stand-in generator substitutes only the remote LLM HTTP call, so no API key was needed for the E2E run.

## Configuration

See [`.env.example`](./.env.example). Important production values:

| Variable | Production value |
| --- | --- |
| `DATABASE_URL` | Neon pooled PostgreSQL URL (`postgresql://...` is normalized to `postgresql+psycopg://`) |
| `GENERATOR_PROVIDER` | `openai_compatible` (Pollinations free default) or `gemini`, `groq`, `workers_ai` |
| `OPENAI_COMPAT_BASE_URL` | `https://text.pollinations.ai/openai` (or `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` for Gemini) |
| `OPENAI_COMPAT_MODEL` | `openai-fast` (or e.g. `gemini-2.5-flash`) |
| `OPENAI_COMPAT_API_KEY` | `not-needed` for Pollinations; Gemini/Groq key otherwise |
| `CLOUDFLARE_ACCOUNT_ID` / `CLOUDFLARE_API_TOKEN` | only if `GENERATOR_PROVIDER=workers_ai` |
| `CORS_ORIGINS` | Netlify site origin, e.g. `https://your-site.netlify.app` |
| `ALLOW_LOCAL_REPOSITORIES` | `false` |
| `EMBEDDING_PROVIDER` | `hashing` |

## Free-tier limitations (verify current provider docs before launch)

- **FastAPI Cloud Hobby (free, no card):** 0.1 CPU / 500 MiB Nano instances, 180 replica-hours/month, 5 GB outbound data/month, 500 build minutes/month, scales to zero when idle (first request may take a few seconds to wake).
- **Neon Free (no card):** 1 GB storage, 100 CU-hours/month, 5 GB network transfer/month, scales to zero after 5 minutes idle.
- **Netlify Free (credit-based accounts):** monthly free credit allowance; plans/credits vary by account age.
- **Pollinations (free, no key):** anonymous tier, no SLA, possible rate limits under heavy concurrent use. Switch to Gemini, Groq, or Cloudflare Workers AI for better reliability.

These limits make the stack suitable for a hackathon demo or low-traffic portfolio app, not an unlimited public service.

## Deployment

See [`DEPLOYMENT.md`](./DEPLOYMENT.md) for the click-by-click free setup: Neon database → FastAPI Cloud backend (root directory `backend`) → Netlify frontend (`VITE_API_URL`) → CORS update. No credit card or terminal commands are required.
