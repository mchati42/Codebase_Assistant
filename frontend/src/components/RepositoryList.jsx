import React from "react";
import { Link } from "react-router-dom";

function formatDate(value) {
  if (!value) return "";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return "";
  }
}

export default function RepositoryList({ repositories, onDelete, busyId }) {
  if (repositories.length === 0) {
    return (
      <div className="empty-state">
        <strong>No repositories yet</strong>
        <span>Index a public GitHub repository above to start asking questions.</span>
      </div>
    );
  }

  return (
    <div className="repo-list">
      {repositories.map((repo) => {
        const busy = repo.status === "pending" || repo.status === "indexing";
        return (
          <article key={repo.id} className="repo-row">
            <div className="repo-row-main">
              <div className="row-between">
                <strong className="repo-name" title={repo.source}>{repo.name}</strong>
                <span className={`pill pill-${repo.status}`}>
                  {busy && <span className="spinner spinner-small" />}
                  {repo.status}
                </span>
              </div>
              <a className="repo-source" href={repo.source} target="_blank" rel="noreferrer">
                {repo.source}
              </a>
              <p className="muted small">
                {repo.files_count} files · {repo.chunks_count} chunks · added {formatDate(repo.created_at)}
              </p>
              {repo.error && <div className="alert alert-error small">{repo.error}</div>}
            </div>
            <div className="repo-row-actions">
              {repo.status === "ready" ? (
                <Link className="btn btn-secondary btn-small" to={`/chat?repository=${repo.id}`}>
                  Chat
                </Link>
              ) : (
                <button type="button" className="btn btn-secondary btn-small" disabled>
                  {busy ? "Indexing…" : "Unavailable"}
                </button>
              )}
              <button
                type="button"
                className="btn btn-danger btn-small"
                onClick={() => onDelete(repo)}
                disabled={busyId === repo.id}
              >
                {busyId === repo.id ? "Removing…" : "Remove"}
              </button>
            </div>
          </article>
        );
      })}
    </div>
  );
}
