import { useCallback, useEffect, useRef, useState } from "react";
import * as docsApi from "../api/documents";
import { errorMessage } from "../api/client";

export const POLL_MS = 5000;
const PENDING = new Set(["UPLOADED", "INDEXING"]);

/** Document list state + status polling for documents that are still being indexed. */
export function useDocuments() {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const docsRef = useRef(documents);
  docsRef.current = documents;

  const replace = useCallback((doc) => {
    setDocuments((prev) => prev.map((d) => (d.id === doc.id ? doc : d)));
  }, []);

  const refresh = useCallback(async () => {
    try {
      setDocuments(await docsApi.listDocuments());
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Poll only documents that are not finished (FR-02.3).
  useEffect(() => {
    const timer = setInterval(async () => {
      const pending = docsRef.current.filter((d) => PENDING.has(d.status));
      for (const doc of pending) {
        try {
          replace(await docsApi.getDocumentStatus(doc.id));
        } catch {
          /* transient – try again next tick */
        }
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [replace]);

  const upload = useCallback(async (file, onProgress) => {
    const doc = await docsApi.uploadDocument(file, onProgress);
    setDocuments((prev) => [doc, ...prev]);
    return doc;
  }, []);

  const remove = useCallback(async (id) => {
    await docsApi.deleteDocument(id);
    setDocuments((prev) => prev.filter((d) => d.id !== id));
  }, []);

  const reindex = useCallback(
    async (id) => {
      replace(await docsApi.reindexDocument(id));
    },
    [replace],
  );

  return { documents, loading, error, refresh, upload, remove, reindex };
}
