"""PDF upload validation and filename sanitisation (FR-01.2 – FR-01.4)."""

import re
from pathlib import PurePath

from app.core.errors import EmptyFileError, FileTooLargeError, InvalidFileTypeError

PDF_MAGIC = b"%PDF-"
_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(raw: str | None) -> str:
    # Strip any client-supplied path (both separators) before cleaning.
    name = PurePath((raw or "").replace("\\", "/")).name
    stem = name[:-4] if name.lower().endswith(".pdf") else name
    stem = _SAFE_CHARS.sub("_", stem).strip("._-")[:100] or "document"
    return f"{stem}.pdf"


def validate_pdf(filename: str | None, data: bytes, max_bytes: int) -> None:
    if not filename or not filename.lower().endswith(".pdf"):
        raise InvalidFileTypeError("Only .pdf files are supported.")
    if len(data) == 0:
        raise EmptyFileError()
    if len(data) > max_bytes:
        raise FileTooLargeError(
            f"File exceeds the maximum size of {max_bytes // (1024 * 1024)} MB."
        )
    if not data.startswith(PDF_MAGIC):
        raise InvalidFileTypeError("The file content is not a valid PDF.")
