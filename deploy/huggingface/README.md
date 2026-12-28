---
title: Codebase Assistant
emoji: 🤖
colorFrom: purple
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Codebase Assistant

AI codebase assistant: register an account, index a public GitHub repository,
ask questions about its code, and open clickable source citations that
highlight the exact cited lines.

This Space builds the public repository
[`mchati42/Codebase_Assistant`](https://github.com/mchati42/Codebase_Assistant)
and serves the React frontend and FastAPI backend from one container.

## Required secret

Add this secret in **Settings → Variables and secrets**:

- `DATABASE_URL` — your Neon PostgreSQL pooled connection string
  (include `?sslmode=require`)

The free Pollinations LLM needs no API key.

## Local run

See the main repository README for the one-command local runner (`./run.sh`).
