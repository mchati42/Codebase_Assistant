import React from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export default function AboutPage() {
  const { user } = useAuth();
  return (
    <div className="stack-lg narrow">
      <div className="page-heading">
        <div>
          <p className="eyebrow">About</p>
          <h1>How Codebase Assistant works</h1>
          <p className="muted">
            A lightweight retrieval-augmented generation (RAG) app for understanding public codebases.
          </p>
        </div>
      </div>

      <section className="card stack">
        <h2>RAG pipeline</h2>
        <ol className="steps">
          <li><strong>Index:</strong> the backend clones a public GitHub repository and loads supported source files.</li>
          <li><strong>Chunk:</strong> files are split into code chunks with relative path and exact line ranges.</li>
          <li><strong>Store:</strong> chunks and hashing embeddings are persisted in PostgreSQL (Neon).</li>
          <li><strong>Retrieve:</strong> for each question, BM25 lexical search and vector search are combined with reciprocal rank fusion and reranked.</li>
          <li><strong>Answer:</strong> the top chunks are sent as context to a hosted code model on Cloudflare Workers AI, with backend-only credentials.</li>
          <li><strong>Cite:</strong> source chips open a code viewer that reads persisted chunk content and highlights the cited lines.</li>
        </ol>
      </section>

      <section className="card stack">
        <h2>Architecture</h2>
        <ul className="plain-list">
          <li><strong>Frontend:</strong> React + Vite on Netlify, with protected routes and client-side routing.</li>
          <li><strong>Backend:</strong> FastAPI on Render, handling auth, ownership, RAG, and source retrieval.</li>
          <li><strong>Database:</strong> Neon PostgreSQL for users, repositories, chunks, embeddings, conversations, and messages.</li>
          <li><strong>LLM:</strong> Cloudflare Workers AI (default: Qwen2.5-Coder-32B-Instruct).</li>
        </ul>
      </section>

      <section className="card stack">
        <h2>Free-tier limitations</h2>
        <ul className="plain-list">
          <li>Render sleeps after inactivity, so the first request may take about a minute.</li>
          <li>The backend has 512 MB RAM, so repository size is limited and large repositories are rejected.</li>
          <li>Cloudflare Workers AI has a shared daily free quota. When it is exhausted, answers fail with a clear message until the quota resets.</li>
          <li>Only public GitHub repositories are supported; private repositories and local filesystem paths are intentionally disabled in production.</li>
        </ul>
      </section>

      {!user && (
        <div>
          <Link to="/login" className="btn btn-primary">Login to try it</Link>
        </div>
      )}
    </div>
  );
}
