#!/usr/bin/env python3
"""Smoke test against a running SmartPDF API with real AWS (run after docs/AWS_SETUP.md).

    python scripts/smoke_test.py --pdf path/to/notes.pdf
    python scripts/smoke_test.py --pdf notes.pdf --base-url http://localhost:8080/api/v1

Uploads the PDF, waits for indexing, asks one question, runs one study tool and prints
answers, page citations and latencies (NFR-01). Uses only the Python standard library.
Each run costs a few Bedrock calls; delete the test document afterwards with --cleanup.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

POLL_SECONDS = 10


def call(method: str, url: str, body: bytes | None = None, headers: dict | None = None):
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"Only http(s) URLs are allowed: {url}")
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:  # noqa: S310 (scheme checked)
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as err:
        payload = err.read()
        try:
            return err.code, json.loads(payload)
        except json.JSONDecodeError:
            return err.code, {"raw": payload.decode(errors="replace")}


def post_json(url: str, data: dict):
    return call("POST", url, json.dumps(data).encode(), {"Content-Type": "application/json"})


def upload(base: str, pdf: Path):
    boundary = uuid.uuid4().hex
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
        f"filename=\"{pdf.name}\"\r\nContent-Type: application/pdf\r\n\r\n"
    ).encode() + pdf.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    return call("POST", f"{base}/documents", body,
                {"Content-Type": f"multipart/form-data; boundary={boundary}"})


def show(title: str, msg: dict, seconds: float) -> None:
    print(f"\n=== {title}  ({seconds:.1f}s)")
    print(msg["answer"])
    pages = ", ".join(str(c["page"]) for c in msg["citations"] if c.get("page") is not None)
    print(f"--- citations: {len(msg['citations'])} (pages: {pages or 'n/a'})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--pdf", required=True, type=Path)
    ap.add_argument("--base-url", default="http://localhost:8000/api/v1")
    ap.add_argument("--question", default="What are the main topics covered in this document?")
    ap.add_argument("--action", default="summary", choices=["summary", "topics", "questions"])
    ap.add_argument("--timeout", type=int, default=900, help="max seconds to wait for indexing")
    ap.add_argument("--cleanup", action="store_true", help="delete the document at the end")
    args = ap.parse_args()
    base = args.base_url.rstrip("/")

    status, ready = call("GET", f"{base}/health/ready")
    print("readiness:", status, ready)
    if not (ready or {}).get("checks", {}).get("knowledge_base_configured"):
        print("Knowledge Base is not configured – see docs/AWS_SETUP.md")
        return 1

    status, doc = upload(base, args.pdf)
    if status != 201:
        print("upload failed:", status, doc)
        return 1
    print(f"uploaded {doc['filename']} as {doc['id']} – status {doc['status']}")

    started = time.monotonic()
    while doc["status"] not in ("READY", "FAILED"):
        if time.monotonic() - started > args.timeout:
            print("timed out waiting for indexing")
            return 1
        time.sleep(POLL_SECONDS)
        _, doc = call("GET", f"{base}/documents/{doc['id']}/status")
        print(f"  {time.monotonic() - started:5.0f}s  {doc['status']}")
    if doc["status"] == "FAILED":
        print("indexing failed:", doc.get("error_message"))
        return 1
    print(f"indexed in {time.monotonic() - started:.0f}s")

    t = time.monotonic()
    status, msg = post_json(f"{base}/documents/{doc['id']}/chat", {"question": args.question})
    if status != 200:
        print("question failed:", status, msg)
        return 1
    show(f"Q: {args.question}", msg, time.monotonic() - t)

    t = time.monotonic()
    status, msg = post_json(f"{base}/documents/{doc['id']}/actions/{args.action}", {})
    if status != 200:
        print("study tool failed:", status, msg)
        return 1
    show(f"Study tool: {args.action}", msg, time.monotonic() - t)

    print("\nmetrics:", call("GET", f"{base}/metrics")[1])
    if args.cleanup:
        call("DELETE", f"{base}/documents/{doc['id']}")
        print("deleted test document")
    return 0


if __name__ == "__main__":
    sys.exit(main())
