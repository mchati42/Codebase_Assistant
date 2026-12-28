import React, { useCallback, useEffect, useMemo, useState } from "react";
import { createRepository, deleteRepository, listRepositories } from "../api";
import AddRepositoryForm from "../components/AddRepositoryForm";
import RepositoryList from "../components/RepositoryList";

export default function RepositoriesPage() {
  const [repositories, setRepositories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const refresh = useCallback(async () => {
    try {
      setRepositories(await listRepositories());
      return true;
    } catch (requestError) {
      setError(requestError.message);
      return false;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const hasActiveJobs = useMemo(
    () => repositories.some((repo) => repo.status === "pending" || repo.status === "indexing"),
    [repositories],
  );

  useEffect(() => {
    if (!hasActiveJobs) return undefined;
    const timer = setInterval(refresh, 2500);
    return () => clearInterval(timer);
  }, [hasActiveJobs, refresh]);

  async function handleCreated(payload) {
    const created = await createRepository(payload);
    await refresh();
    return created;
  }

  async function handleDelete(repo) {
    if (!window.confirm(`Remove "${repo.name}" and all of its indexed data and conversations?`)) {
      return;
    }
    setError("");
    setBusyId(repo.id);
    try {
      await deleteRepository(repo.id);
      await refresh();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="stack-lg">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Repositories</p>
          <h1>Manage indexed repositories</h1>
          <p className="muted">Each repository belongs only to your account.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <AddRepositoryForm onCreated={handleCreated} onError={setError} />

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Your repositories</h2>
            <p className="muted">
              {loading
                ? "Loading…"
                : `${repositories.length} ${repositories.length === 1 ? "repository" : "repositories"}`}
            </p>
          </div>
          <button type="button" className="btn btn-ghost btn-small" onClick={refresh} disabled={loading}>
            Refresh
          </button>
        </div>
        {loading ? (
          <p className="muted">Loading repositories…</p>
        ) : (
          <RepositoryList repositories={repositories} onDelete={handleDelete} busyId={busyId} />
        )}
      </section>
    </div>
  );
}
