import React, { useEffect, useState } from "react";
import { getRepositorySource } from "../api";

export default function SourceViewer({ source, onClose }) {
  const [state, setState] = useState({ loading: true, error: "", data: null });

  useEffect(() => {
    if (!source) return undefined;
    const onKeyDown = (event) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [source, onClose]);

  useEffect(() => {
    if (!source) return undefined;
    let active = true;
    setState({ loading: true, error: "", data: null });
    getRepositorySource(source.repositoryId, {
      path: source.path,
      startLine: source.start_line,
      endLine: source.end_line,
    })
      .then((data) => {
        if (active) setState({ loading: false, error: "", data });
      })
      .catch((error) => {
        if (active) setState({ loading: false, error: error.message, data: null });
      });
    return () => {
      active = false;
    };
  }, [source]);

  if (!source) return null;

  const data = state.data;

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section
        className="modal source-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Source code viewer"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="source-modal-header">
          <div>
            <p className="eyebrow">Source</p>
            <h2>{source.repoName} · {source.path}</h2>
            <p className="muted small">
              Lines {source.start_line}–{source.end_line}
              {data?.language ? ` · ${data.language}` : ""}
            </p>
          </div>
          <button type="button" className="btn btn-ghost btn-small" onClick={onClose}>
            Close
          </button>
        </header>

        <div className="source-modal-body">
          {state.loading && (
            <div className="page-loading">
              <span className="spinner" /> Loading saved source…
            </div>
          )}
          {state.error && <div className="alert alert-error">{state.error}</div>}
          {data && (
            <div className="code-view" tabIndex={0}>
              {data.chunks.map((chunk, chunkIndex) => {
                const lines = chunk.text.split(/\r?\n/);
                return (
                  <div key={`${chunk.start_line}-${chunkIndex}`} className="code-chunk">
                    {lines.map((line, index) => {
                      const lineNumber = chunk.start_line + index;
                      const highlighted =
                        lineNumber >= source.start_line && lineNumber <= source.end_line;
                      return (
                        <div
                          key={lineNumber}
                          className={`code-line ${highlighted ? "code-line-highlighted" : ""}`}
                        >
                          <span className="line-number">{lineNumber}</span>
                          <code>{line || " "}</code>
                        </div>
                      );
                    })}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
