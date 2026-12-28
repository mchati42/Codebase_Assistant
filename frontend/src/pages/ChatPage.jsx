import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  askQuestion,
  deleteConversation,
  getConversation,
  listConversations,
  listRepositories,
} from "../api";
import SourceViewer from "../components/SourceViewer";

function conversationTitle(conversation) {
  const firstUser = conversation.messages?.find((message) => message.role === "user");
  if (!firstUser) return `Conversation #${conversation.id}`;
  const text = firstUser.content.trim();
  return text.length > 58 ? `${text.slice(0, 58)}…` : text;
}

function formatTime(value) {
  if (!value) return "";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return "";
  }
}

export default function ChatPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const repositoryParam = Number(searchParams.get("repository")) || null;
  const conversationParam = Number(searchParams.get("conversation")) || null;

  const [repositories, setRepositories] = useState([]);
  const [reposLoading, setReposLoading] = useState(true);
  const [selectedRepositoryId, setSelectedRepositoryId] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [conversationsLoading, setConversationsLoading] = useState(false);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [conversationLoading, setConversationLoading] = useState(false);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [viewerSource, setViewerSource] = useState(null);
  const sendingRef = useRef(false);
  const chatMessagesRef = useRef(null);

  useEffect(() => {
    let active = true;
    listRepositories()
      .then((data) => {
        if (active) setRepositories(data);
      })
      .catch((requestError) => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setReposLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Keep the selected repository in sync with the URL so refresh restores it.
  useEffect(() => {
    if (reposLoading) return;
    const fromUrl = repositories.find((repo) => repo.id === repositoryParam);
    if (fromUrl) {
      setSelectedRepositoryId(fromUrl.id);
      return;
    }
    const fallback = repositories.find((repo) => repo.status === "ready");
    if (fallback) {
      setSelectedRepositoryId(fallback.id);
      setSearchParams({ repository: String(fallback.id) }, { replace: true });
    } else {
      setSelectedRepositoryId(null);
      if (repositoryParam) setSearchParams({}, { replace: true });
    }
  }, [reposLoading, repositories, repositoryParam, setSearchParams]);

  const loadConversations = useCallback(async (repositoryId) => {
    if (!repositoryId) {
      setConversations([]);
      return;
    }
    setConversationsLoading(true);
    try {
      const data = await listConversations(repositoryId);
      setConversations([...data].reverse());
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setConversationsLoading(false);
    }
  }, []);

  useEffect(() => {
    setConversations([]);
    setError("");
    loadConversations(selectedRepositoryId);
  }, [selectedRepositoryId, loadConversations]);

  // Load the selected conversation from the backend. Refresh-safe.
  useEffect(() => {
    if (!selectedRepositoryId) {
      setActiveConversationId(null);
      setMessages([]);
      setConversationLoading(false);
      return undefined;
    }
    if (!conversationParam) {
      setActiveConversationId(null);
      setMessages([]);
      setConversationLoading(false);
      return undefined;
    }

    let active = true;
    setActiveConversationId(conversationParam);
    setMessages([]);
    setConversationLoading(true);
    setError("");
    getConversation(conversationParam)
      .then((conversation) => {
        if (!active) return;
        if (conversation.repository_id !== selectedRepositoryId) {
          setError("This conversation belongs to a different repository.");
          setMessages([]);
        } else {
          setMessages(conversation.messages || []);
        }
      })
      .catch((requestError) => {
        if (!active) return;
        setMessages([]);
        setError(requestError.message);
      })
      .finally(() => {
        if (active) setConversationLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedRepositoryId, conversationParam]);

  useEffect(() => {
    const element = chatMessagesRef.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [messages, conversationLoading]);

  const selectedRepository = useMemo(
    () => repositories.find((repo) => repo.id === selectedRepositoryId) || null,
    [repositories, selectedRepositoryId],
  );

  const canChat = selectedRepository?.status === "ready";

  function selectRepository(repositoryId) {
    if (sendingRef.current) return;
    setQuestion("");
    setError("");
    setSearchParams({ repository: String(repositoryId) });
  }

  function selectConversation(conversationId) {
    if (sendingRef.current) return;
    setError("");
    setSearchParams({
      repository: String(selectedRepositoryId),
      conversation: String(conversationId),
    });
  }

  function startNewChat() {
    if (sendingRef.current) return;
    setError("");
    setSearchParams({ repository: String(selectedRepositoryId) });
  }

  async function handleDeleteConversation(event, conversationId) {
    event.stopPropagation();
    if (sendingRef.current) return;
    if (!window.confirm("Delete this conversation and all of its messages?")) return;
    setError("");
    try {
      await deleteConversation(conversationId);
      await loadConversations(selectedRepositoryId);
      if (activeConversationId === conversationId) {
        setSearchParams({ repository: String(selectedRepositoryId) });
      }
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!canChat || sendingRef.current) return;

    const trimmed = question.trim();
    if (!trimmed) {
      setError("Type a question first.");
      return;
    }

    setError("");
    sendingRef.current = true;
    setSending(true);
    const optimisticId = `temp-${Date.now()}`;
    setMessages((current) => [
      ...current,
      { id: optimisticId, role: "user", content: trimmed, sources: null },
    ]);
    setQuestion("");

    try {
      const response = await askQuestion({
        repository_id: selectedRepository.id,
        question: trimmed,
        conversation_id: activeConversationId || undefined,
      });
      setMessages((current) => [
        ...current,
        {
          id: `temp-answer-${Date.now()}`,
          role: "assistant",
          content: response.answer,
          sources: response.sources || [],
        },
      ]);
      if (!activeConversationId) {
        setActiveConversationId(response.conversation_id);
        setSearchParams({
          repository: String(selectedRepository.id),
          conversation: String(response.conversation_id),
        });
      }
      await loadConversations(selectedRepository.id);
    } catch (requestError) {
      setMessages((current) => current.filter((message) => message.id !== optimisticId));
      setQuestion(trimmed);
      setError(requestError.message);
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  }

  function openSource(source) {
    if (!selectedRepository) return;
    setViewerSource({
      repositoryId: selectedRepository.id,
      repoName: selectedRepository.name,
      path: source.path,
      start_line: source.start_line,
      end_line: source.end_line,
    });
  }

  if (reposLoading) {
    return (
      <div className="page-loading">
        <span className="spinner" /> Loading repositories…
      </div>
    );
  }

  return (
    <div className="stack-lg">
      <div className="page-heading chat-heading">
        <div>
          <p className="eyebrow">Chat</p>
          <h1>Ask your codebase</h1>
          <p className="muted">
            Conversations and messages are saved in PostgreSQL and restored when you return.
          </p>
        </div>
        {repositories.length > 0 && (
          <label className="inline-field">
            <span>Repository</span>
            <select
              value={selectedRepositoryId || ""}
              onChange={(event) => selectRepository(Number(event.target.value))}
              disabled={sending}
            >
              {selectedRepositoryId === null && <option value="">Select a repository</option>}
              {repositories.map((repo) => (
                <option key={repo.id} value={repo.id}>
                  {repo.name} ({repo.status})
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {repositories.length === 0 ? (
        <div className="card empty-state">
          <strong>No repositories available</strong>
          <span>Add and index a public GitHub repository before starting a chat.</span>
          <Link to="/repositories" className="btn btn-primary btn-small">Go to repositories</Link>
        </div>
      ) : (
        <div className="chat-layout">
          <aside className="card conversation-panel">
            <div className="row-between">
              <div>
                <h2>Conversations</h2>
                <p className="muted small">{selectedRepository?.name || "No repository selected"}</p>
              </div>
              <button
                type="button"
                className="btn btn-primary btn-small"
                onClick={startNewChat}
                disabled={!canChat || sending}
              >
                New chat
              </button>
            </div>

            {selectedRepository && !canChat && (
              <div className="alert alert-info small">
                This repository is {selectedRepository.status}. Chat is available once indexing is ready.
              </div>
            )}

            <div className="conversation-list">
              {conversationsLoading ? (
                <p className="muted small">Loading conversations…</p>
              ) : conversations.length === 0 ? (
                <p className="muted small">No saved conversations for this repository yet.</p>
              ) : (
                conversations.map((conversation) => {
                  const isActive = conversation.id === activeConversationId;
                  const messageCount = conversation.messages?.length || 0;
                  return (
                    <div
                      key={conversation.id}
                      className={`conversation-item ${isActive ? "active" : ""}`}
                    >
                      <button
                        type="button"
                        className="conversation-open"
                        onClick={() => selectConversation(conversation.id)}
                        disabled={sending}
                      >
                        <span className="conversation-title">{conversationTitle(conversation)}</span>
                        <span className="conversation-meta">
                          {messageCount} messages · {formatTime(conversation.created_at)}
                        </span>
                      </button>
                      <button
                        type="button"
                        className="icon-btn"
                        title="Delete conversation"
                        aria-label="Delete conversation"
                        onClick={(event) => handleDeleteConversation(event, conversation.id)}
                        disabled={sending}
                      >
                        ✕
                      </button>
                    </div>
                  );
                })
              )}
            </div>
          </aside>

          <section className="card chat-card">
            <div className="card-header chat-title-row">
              <div>
                <h2>{activeConversationId ? "Conversation" : "New conversation"}</h2>
                <p className="muted small">
                  {selectedRepository
                    ? `${selectedRepository.name} · hybrid RAG over ${selectedRepository.chunks_count} chunks`
                    : "Select a repository"}
                </p>
              </div>
              {sending && (
                <span className="thinking-label">
                  <span className="spinner spinner-small" /> Generating answer…
                </span>
              )}
            </div>

            <div className="chat-messages" ref={chatMessagesRef}>
              {conversationLoading ? (
                <div className="page-loading">
                  <span className="spinner" /> Loading conversation…
                </div>
              ) : messages.length === 0 ? (
                <div className="empty-state chat-empty">
                  <strong>Ask about the codebase</strong>
                  <span>
                    Example: “How does authentication work in this project?” Answers explain
                    the retrieved code and include clickable file/line sources.
                  </span>
                </div>
              ) : (
                messages.map((message, index) => (
                  <div
                    key={message.id || index}
                    className={`message message-${message.role}`}
                  >
                    <div className="message-role">
                      {message.role === "user" ? "You" : "Assistant"}
                    </div>
                    <div className="message-content">{message.content}</div>
                    {message.role === "assistant" && message.sources?.length > 0 && (
                      <div className="sources">
                        <span className="sources-label">Sources</span>
                        {message.sources.map((source, sourceIndex) => (
                          <button
                            key={`${message.id || index}-${sourceIndex}`}
                            type="button"
                            className="source-chip"
                            onClick={() => openSource(source)}
                            title="Open source code and highlight these lines"
                          >
                            <span className="source-number">[{sourceIndex + 1}]</span>
                            <span>
                              {selectedRepository?.name} · {source.path}:{source.start_line}–{source.end_line}
                            </span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>

            <form className="chat-form" onSubmit={handleSubmit}>
              <textarea
                rows={2}
                maxLength={4000}
                placeholder={
                  canChat
                    ? "Ask a question about this repository…"
                    : "Select a ready repository first"
                }
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                disabled={!canChat || sending || conversationLoading}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={!canChat || sending || conversationLoading || !question.trim()}
              >
                {sending ? "Sending…" : "Send"}
              </button>
            </form>
            <p className="muted small chat-hint">
              Press Enter to send, Shift+Enter for a new line. First request after idle may wait
              for the backend to wake up.
            </p>
          </section>
        </div>
      )}

      <SourceViewer source={viewerSource} onClose={() => setViewerSource(null)} />
    </div>
  );
}
