import { useEffect, useRef, useState } from "react";
import { useChat } from "../../hooks/useChat";
import { useStudyActions } from "../../hooks/useStudyActions";
import MessageBubble from "../MessageBubble/MessageBubble";
import StatusBadge from "../StatusBadge/StatusBadge";
import { MAX_QUESTION, SUGGESTIONS } from "./constants";


const NOT_READY_TEXT = {
  UPLOADED: "This document is waiting to be indexed. You can ask questions once it is ready.",
  INDEXING: "Indexing in progress. Questions unlock automatically when it is ready.",
  FAILED: "Indexing failed for this document. Retry indexing from the document list.",
};

/** Chat with one document (FR-03, FR-04.3, FR-06). */
export default function ChatPanel({ document }) {
  const { messages, pending, error, loading, send, runAction, clear } = useChat(document?.id);
  const studyActions = useStudyActions();
  const [draft, setDraft] = useState("");
  const endRef = useRef(null);
  const inputRef = useRef(null);
  const ready = document?.status === "READY";

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [messages.length, pending]);

  if (!document) {
    return (
      <section className="chat chat--empty" aria-label="Chat">
        <div className="text-center px-3">
          <h2 className="h4">Chat with your PDF</h2>
          <p className="text-body-secondary mb-0">
            Upload a PDF and select it to ask questions. Every answer shows the pages it came from.
          </p>
        </div>
      </section>
    );
  }

  async function submit(text) {
    const ok = await send(text);
    if (ok) setDraft("");
    inputRef.current?.focus();
  }

  function onKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (draft.trim() && !pending && ready) submit(draft);
    }
  }

  return (
    <section className="chat" aria-label={`Chat about ${document.filename}`}>
      <header className="chat__header">
        <div className="text-truncate">
          <h2 className="h6 mb-0 text-truncate">{document.filename}</h2>
          <StatusBadge status={document.status} />
        </div>
        {messages.length > 0 && (
          <button type="button" className="btn btn-outline-secondary btn-sm text-nowrap flex-shrink-0" onClick={clear}>
            New chat
          </button>
        )}
      </header>

      {ready && studyActions.length > 0 && (
        <div className="study-tools" role="toolbar" aria-label="Study tools">
          <span className="small text-body-secondary me-1">Study tools:</span>
          {studyActions.map((a) => (
            <button
              key={a.key}
              type="button"
              className="btn btn-sm study-tool"
              title={a.description}
              disabled={Boolean(pending)}
              onClick={() => runAction(a)}
            >
              {a.label}
            </button>
          ))}
        </div>
      )}

      <div className="chat__messages" aria-live="polite" aria-busy={Boolean(pending)}>
        {loading && <p className="text-body-secondary small">Loading conversation…</p>}
        {!ready && <div className="alert alert-info small">{NOT_READY_TEXT[document.status]}</div>}
        {ready && messages.length === 0 && !pending && !loading && (
          <div className="suggestions">
            <p className="small text-body-secondary mb-2">Try one of these:</p>
            <div className="d-flex flex-wrap gap-2">
              {SUGGESTIONS.map((s) => (
                <button key={s} type="button" className="btn btn-sm suggestion-chip" onClick={() => submit(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        {pending && (
          <div className="turn">
            <div className="bubble bubble--user">
              <p className="mb-0">{pending}</p>
            </div>
            <div className="bubble bubble--assistant bubble--thinking" role="status">
              <span className="typing" aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
              <span className="visually-hidden">SmartPDF is reading the document…</span>
            </div>
          </div>
        )}
        {error && (
          <div className="alert alert-danger small d-flex justify-content-between align-items-center gap-2" role="alert">
            <span>
              {error.message}
              {error.requestId && <span className="d-block small opacity-75">Reference: {error.requestId}</span>}
            </span>
            {error.retry && (
              <button type="button" className="btn btn-sm btn-outline-danger" onClick={error.retry}>
                Retry
              </button>
            )}
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form
        className="chat__composer"
        onSubmit={(e) => {
          e.preventDefault();
          submit(draft);
        }}
      >
        <label htmlFor="question" className="visually-hidden">
          Ask a question about {document.filename}
        </label>
        <textarea
          id="question"
          ref={inputRef}
          className="form-control"
          rows={2}
          maxLength={MAX_QUESTION}
          placeholder={ready ? "Ask anything about this document…  (Enter to send, Shift+Enter for a new line)" : "Questions unlock when the document is ready"}
          value={draft}
          disabled={!ready}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
        />
        <div className="d-flex justify-content-between align-items-center mt-2">
          <span className="small text-body-tertiary">
            {draft.length}/{MAX_QUESTION}
          </span>
          <button type="submit" className="btn btn-primary" disabled={!ready || !draft.trim() || Boolean(pending)}>
            {pending ? "Answering…" : "Ask"}
          </button>
        </div>
      </form>
    </section>
  );
}
