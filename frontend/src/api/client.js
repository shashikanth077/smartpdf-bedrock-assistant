import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

export const MAX_UPLOAD_MB = Number(import.meta.env.VITE_MAX_UPLOAD_MB || 20);

export const api = axios.create({ baseURL: API_BASE_URL, timeout: 60000 });

/** Turn any API/network error into a user-facing message ({error:{code,message}} envelope). */
export function errorMessage(err) {
  const apiError = err?.response?.data?.error;
  if (apiError?.message) return apiError.message;
  if (err?.code === "ECONNABORTED") return "The request timed out. Please try again.";
  if (err?.request && !err?.response) return "Cannot reach the SmartPDF server. Is the backend running?";
  return "Something went wrong. Please try again.";
}

export function errorCode(err) {
  return err?.response?.data?.error?.code ?? null;
}

/** Request id to quote when reporting a problem (NFR-05). */
export function requestId(err) {
  return err?.response?.data?.error?.request_id ?? err?.response?.headers?.["x-request-id"] ?? null;
}
