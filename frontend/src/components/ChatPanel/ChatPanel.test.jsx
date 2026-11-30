import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ChatPanel from "./ChatPanel";
import * as chatApi from "../../api/chat";

vi.mock("../../api/chat");

const ready = { id: "d1", filename: "ml.pdf", status: "READY" };
const answer = (q, session = "s1") => ({
  id: `m-${q}`, question: q, answer: "**ML** learns from data.", session_id: session,
  citations: [{ page: 4, excerpt: "ML is…" }], created_at: "2026-11-30T10:00:00Z",
});

const ACTIONS = [
  { key: "summary", label: "Summarise document", description: "Overview" },
  { key: "topics", label: "Main topics", description: "Topics" },
];

beforeEach(() => {
  vi.mocked(chatApi.getChatHistory).mockResolvedValue([]);
  vi.mocked(chatApi.listStudyActions).mockResolvedValue(ACTIONS);
});

describe("ChatPanel", () => {
  it("shows an intro when no document is selected", () => {
    render(<ChatPanel document={null} />);
    expect(screen.getByText("Chat with your PDF")).toBeInTheDocument();
  });

  it("disables asking until the document is READY", async () => {
    render(<ChatPanel document={{ ...ready, status: "INDEXING" }} />);
    expect(await screen.findByText(/Indexing in progress/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Ask a question/)).toBeDisabled();
  });

  it("asks a question and renders the answer with citations", async () => {
    vi.mocked(chatApi.askQuestion).mockResolvedValue(answer("What is ML?"));
    render(<ChatPanel document={ready} />);
    await userEvent.type(screen.getByLabelText(/Ask a question/), "What is ML?{Enter}");
    expect(await screen.findByText("learns from data.", { exact: false })).toBeInTheDocument();
    expect(screen.getByText("ML", { selector: "strong" })).toBeInTheDocument(); // markdown
    expect(screen.getByRole("button", { name: "Page 4" })).toBeInTheDocument();
    expect(chatApi.askQuestion).toHaveBeenCalledWith("d1", "What is ML?", null);
    expect(screen.getByLabelText(/Ask a question/)).toHaveValue("");
  });

  it("sends the session id with follow-up questions", async () => {
    vi.mocked(chatApi.askQuestion)
      .mockResolvedValueOnce(answer("Q1", "sess-9"))
      .mockResolvedValueOnce(answer("Q2", "sess-9"));
    render(<ChatPanel document={ready} />);
    const box = screen.getByLabelText(/Ask a question/);
    await userEvent.type(box, "Q1{Enter}");
    await screen.findByText("Q1");
    await userEvent.type(box, "Q2{Enter}");
    await waitFor(() => expect(chatApi.askQuestion).toHaveBeenLastCalledWith("d1", "Q2", "sess-9"));
  });

  it("asks a suggested question in one click", async () => {
    const q = "Explain Chapter 2 in simple language.";
    vi.mocked(chatApi.askQuestion).mockResolvedValue(answer(q));
    render(<ChatPanel document={ready} />);
    await userEvent.click(await screen.findByRole("button", { name: q }));
    expect(chatApi.askQuestion).toHaveBeenCalledWith("d1", q, null);
  });

  it("runs a backend study tool and labels the result", async () => {
    vi.mocked(chatApi.runStudyAction).mockResolvedValue({
      ...answer("Summarise document"), action: "summary",
    });
    render(<ChatPanel document={ready} />);
    const toolbar = await screen.findByRole("toolbar", { name: "Study tools" });
    expect(toolbar).toHaveTextContent("Main topics");
    await userEvent.click(screen.getByRole("button", { name: "Summarise document" }));
    expect(chatApi.runStudyAction).toHaveBeenCalledWith("d1", "summary", null);
    expect(await screen.findByText("Study tool")).toBeInTheDocument();
    expect(screen.getByText("learns from data.", { exact: false })).toBeInTheDocument();
  });

  it("hides study tools until the document is ready", async () => {
    render(<ChatPanel document={{ ...ready, status: "INDEXING" }} />);
    await screen.findByText(/Indexing in progress/);
    expect(screen.queryByRole("toolbar", { name: "Study tools" })).not.toBeInTheDocument();
  });

  it("shows an error with retry", async () => {
    vi.mocked(chatApi.askQuestion)
      .mockRejectedValueOnce({
        response: { data: { error: { code: "BEDROCK_ERROR", message: "The AI service is unavailable.", request_id: "req-77" } } },
      })
      .mockResolvedValueOnce(answer("Hi?"));
    render(<ChatPanel document={ready} />);
    await userEvent.type(screen.getByLabelText(/Ask a question/), "Hi?{Enter}");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("The AI service is unavailable.");
    expect(alert).toHaveTextContent("Reference: req-77");
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("learns from data.", { exact: false })).toBeInTheDocument();
  });

  it("loads history and clears it with New chat", async () => {
    vi.mocked(chatApi.getChatHistory).mockResolvedValue([answer("Earlier question")]);
    vi.mocked(chatApi.clearChatHistory).mockResolvedValue();
    render(<ChatPanel document={ready} />);
    expect(await screen.findByText("Earlier question")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "New chat" }));
    await waitFor(() => expect(screen.queryByText("Earlier question")).not.toBeInTheDocument());
    expect(chatApi.clearChatHistory).toHaveBeenCalledWith("d1");
  });
});
