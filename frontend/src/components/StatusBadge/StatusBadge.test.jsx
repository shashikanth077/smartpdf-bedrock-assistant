import { render, screen } from "@testing-library/react";
import StatusBadge from "./StatusBadge";

describe("StatusBadge", () => {
  it.each([
    ["UPLOADED", "Uploaded"],
    ["INDEXING", "Indexing"],
    ["READY", "Ready"],
    ["FAILED", "Failed"],
  ])("renders %s as %s", (status, label) => {
    render(<StatusBadge status={status} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });
});
