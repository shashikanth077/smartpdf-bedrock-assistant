import { api } from "./client";

export async function askQuestion(documentId, question, sessionId) {
  const body = { question };
  if (sessionId) body.session_id = sessionId;
  const { data } = await api.post(`/documents/${documentId}/chat`, body);
  return data;
}

export async function getChatHistory(documentId) {
  const { data } = await api.get(`/documents/${documentId}/chat`);
  return data.items;
}

export async function clearChatHistory(documentId) {
  await api.delete(`/documents/${documentId}/chat`);
}

export async function listStudyActions() {
  const { data } = await api.get("/actions");
  return data;
}

export async function runStudyAction(documentId, action, sessionId) {
  const { data } = await api.post(
    `/documents/${documentId}/actions/${action}`,
    sessionId ? { session_id: sessionId } : undefined,
  );
  return data;
}
