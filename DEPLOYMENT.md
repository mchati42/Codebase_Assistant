# Deployment Guide — Free, no credit card (FastAPI Cloud + Netlify + Neon)

This is the recommended free hosting stack. None of these three services
requires a credit card:

- **Neon** — free PostgreSQL database (no card, permanent Free plan)
- **FastAPI Cloud** — free Hobby plan for the FastAPI backend (no card, auto-deploy from GitHub)
- **Netlify** — free static hosting for the React frontend (no card, auto-deploy from GitHub)

The default answer generator is **Pollinations** (free, no API key needed):
`https://text.pollinations.ai/openai`, model `openai-fast`.

No terminal commands are required for this guide.

## 1. Create the free database on Neon

1. Open https://console.neon.tech/signup and sign up (GitHub login works).
2. Create a project (any name and region).
3. On the project dashboard, copy the **Pooled** connection string.
   It looks like:
   `postgresql://USER:PASSWORD@HOST-pooler.REGION.aws.neon.tech/neondb?sslmode=require`
4. Make sure it ends with `?sslmode=require`.
   **Do not paste this connection string in chat.**

The backend automatically changes `postgresql://` to `postgresql+psycopg://`
and runs Alembic migrations on startup, so no manual migration command is needed.

## 2. Deploy the backend on FastAPI Cloud

1. Open https://dashboard.fastapicloud.com/signup and sign up.
   Choose the **Hobby** plan ($0/month, no credit card required).
2. In your team, click **Create App**.
   **GitHub Repository** is selected by default.
3. When prompted, connect your GitHub account and install the FastAPI Cloud
   GitHub App for the repository `mchati42/Codebase_Assistant`.
4. Select the repository `mchati42/Codebase_Assistant`.
5. Set:
   - **App name:** `codebase-assistant-api` (or any name you like)
   - **Root Directory:** `backend` (important — the FastAPI project is in `backend/`)
6. Add these environment variables:
   - `DATABASE_URL` — your Neon pooled connection string (mark it as **Secret**)
   - `CORS_ORIGINS` — `*` for now (you will tighten it in step 4)
   - `ALLOW_LOCAL_REPOSITORIES` — `false`
7. Click **Create App**.
8. If no deployment starts automatically, open the app → **Deployments** →
   click **Deploy latest commit**.
9. Wait until the deployment status is **Ready**.
   Your backend URL is shown in the dashboard, like:
   `https://codebase-assistant-api.fastapicloud.dev`
10. Open `https://<your-app>.fastapicloud.dev/health` in a browser.
    It should show `{"status":"Ok"}`.
    The first request after the app has been idle may take a few seconds
    because the free plan scales to zero when unused.

The app runs database migrations automatically on startup. No API key is
needed because the free Pollinations LLM is the built-in default.

### If you forgot to set Root Directory during creation

Go to the app → **Settings** → **Build & Deploy** → **Root Directory** →
**Edit** → enter `backend` → **Save Changes**, then redeploy from the
**Deployments** page.

## 3. Deploy the frontend on Netlify

1. Open https://app.netlify.com/signup and sign up (GitHub login works).
2. Click **Add new site → Import an existing project**.
3. Choose **GitHub** and select `mchati42/Codebase_Assistant`.
4. Netlify reads `netlify.toml` automatically. If it asks manually:
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `dist` (relative to the base directory)
5. Add an environment variable before deploying:
   - **Key:** `VITE_API_URL`
   - **Value:** `https://<your-app>.fastapicloud.dev` (from step 2)
6. Click **Deploy site** and wait for the build to finish.
7. Copy your public site URL, like `https://your-site.netlify.app`.

`frontend/public/_redirects` and `netlify.toml` ensure React Router paths
such as `/login`, `/chat`, `/repositories`, and `/profile` work on refresh.

## 4. Finish CORS on FastAPI Cloud

1. Open your app in the FastAPI Cloud dashboard.
2. Go to **Environment Variables**.
3. Edit `CORS_ORIGINS` and replace `*` with your Netlify origin, for example:
   `https://your-site.netlify.app`
   (comma-separate extra origins if you also use a custom domain).
