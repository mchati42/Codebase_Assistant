import React, { useEffect, useState } from "react";
import { askQuestion } from "../api";

export default function ChatPanel({ repository }) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setMessages([]);
    setConversationId(null);
    setQuestion("");
    setError("");
  }, [repository?.id]);

  async function handleSubmit(event) {
    event.preventDefault();
    if (!repository) return;

    const trimmed = question.trim();
    if (!trimmed) {
      setError("Type a question first.");
      return;
    }

    setError("");
    setLoading(true);
    setMessages((current) => [
      ...current,
      { role: "user", content: trimmed },
    ]);
    setQuestion("");

    try {
      const response = await askQuestion({
        repository_id: repository.id,
        question: trimmed,
        conversation_id: conversationId || undefined,
      });
      setConversationId(response.conversation_id);
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: response.answer,
          sources: response.sources || [],
        },
      ]);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="card chat-card">
      <div className="card-header">
        <div>
          <h2>AI Chat</h2>
          <p className="muted">
            {repository
              ? `Asking about #${repository.id} · ${repository.source}`
              : "Select a ready repository to start chatting."}
          </p>
        </div>
        {messages.length > 0 && (
          <button
            type="button"
            className="ghost"
            onClick={() => {
              setMessages([]);
              setConversationId(null);
              setError("");
            }}
          >
            New chat
          </button>
        )}
      </div>

      <div className="chat-messages">
        {messages.length === 0 && (
          <div className="empty-state chat-empty">
            <strong>Ask about the codebase</strong>
            <span>
              Example: “Where is the health endpoint defined?” Answers include
              file paths and line ranges.
            </span>
          </div>
        )}

        {messages.map((message, index) => (
          <div key={index} className={`message message-${message.role}`}>
            <div className="message-role">
              {message.role === "user" ? "You" : "Assistant"}
            </div>
            <div className="message-content">{message.content}</div>
            {message.sources && message.sources.length > 0 && (
              <div className="sources">
                <span className="sources-label">Sources</span>
                {message.sources.map((source, sourceIndex) => (
                  <code key={sourceIndex} className="source-chip">
                    [{sourceIndex + 1}] {source.path}:{source.start_line}-
                    {source.end_line}
                  </code>
                ))}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="message message-assistant">
            <div className="message-role">Assistant</div>
            <div className="message-content muted">Thinking…</div>
          </div>
        )}
      </div>

      {error && <div className="alert error">{error}</div>}

      <form className="chat-form" onSubmit={handleSubmit}>
        <textarea
          rows={2}
          placeholder={
            repository
              ? "Ask a question about this repository..."
              : "Select a repository first"
          }
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          disabled={!repository || loading}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              event.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <button
          type="submit"
          className="primary"
          disabled={!repository || loading}
        >
          {loading ? "Asking..." : "Send"}
        </button>
      </form>
    </section>
  );
}
