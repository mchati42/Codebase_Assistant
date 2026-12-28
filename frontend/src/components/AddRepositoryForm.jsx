import React, { useState } from "react";

export default function AddRepositoryForm({ onCreated, onError }) {
  const [githubUrl, setGithubUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    if (submitting) return;
    onError("");

    const url = githubUrl.trim();
    if (!url) {
      onError("Enter a public GitHub repository URL.");
      return;
    }
    if (!/^https?:\/\/(www\.)?github\.com\/[^/\s]+\/[^/\s]+\/?$/i.test(url)) {
      onError("Use a GitHub URL like https://github.com/owner/repository");
      return;
    }

    setSubmitting(true);
    try {
      const repository = await onCreated({ github_url: url });
      setGithubUrl("");
      return repository;
    } catch (error) {
      onError(error.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="card stack" onSubmit={handleSubmit}>
      <div>
        <h2>Add a public GitHub repository</h2>
        <p className="muted">
          The backend clones and indexes the repository into PostgreSQL. Keep this tab open
          while indexing runs — larger small/medium repositories can take a little while.
        </p>
      </div>
      <div className="form-row">
        <input
          aria-label="GitHub repository URL"
          placeholder="https://github.com/owner/repository"
          value={githubUrl}
          onChange={(event) => setGithubUrl(event.target.value)}
          disabled={submitting}
        />
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Indexing…" : "Index repository"}
        </button>
      </div>
      <p className="muted small">
        Limits protect the free-tier services: up to 1,000 source files, 3,000 chunks and about
        25 MB of source. Files over 1 MB are skipped.
      </p>
    </form>
  );
}
