# Hugging Face Spaces (free Docker Space, no credit card)
# Builds the public GitHub repository and serves frontend + backend together.
FROM node:20-slim AS frontend-builder
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 https://github.com/mchati42/Codebase_Assistant.git /src
WORKDIR /src/frontend
RUN npm ci && npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 https://github.com/mchati42/Codebase_Assistant.git /src
WORKDIR /src/backend
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir .

COPY --from=frontend-builder /src/frontend/dist /app/frontend_dist

ENV FRONTEND_DIST=/app/frontend_dist
ENV PORT=7860
ENV GENERATOR_PROVIDER=openai_compatible
ENV OPENAI_COMPAT_BASE_URL=https://text.pollinations.ai/openai
ENV OPENAI_COMPAT_MODEL=openai-fast
ENV OPENAI_COMPAT_API_KEY=not-needed
ENV GENERATOR_MAX_TOKENS=300
ENV GENERATOR_TIMEOUT_SECONDS=60
ENV DEFAULT_TOP_K=3
ENV EMBEDDING_PROVIDER=hashing
ENV EMBEDDING_DIM=384
ENV ALLOW_LOCAL_REPOSITORIES=false
ENV USE_CELERY=false

EXPOSE 7860

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
