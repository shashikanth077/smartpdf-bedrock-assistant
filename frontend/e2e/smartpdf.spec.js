// End-to-end: real React build + real FastAPI + S3 (moto). Bedrock is not configured, so this
// covers the full upload / manage flow and the "demo mode" behaviour.
import { expect, test } from "@playwright/test";

const pdf = (name) => ({
  name,
  mimeType: "application/pdf",
  buffer: Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(2048, " "), Buffer.from("\n%%EOF\n")]),
});

test.beforeEach(async ({ page, request }) => {
  // Start every test from an empty document list.
  const api = "http://127.0.0.1:8000/api/v1"; // uvicorn listens on IPv4 only
  const res = await request.get(`${api}/documents`);
  for (const d of (await res.json()).items) {
    await request.delete(`${api}/documents/${d.id}`);
  }
  await page.goto("/");
});

test("shows demo mode when Bedrock is not configured", async ({ page }) => {
  await expect(page.getByText(/Demo mode/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Chat with your PDF" })).toBeVisible();
});

test("uploads a PDF, lists it and keeps questions locked until indexed", async ({ page }) => {
  await page.getByLabel("Choose a PDF file to upload").setInputFiles(pdf("Lecture 1 – Intro.pdf"));
  await expect(page.getByText(/uploaded\. Indexing will start/)).toBeVisible();

  const item = page.getByRole("button", { name: "Open Lecture_1_Intro.pdf" });
  await expect(item).toBeVisible();
  await expect(item).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Uploaded").first()).toBeVisible();

  await expect(page.getByText(/waiting to be indexed/)).toBeVisible();
  await expect(page.getByLabel(/Ask a question/)).toBeDisabled();

  // Persisted on the server: still there after a reload.
  await page.reload();
  await expect(page.getByRole("button", { name: "Open Lecture_1_Intro.pdf" })).toBeVisible();
});

test("rejects a non-PDF in the browser and a fake PDF on the server", async ({ page }) => {
  const input = page.getByLabel("Choose a PDF file to upload");
  await input.setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hi") });
  await expect(page.getByText("Only PDF files are supported.")).toBeVisible();

  await input.setInputFiles({ name: "fake.pdf", mimeType: "application/pdf", buffer: Buffer.from("not a pdf") });
  await expect(page.getByText("The file content is not a valid PDF.")).toBeVisible();
  await expect(page.getByText(/No documents yet/)).toBeVisible();
});

test("deletes a document after confirmation", async ({ page }) => {
  await page.getByLabel("Choose a PDF file to upload").setInputFiles(pdf("delete-me.pdf"));
  await expect(page.getByRole("button", { name: "Open delete-me.pdf" })).toBeVisible();

  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Delete delete-me.pdf" }).click();
  await expect(page.getByText(/No documents yet/)).toBeVisible();
});
