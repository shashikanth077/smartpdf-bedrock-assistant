import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CitationList from "./CitationList";

const citations = [
  { page: 2, excerpt: "Intro excerpt" },
  { page: 4, excerpt: "Machine learning is…" },
];

describe("CitationList", () => {
  it("renders nothing without citations", () => {
    const { container } = render(<CitationList citations={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("shows page badges and toggles the excerpt", async () => {
    render(<CitationList citations={citations} />);
    const page4 = screen.getByRole("button", { name: "Page 4" });
    expect(screen.queryByText("Machine learning is…")).not.toBeInTheDocument();
    await userEvent.click(page4);
    expect(page4).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Machine learning is…")).toBeInTheDocument();
    await userEvent.click(page4);
    expect(screen.queryByText("Machine learning is…")).not.toBeInTheDocument();
  });

  it("labels citations without a page number", () => {
    render(<CitationList citations={[{ page: null, excerpt: "x" }]} />);
    expect(screen.getByRole("button", { name: "Source 1" })).toBeInTheDocument();
  });
});
