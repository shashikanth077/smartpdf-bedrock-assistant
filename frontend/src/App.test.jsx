import { act, render, screen, waitFor } from "@testing-library/react";
import App from "./App";
import * as docsApi from "./api/documents";
import * as chatApi from "./api/chat";
import { POLL_MS } from "./hooks/useDocuments";

vi.mock("./api/documents");
vi.mock("./api/chat");

beforeEach(() => {
  vi.mocked(chatApi.getChatHistory).mockResolvedValue([]);
  vi.mocked(docsApi.getReadiness).mockResolvedValue({
    status: "ready",
    checks: { s3_bucket_configured: true, knowledge_base_configured: false, model_configured: false },
  });
});

describe("App", () => {
  it("lists documents, selects the newest and shows the demo-mode banner", async () => {
    vi.mocked(docsApi.listDocuments).mockResolvedValue([
      { id: "1", filename: "newest.pdf", size_bytes: 100, status: "READY" },
      { id: "2", filename: "older.pdf", size_bytes: 100, status: "READY" },
    ]);
    render(<App />);
    expect(await screen.findByRole("button", { name: "Open newest.pdf" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { name: "newest.pdf" })).toBeInTheDocument();
    expect(await screen.findByText(/Demo mode/)).toBeInTheDocument();
  });

  it("polls indexing documents until they are ready", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      vi.mocked(docsApi.listDocuments).mockResolvedValue([
        { id: "1", filename: "a.pdf", size_bytes: 100, status: "INDEXING" },
      ]);
      vi.mocked(docsApi.getDocumentStatus).mockResolvedValue({
        id: "1", filename: "a.pdf", size_bytes: 100, status: "READY",
      });
      render(<App />);
      expect(await screen.findAllByText("Indexing")).not.toHaveLength(0);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(POLL_MS + 10);
      });
      await waitFor(() => expect(screen.getAllByText("Ready").length).toBeGreaterThan(0));
      expect(docsApi.getDocumentStatus).toHaveBeenCalledWith("1");
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows a friendly error when the backend is unreachable", async () => {
    vi.mocked(docsApi.listDocuments).mockRejectedValue({ request: {} });
    render(<App />);
    expect(await screen.findByText(/Cannot reach the SmartPDF server/)).toBeInTheDocument();
  });
});
