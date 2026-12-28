import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { listRepositories } from "../api";
import { useAuth } from "../auth/AuthContext";

function formatDate(value) {
  if (!value) return "";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return "";
  }
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [repositories, setRepositories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setRepositories(await listRepositories());
      setError("");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const stats = useMemo(() => {
    const ready = repositories.filter((repo) => repo.status === "ready");
    return {
      total: repositories.length,
      ready: ready.length,
      chunks: ready.reduce((sum, repo) => sum + (repo.chunks_count || 0), 0),
      files: ready.reduce((sum, repo) => sum + (repo.files_count || 0), 0),
    };
  }, [repositories]);

  const recent = useMemo(() => [...repositories].reverse().slice(0, 6), [repositories]);

  return (
    <div className="stack-lg">
      <section className="hero card">
        <div>
          <p className="eyebrow">Dashboard</p>
          <h1>Welcome, {user?.name}</h1>
          <p className="muted">
            Index a public GitHub repository and ask questions with retrieval-augmented answers
            that cite the exact code used.
          </p>
        </div>
        <div className="hero-actions">
          <Link className="btn btn-primary" to="/repositories">Add a repository</Link>
          <Link className="btn btn-secondary" to="/chat">Open chat</Link>
        </div>
      </section>

      {error && <div className="alert alert-error">{error}</div>}

      <section className="stats-grid">
        <div className="card stat-card">
          <span className="stat-label">Repositories</span>
          <strong>{stats.total}</strong>
          <small>{stats.ready} ready to query</small>
        </div>
        <div className="card stat-card">
          <span className="stat-label">Indexed files</span>
          <strong>{stats.files}</strong>
          <small>Across ready repositories</small>
        </div>
        <div className="card stat-card">
          <span className="stat-label">Code chunks</span>
          <strong>{stats.chunks}</strong>
          <small>Stored with embeddings in PostgreSQL</small>
        </div>
        <div className="card stat-card">
          <span className="stat-label">Retrieval</span>
          <strong>Hybrid</strong>
          <small>BM25 + hashing vectors + reranking</small>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Recent repositories</h2>
            <p className="muted">Ask a ready repository or manage your index.</p>
          </div>
          <Link to="/repositories" className="btn btn-ghost btn-small">View all</Link>
        </div>
        {loading ? (
          <p className="muted">Loading repositories…</p>
        ) : recent.length === 0 ? (
          <div className="empty-state">
            <strong>No repositories yet</strong>
            <span>Add a public GitHub repository to start your first RAG conversation.</span>
            <Link to="/repositories" className="btn btn-primary btn-small">Add repository</Link>
          </div>
        ) : (
          <div className="repo-grid">
            {recent.map((repo) => (
              <article key={repo.id} className="repo-tile">
                <div className="row-between">
                  <strong className="repo-name" title={repo.name}>{repo.name}</strong>
                  <span className={`pill pill-${repo.status}`}>{repo.status}</span>
                </div>
                <p className="repo-source" title={repo.source}>{repo.source}</p>
                <p className="muted small">
                  {repo.files_count} files · {repo.chunks_count} chunks · {formatDate(repo.created_at)}
                </p>
                {repo.status === "ready" ? (
                  <Link className="btn btn-secondary btn-small" to={`/chat?repository=${repo.id}`}>
                    Ask questions
                  </Link>
                ) : (
                  <Link className="btn btn-ghost btn-small" to="/repositories">View status</Link>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="card note-card">
        <h2>Free-tier notes</h2>
        <p className="muted">
          The first request after 15 minutes of inactivity can take about a minute while Render
          wakes the backend. AI answers use a shared daily free quota, so if the quota is
          exhausted the app will show a clear error instead of a fake answer.
        </p>
      </section>
    </div>
  );
}
