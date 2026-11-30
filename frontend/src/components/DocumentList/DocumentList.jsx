import StatusBadge from "../StatusBadge/StatusBadge";

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Documents with status, selection, retry and delete (FR-01.8, FR-02.3, FR-02.7). */
export default function DocumentList({ documents, selectedId, onSelect, onDelete, onReindex, loading, error }) {
  return (
    <section aria-labelledby="doc-list-title" className="mt-4">
      <h2 id="doc-list-title" className="h6 text-uppercase text-body-secondary mb-2">
        Your documents {documents.length > 0 && <span className="text-body-tertiary">({documents.length})</span>}
      </h2>
      {error && <div className="alert alert-danger py-2 small">{error}</div>}
      {loading ? (
        <p className="text-body-secondary small">Loading documents…</p>
      ) : documents.length === 0 ? (
        <p className="text-body-secondary small empty-hint">No documents yet. Upload a PDF to get started.</p>
      ) : (
        <ul className="list-group doc-list">
          {documents.map((doc) => {
            const selected = doc.id === selectedId;
            return (
              <li
                key={doc.id}
                className={`list-group-item doc-list__item ${selected ? "active-doc" : ""}`}
              >
                <button
                  type="button"
                  className="doc-list__select"
                  onClick={() => onSelect(doc.id)}
                  aria-pressed={selected}
                  aria-label={`Open ${doc.filename}`}
                >
                  <span className="doc-list__name text-truncate">{doc.filename}</span>
                  <span className="d-flex align-items-center gap-2 small text-body-secondary">
                    <StatusBadge status={doc.status} />
                    {formatSize(doc.size_bytes)}
                  </span>
                </button>
                {doc.status === "FAILED" && doc.error_message && (
                  <p className="small text-danger mb-1 mt-1">{doc.error_message}</p>
                )}
                <div className="doc-list__actions">
                  {doc.status === "FAILED" && (
                    <button type="button" className="btn btn-link btn-sm p-0 me-3" onClick={() => onReindex(doc.id)}>
                      Retry indexing
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn btn-link btn-sm p-0 text-danger"
                    onClick={() => {
                      if (window.confirm(`Delete “${doc.filename}” and its chat history?`)) onDelete(doc.id);
                    }}
                    aria-label={`Delete ${doc.filename}`}
                  >
                    Delete
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
