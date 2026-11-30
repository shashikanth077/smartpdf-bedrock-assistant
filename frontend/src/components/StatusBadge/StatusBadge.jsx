const STATUS = {
  UPLOADED: { label: "Uploaded", className: "text-bg-secondary", hint: "Waiting to be indexed" },
  INDEXING: { label: "Indexing", className: "text-bg-warning", hint: "Building the search index" },
  READY: { label: "Ready", className: "text-bg-success", hint: "Ready for questions" },
  FAILED: { label: "Failed", className: "text-bg-danger", hint: "Indexing failed" },
};

export default function StatusBadge({ status }) {
  const s = STATUS[status] ?? { label: status, className: "text-bg-light", hint: status };
  return (
    <span className={`badge rounded-pill status-badge ${s.className}`} title={s.hint}>
      {status === "INDEXING" && (
        <span className="spinner-grow spinner-grow-sm me-1" aria-hidden="true" />
      )}
      {s.label}
    </span>
  );
}
