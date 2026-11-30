import { useId, useRef, useState } from "react";
import { MAX_UPLOAD_MB, errorMessage } from "../../api/client";
import { validateFile } from "./validateFile";


/** Drag-and-drop or browse to upload one PDF (FR-01.1, FR-01.7). */
export default function UploadDropzone({ onUpload }) {
  const inputId = useId();
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState(null);
  const [feedback, setFeedback] = useState(null); // {type, text}

  const busy = progress !== null;

  async function handleFile(file) {
    const problem = validateFile(file);
    if (problem) {
      setFeedback({ type: "danger", text: problem });
      return;
    }
    setFeedback(null);
    setProgress(0);
    try {
      const doc = await onUpload(file, setProgress);
      setFeedback({ type: "success", text: `“${doc.filename}” uploaded. Indexing will start automatically.` });
    } catch (err) {
      setFeedback({ type: "danger", text: errorMessage(err) });
    } finally {
      setProgress(null);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  function onDrop(e) {
    e.preventDefault();
    setDragging(false);
    if (!busy) handleFile(e.dataTransfer.files?.[0]);
  }

  return (
    <section aria-labelledby={`${inputId}-title`}>
      <h2 id={`${inputId}-title`} className="h6 text-uppercase text-body-secondary mb-2">
        Upload a PDF
      </h2>
      <div
        className={`dropzone ${dragging ? "dropzone--active" : ""} ${busy ? "dropzone--busy" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        data-testid="dropzone"
      >
        <svg className="dropzone__icon" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 16V4m0 0-4 4m4-4 4 4M5 16v3a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3" />
        </svg>
        <p className="mb-1 fw-semibold">Drag &amp; drop your PDF here</p>
        <p className="small text-body-secondary mb-2">PDF only · up to {MAX_UPLOAD_MB} MB</p>
        <label htmlFor={inputId} className={`btn btn-primary btn-sm ${busy ? "disabled" : ""}`}>
          Browse files
        </label>
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept="application/pdf,.pdf"
          className="visually-hidden"
          disabled={busy}
          onChange={(e) => handleFile(e.target.files?.[0])}
          aria-label="Choose a PDF file to upload"
        />
        {busy && (
          <div
            className="progress mt-3 w-100"
            role="progressbar"
            aria-label="Upload progress"
            aria-valuenow={progress}
            aria-valuemin="0"
            aria-valuemax="100"
          >
            <div className="progress-bar progress-bar-striped progress-bar-animated" style={{ width: `${progress}%` }}>
              {progress}%
            </div>
          </div>
        )}
      </div>
      <div aria-live="polite">
        {feedback && (
          <div className={`alert alert-${feedback.type} py-2 px-3 mt-2 mb-0 small`} role="status">
            {feedback.text}
          </div>
        )}
      </div>
    </section>
  );
}
