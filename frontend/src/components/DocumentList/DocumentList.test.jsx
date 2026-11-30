import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import DocumentList from "./DocumentList";

const docs = [
  { id: "1", filename: "ml.pdf", size_bytes: 2048, status: "READY" },
  { id: "2", filename: "bad.pdf", size_bytes: 10, status: "FAILED", error_message: "Could not parse" },
];

function setup(overrides = {}) {
  const props = {
    documents: docs, selectedId: "1", onSelect: vi.fn(), onDelete: vi.fn(), onReindex: vi.fn(),
    loading: false, error: null, ...overrides,
  };
  render(<DocumentList {...props} />);
  return props;
}

describe("DocumentList", () => {
  it("lists documents with status and marks the selected one", () => {
    setup();
    expect(screen.getByRole("button", { name: "Open ml.pdf" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("Ready")).toBeInTheDocument();
    expect(screen.getByText("2 KB")).toBeInTheDocument();
  });

  it("selects a document", async () => {
    const p = setup();
    await userEvent.click(screen.getByRole("button", { name: "Open bad.pdf" }));
    expect(p.onSelect).toHaveBeenCalledWith("2");
  });

  it("offers retry and shows the reason for failed documents", async () => {
    const p = setup();
    expect(screen.getByText("Could not parse")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Retry indexing" }));
    expect(p.onReindex).toHaveBeenCalledWith("2");
  });

  it("deletes only after confirmation", async () => {
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    const p = setup();
    await userEvent.click(screen.getByRole("button", { name: "Delete ml.pdf" }));
    expect(p.onDelete).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Delete ml.pdf" }));
    expect(p.onDelete).toHaveBeenCalledWith("1");
    expect(confirm).toHaveBeenCalledTimes(2);
  });

  it("shows an empty state", () => {
    setup({ documents: [] });
    expect(screen.getByText(/No documents yet/)).toBeInTheDocument();
  });
});
