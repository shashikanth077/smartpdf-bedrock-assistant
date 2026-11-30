import { api } from "./client";

export async function listDocuments() {
  const { data } = await api.get("/documents");
  return data.items;
}

export async function uploadDocument(file, onProgress) {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post("/documents", form, {
    onUploadProgress: (e) => {
      if (onProgress && e.total) onProgress(Math.round((e.loaded / e.total) * 100));
    },
  });
  return data;
}

export async function getDocumentStatus(id) {
  const { data } = await api.get(`/documents/${id}/status`);
  return data;
}

export async function reindexDocument(id) {
  const { data } = await api.post(`/documents/${id}/reindex`);
  return data;
}

export async function deleteDocument(id) {
  await api.delete(`/documents/${id}`);
}

export async function getReadiness() {
  try {
    const { data } = await api.get("/health/ready");
    return data;
  } catch (err) {
    // 503 still carries the checks body
    if (err?.response?.data?.checks) return err.response.data;
    throw err;
  }
}