4. Click **Save and Redeploy** and wait until the deployment is ready.

## 5. Optional: switch the answer generator

The default Pollinations config is free and needs no key. If you want better
reliability after the hackathon, change these environment variables on
FastAPI Cloud and click **Save and Redeploy**:

- **Google Gemini (free tier):** get a key at https://aistudio.google.com/apikey →
  `GENERATOR_PROVIDER=gemini`,
  `OPENAI_COMPAT_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions`,
  `OPENAI_COMPAT_MODEL=gemini-2.5-flash`,
  `OPENAI_COMPAT_API_KEY=<key>` (mark as Secret).
- **Groq (free, fast):** `GENERATOR_PROVIDER=groq`,
  `GROQ_API_KEY=<key>` (mark as Secret).
- **Cloudflare Workers AI (free):** `GENERATOR_PROVIDER=workers_ai`,
  `CLOUDFLARE_ACCOUNT_ID=<id>`,
  `CLOUDFLARE_API_TOKEN=<token>` (mark as Secret),
  `GENERATOR_MODEL=@cf/qwen/qwen2.5-coder-32b-instruct`.

Do not put any API key in Netlify or in frontend environment variables.

## 6. Post-deployment verification checklist

Run these against the public URLs with your own computer shut down:

- [ ] Open the Netlify site, register, refresh, logout, and login again.
- [ ] Add a small public GitHub repository and wait for status `ready`.
- [ ] Ask a question; verify a concise answer with `[1]` citations.
- [ ] Ask an unrelated question; verify `Not enough information.` with no sources.
- [ ] Click a source chip; verify the viewer shows the repository, file, line
      range, and highlighted lines.
- [ ] Send a second message in the same conversation; refresh and confirm both
      exchanges remain.
- [ ] Create another conversation; reopen and continue the first; delete one.
- [ ] Register a second user; confirm they cannot see the first user's data.
- [ ] Wait for the FastAPI Cloud app to scale to zero, wake it, and confirm
      saved data still loads.
- [ ] Confirm no API keys or Neon URL appear in browser network responses or
      the frontend bundle.

## Free-tier cautions

- **FastAPI Cloud Hobby ($0, no card):** 3 apps, 180 Nano replica-hours per
  month, 5 GB outbound data, 500 build minutes, and scale-to-zero when idle.
  A cold start can add a few seconds to the first request.
- **Neon Free (no card):** 1 GB storage per project, 100 CU-hours per month;
  compute suspends after 5 minutes of inactivity and wakes on the next query.
  Free projects are not deleted for inactivity.
- **Netlify Free (no card):** has a monthly free credit allowance; if it is
  exhausted, the site may pause until the next cycle.
- **Pollinations (free, no key):** anonymous tier with no SLA and possible
  rate limits if many judges test at the same time. Add a Gemini key if needed.
- Repository indexing is synchronous inside `POST /repositories` (no
  background worker on the free `Nano` instance). Guardrails cap files
  (1,000), chunks (3,000), total source bytes (~25 MB), and per-file size (1 MB).
- The backend downloads a GitHub zip archive with Python instead of running
  `git clone`, so it works in minimal containers without the `git` binary.
- Source chunks and code are persisted in Neon, so the clickable source viewer
  works even when the backend container is replaced.

## Alternative: Render (may ask for a credit card)

`render.yaml` in the repository root is a Render Blueprint for the same
backend. Some Render accounts require a card for identity verification even on
the free plan, so use FastAPI Cloud if Render asks for card details.

Render Blueprint steps: **New → Blueprint** → select the repository → set
`DATABASE_URL` and `CORS_ORIGINS` → deploy. Manual settings: root directory
`backend`, Python 3.12, build `pip install --upgrade pip && pip install .`,
start `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`,
health check `/health`.

Hugging Face Docker Spaces are no longer free (they require a paid plan);
their free Static Spaces only host static files and cannot run the FastAPI
backend.
