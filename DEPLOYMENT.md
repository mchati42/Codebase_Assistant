# Deployment Guide — Netlify + Render + Neon + Cloudflare Workers AI

This repository includes:

- `render.yaml` — Render Blueprint for the FastAPI backend in `backend/`.
- `netlify.toml` — Netlify build/SPA redirect config (`base=frontend`, `publish=dist`).
- `frontend/public/_redirects` — SPA fallback for React Router.
- `backend/alembic/` — initial migration; the app also runs/stamps migrations on startup.

## 1. Create Neon PostgreSQL

1. Create a Neon project and database.
2. Copy the **pooled** connection string.
3. Keep `sslmode=require` in the URL. The backend automatically changes `postgresql://` to `postgresql+psycopg://`.
4. Run migrations locally against Neon if desired:

```bash
cd backend
DATABASE_URL='postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require' uv run alembic upgrade head
```

The Render start command also runs `alembic upgrade head`.

## 2. (Optional) Choose an answer generator
By default `render.yaml` uses Pollinations (free, no API key needed):
`https://text.pollinations.ai/openai`, model `openai-fast`.
For better reliability after the hackathon, switch to one of these:

- **Google Gemini (free):** key from https://aistudio.google.com/apikey →
  `GENERATOR_PROVIDER=gemini`,
  `OPENAI_COMPAT_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions`,
  `OPENAI_COMPAT_MODEL=gemini-2.5-flash`, `OPENAI_COMPAT_API_KEY=<key>`.
- **Cloudflare Workers AI (free):** `GENERATOR_PROVIDER=workers_ai`,
  `CLOUDFLARE_ACCOUNT_ID=<id>`, `CLOUDFLARE_API_TOKEN=<token>`,
  `GENERATOR_MODEL=@cf/qwen/qwen2.5-coder-32b-instruct`.
- **Groq (free, fast):** `GENERATOR_PROVIDER=groq`, `GROQ_API_KEY=<key>`.

Do not put any API key in Netlify or frontend environment variables.
If you change generator settings on Render you must redeploy/restart the service.

## 3. Deploy the backend on Render

Option A — Blueprint:

1. Push the repository to GitHub.
2. In Render, choose **New → Blueprint** and select the repository. `render.yaml` creates the free Python web service.
3. Fill the `sync: false` secrets: `DATABASE_URL` and `CORS_ORIGINS` (use a temporary value such as `https://placeholder.netlify.app`, then replace with the real Netlify URL in step 5). No API key is needed with the default Pollinations config.

Option B — Manual web service:

- Root directory: `backend`
- Runtime: Python 3.12
- Build command: `pip install --upgrade pip && pip install .`
- Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`
- Plan: Free

Environment variables:

```text
PYTHON_VERSION=3.12.8
DATABASE_URL=<Neon pooled URL with sslmode=require>
CORS_ORIGINS=https://<your-netlify-site>.netlify.app
GENERATOR_PROVIDER=openai_compatible
OPENAI_COMPAT_BASE_URL=https://text.pollinations.ai/openai
OPENAI_COMPAT_MODEL=openai-fast
OPENAI_COMPAT_API_KEY=not-needed
GENERATOR_MAX_TOKENS=300
GENERATOR_TIMEOUT_SECONDS=60
DEFAULT_TOP_K=3
EMBEDDING_PROVIDER=hashing
EMBEDDING_DIM=384
ALLOW_LOCAL_REPOSITORIES=false
USE_CELERY=false
```

Verify:

```bash
curl https://<render-service>.onrender.com/health
# {"status":"Ok"}
```

## 4. Deploy the frontend on Netlify

1. In Netlify, **Add new site → Import an existing project** and select the repository.
2. Netlify reads `netlify.toml`; if asked manually use base `frontend`, build `npm run build`, publish `frontend/dist` (or `dist` relative to the base).
3. Add environment variable:
   - `VITE_API_URL=https://<render-service>.onrender.com`
4. Deploy. SPA routes such as `/login`, `/chat`, `/repositories`, and `/profile` are redirected to `/index.html`.

## 5. Finish CORS

Set Render's `CORS_ORIGINS` to the final Netlify origin (comma-separated if you also use a custom domain), for example:

```text
https://your-site.netlify.app,https://your-custom-domain.example
```

Redeploy/restart Render after changing environment variables.

## 6. Post-deployment verification checklist

Run these against the public URLs with your local computer shut down:

- [ ] Open `/login`, register, refresh, logout, login again.
- [ ] Add a small public GitHub repository and wait for `ready`.
- [ ] Ask a question; verify an explanatory answer with `[1]` citations.
- [ ] Click a source chip; verify the viewer shows the repository, file, line range, and highlighted lines.
- [ ] Send a second message in the same conversation; refresh and confirm both exchanges remain.
- [ ] Create another conversation; reopen and continue the first; delete one.
- [ ] Register a second user; confirm they see no repositories/conversations from the first user and get 404/empty responses.
- [ ] Wait for Render idle sleep, wake it, and confirm saved data still loads.
- [ ] Confirm no Cloudflare token or Neon URL appears in browser network responses or the frontend bundle.
- [ ] Trigger or wait for quota/rate-limit errors and verify the UI shows a clear message.

## Free-tier cautions

- Alembic/startup migration runs automatically; no manual schema SQL is needed.
- Render has an ephemeral disk: clones are temporary, but source chunks/content are stored in Neon and source viewing uses Neon data.
- Indexing is synchronous inside `POST /repositories`. Guardrails cap files (1,000), chunks (3,000), total source bytes (~25 MB), and per-file size (1 MB). Adjust only with awareness of Render's 512 MB RAM and request duration.
- Workers AI free daily Neurons are shared and limited; Qwen2.5-Coder-32B can consume the free allowance in dozens of answers depending on context length. If the quota is too small, change `GENERATOR_MODEL` to a cheaper Workers AI code/general model.
- Netlify free credits may pause the site when exhausted.

## Alternative — Hugging Face Spaces (free, no credit card)

If Render asks for a card, you can host the whole app (frontend + backend) in
one free Hugging Face Docker Space:

1. Create a free account at https://huggingface.co
2. Create a **New Space** → **Docker** → Public → Hardware **CPU basic (free)**
3. In the new Space: **Files → Add file → Upload files** and upload the two
   files from this repository's `deploy/huggingface/` folder:
   - `README.md`
   - `Dockerfile`
4. In the Space: **Settings → Variables and secrets** → add secret
   `DATABASE_URL` = your Neon pooled connection string (`...?sslmode=require`)
5. The Space builds automatically (image build clones this public GitHub repo,
   builds the React frontend, and serves frontend + FastAPI backend together).
6. Open your Space URL: `https://<username>-<space-name>.hf.space`

The free Pollinations LLM needs no API key. To update the deployed app after a
GitHub push, use **Settings → Factory rebuild** (or restart) on the Space.
