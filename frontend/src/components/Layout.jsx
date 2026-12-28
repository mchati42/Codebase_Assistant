import React from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <Link to={user ? "/" : "/login"} className="brand">
          <span className="brand-mark">CA</span>
          <span>
            <strong>Codebase Assistant</strong>
            <small>Repository RAG with source citations</small>
          </span>
        </Link>
        <nav className="nav-links" aria-label="Main navigation">
          {user ? (
            <>
              <NavLink to="/" end>Dashboard</NavLink>
              <NavLink to="/chat">Chat</NavLink>
              <NavLink to="/repositories">Repositories</NavLink>
              <NavLink to="/about">About</NavLink>
              <NavLink to="/profile">Profile</NavLink>
              <button type="button" className="btn btn-ghost btn-small" onClick={handleLogout}>
                Logout
              </button>
            </>
          ) : (
            <>
              <NavLink to="/about">About</NavLink>
              <NavLink to="/login">Login</NavLink>
              <NavLink to="/register" className="btn btn-primary btn-small nav-cta">Register</NavLink>
            </>
          )}
        </nav>
      </header>
      <main className="page">
        <Outlet />
      </main>
      <footer className="footer">
        <span>Codebase Assistant</span>
        <span>Free-tier deployment: Render · Neon · Cloudflare Workers AI · Netlify</span>
      </footer>
    </div>
  );
}
