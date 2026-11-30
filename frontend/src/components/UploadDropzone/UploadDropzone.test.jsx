import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import UploadDropzone from "./UploadDropzone";
import { validateFile } from "./validateFile";

const pdf = (name = "notes.pdf", size = 10) => new File(["x".repeat(size)], name, { type: "application/pdf" });

describe("validateFile", () => {
  it("accepts a PDF", () => expect(validateFile(pdf())).toBeNull());
  it("rejects other extensions", () => expect(validateFile(pdf("a.txt"))).toMatch(/Only PDF/));
  it("rejects empty files", () => expect(validateFile(pdf("a.pdf", 0))).toMatch(/empty/));
  it("rejects large files", () => expect(validateFile(pdf("a.pdf", 2 * 1024 * 1024), 1)).toMatch(/larger/));
});

describe("UploadDropzone", () => {
  it("uploads a chosen PDF and reports success", async () => {
    const onUpload = vi.fn().mockResolvedValue({ filename: "notes.pdf" });
    render(<UploadDropzone onUpload={onUpload} />);
    await userEvent.upload(screen.getByLabelText(/choose a pdf/i), pdf());
    expect(onUpload).toHaveBeenCalledWith(expect.any(File), expect.any(Function));
    expect(await screen.findByText(/uploaded\. Indexing will start/i)).toBeInTheDocument();
  });

  it("rejects a non-PDF without calling the API", async () => {
    const onUpload = vi.fn();
    render(<UploadDropzone onUpload={onUpload} />);
    fireEvent.drop(screen.getByTestId("dropzone"), {
      dataTransfer: { files: [new File(["x"], "a.docx")] },
    });
    expect(await screen.findByText(/Only PDF files/)).toBeInTheDocument();
    expect(onUpload).not.toHaveBeenCalled();
  });

  it("shows the server error message", async () => {
    const onUpload = vi.fn().mockRejectedValue({
      response: { data: { error: { code: "INVALID_FILE_TYPE", message: "The file content is not a valid PDF." } } },
    });
    render(<UploadDropzone onUpload={onUpload} />);
    await userEvent.upload(screen.getByLabelText(/choose a pdf/i), pdf());
    await waitFor(() => expect(screen.getByText("The file content is not a valid PDF.")).toBeInTheDocument());
  });
});
