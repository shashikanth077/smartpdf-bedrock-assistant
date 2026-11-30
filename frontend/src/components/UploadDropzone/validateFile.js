import { MAX_UPLOAD_MB } from "../../api/client";

/** Client-side mirror of the backend checks (FR-01.2 – FR-01.4). */
export function validateFile(file, maxMb = MAX_UPLOAD_MB) {
  if (!file) return "Please choose a file.";
  if (!file.name.toLowerCase().endsWith(".pdf")) return "Only PDF files are supported.";
  if (file.size === 0) return "The file is empty.";
  if (file.size > maxMb * 1024 * 1024) return `The file is larger than ${maxMb} MB.`;
  return null;
}
