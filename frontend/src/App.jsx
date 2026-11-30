import { useEffect, useState } from "react";
import AppHeader from "./components/AppHeader/AppHeader";
import ChatPanel from "./components/ChatPanel/ChatPanel";
import ConfigBanner from "./components/ConfigBanner/ConfigBanner";
import DocumentList from "./components/DocumentList/DocumentList";
import UploadDropzone from "./components/UploadDropzone/UploadDropzone";
import { useDocuments } from "./hooks/useDocuments";
import { errorMessage } from "./api/client";

export default function App() {
  const { documents, loading, error, upload, remove, reindex } = useDocuments();
  const [selectedId, setSelectedId] = useState(null);
  const [actionError, setActionError] = useState(null);

  // Keep a valid selection: default to the newest document.
  useEffect(() => {
    if (!documents.some((d) => d.id === selectedId)) setSelectedId(documents[0]?.id ?? null);
  }, [documents, selectedId]);

  const selected = documents.find((d) => d.id === selectedId) ?? null;

  async function guarded(fn) {
    setActionError(null);
    try {
      await fn();
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  return (
    <div className="app">
      <AppHeader />
      <main className="container-xl py-3 py-lg-4">
        <ConfigBanner />
        <div className="row g-3 g-lg-4">
          <aside className="col-12 col-lg-4" aria-label="Documents">
            <div className="card shadow-sm">
              <div className="card-body">
                <UploadDropzone
                  onUpload={async (file, onProgress) => {
                    const doc = await upload(file, onProgress);
                    setSelectedId(doc.id);
                    return doc;
                  }}
                />
                {actionError && <div className="alert alert-danger py-2 small mt-3 mb-0">{actionError}</div>}
                <DocumentList
                  documents={documents}
                  selectedId={selectedId}
                  onSelect={setSelectedId}
                  onDelete={(id) => guarded(() => remove(id))}
                  onReindex={(id) => guarded(() => reindex(id))}
                  loading={loading}
                  error={error}
                />
              </div>
            </div>
          </aside>
          <div className="col-12 col-lg-8">
            <div className="card shadow-sm chat-card">
              <ChatPanel key={selected?.id ?? "none"} document={selected} />
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
