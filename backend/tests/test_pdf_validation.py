import pytest

from app.core.errors import EmptyFileError, FileTooLargeError, InvalidFileTypeError
from app.services.pdf_validation import sanitize_filename, validate_pdf


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("notes.pdf", "notes.pdf"),
        ("My Study Notes (v2).PDF", "My_Study_Notes_v2.pdf"),
        ("../../etc/passwd.pdf", "passwd.pdf"),
        ("C:\\Users\\me\\ch 1.pdf", "ch_1.pdf"),
        ("....pdf", "document.pdf"),
        (None, "document.pdf"),
        ("a" * 300 + ".pdf", "a" * 100 + ".pdf"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_validate_accepts_pdf(pdf_bytes):
    validate_pdf("x.pdf", pdf_bytes, 1024)


@pytest.mark.parametrize("name", ["x.txt", "x.pdf.exe", "", None])
def test_validate_rejects_extension(name, pdf_bytes):
    with pytest.raises(InvalidFileTypeError):
        validate_pdf(name, pdf_bytes, 1024)


def test_validate_rejects_empty():
    with pytest.raises(EmptyFileError):
        validate_pdf("x.pdf", b"", 1024)


def test_validate_rejects_too_large(pdf_bytes):
    with pytest.raises(FileTooLargeError):
        validate_pdf("x.pdf", pdf_bytes, len(pdf_bytes) - 1)


def test_validate_rejects_bad_magic():
    with pytest.raises(InvalidFileTypeError):
        validate_pdf("x.pdf", b"PK\x03\x04 not a pdf", 1024)
