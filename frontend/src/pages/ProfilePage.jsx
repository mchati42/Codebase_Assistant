import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export default function ProfilePage() {
  const { user, updateName, logout } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState(user?.name || "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function handleSave(event) {
    event.preventDefault();
    if (saving) return;
    setError("");
    setSuccess("");
    if (!name.trim()) {
      setError("Name must not be empty.");
      return;
    }
    setSaving(true);
    try {
      await updateName(name.trim());
      setSuccess("Profile updated.");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="stack-lg narrow">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Account</p>
          <h1>Your profile</h1>
          <p className="muted">Manage your display name and session.</p>
        </div>
      </div>

      <section className="card stack">
        <h2>Account details</h2>
        <dl className="details">
          <div>
            <dt>Email</dt>
            <dd>{user?.email}</dd>
          </div>
          <div>
            <dt>Member since</dt>
            <dd>{user?.created_at ? new Date(user.created_at).toLocaleString() : "—"}</dd>
          </div>
        </dl>
      </section>

      <section className="card stack">
        <h2>Display name</h2>
        {error && <div className="alert alert-error">{error}</div>}
        {success && <div className="alert alert-success">{success}</div>}
        <form className="form-row" onSubmit={handleSave}>
          <input
            aria-label="Display name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            disabled={saving}
          />
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving…" : "Save"}
          </button>
        </form>
      </section>

      <section className="card stack">
        <h2>Session</h2>
        <p className="muted">
          Logging out revokes the token stored on this browser. Your repositories and
          conversations stay saved in PostgreSQL.
        </p>
        <div>
          <button type="button" className="btn btn-danger" onClick={handleLogout}>Logout</button>
        </div>
      </section>
    </div>
  );
}
