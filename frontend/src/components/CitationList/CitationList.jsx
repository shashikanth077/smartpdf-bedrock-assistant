import { useId, useState } from "react";

/** Page badges; clicking one reveals its excerpt (FR-04.3). */
export default function CitationList({ citations }) {
  const [open, setOpen] = useState(null);
  const baseId = useId();
  if (!citations?.length) return null;

  return (
    <div className="citations mt-2">
      <span className="small text-body-secondary me-1">Sources:</span>
      {citations.map((c, i) => {
        const id = `${baseId}-${i}`;
        const label = c.page != null ? `Page ${c.page}` : `Source ${i + 1}`;
        return (
          <button
            key={id}
            type="button"
            className={`btn btn-sm citation-chip ${open === i ? "citation-chip--open" : ""}`}
            aria-expanded={open === i}
            aria-controls={id}
            onClick={() => setOpen(open === i ? null : i)}
          >
            {label}
          </button>
        );
      })}
      {open !== null && (
        <blockquote id={`${baseId}-${open}`} className="citation-excerpt small mt-2 mb-0">
          {citations[open].excerpt}
        </blockquote>
      )}
    </div>
  );
}
