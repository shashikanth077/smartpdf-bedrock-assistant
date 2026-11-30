"""Cost guard: per-client and daily limits on AI endpoints."""

from fastapi.testclient import TestClient

from app.core.rate_limit import AIRateLimiter, SlidingWindowLimiter
from app.main import create_app
from tests.test_chat import _ready_doc


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_sliding_window_allows_then_limits_then_recovers():
    clock = Clock()
    lim = SlidingWindowLimiter(2, 60, clock)
    assert lim.hit("a") is None
    assert lim.hit("a") is None
    assert lim.hit("a") == 60
    assert lim.hit("b") is None  # other clients unaffected
    clock.now += 61
    assert lim.hit("a") is None


def test_zero_disables_limit():
    lim = SlidingWindowLimiter(0, 60)
    assert all(lim.hit("a") is None for _ in range(100))


def test_daily_cap_applies_across_clients():
    lim = AIRateLimiter(per_client_per_minute=100, per_day=2, clock=Clock())
    assert lim.check("a") is None
    assert lim.check("b") is None
    scope, _ = lim.check("c")
    assert scope == "daily"


def _app(settings, kb, rag, **overrides):
    return create_app(settings.model_copy(update=overrides), kb_client=kb, rag_client=rag)


def test_questions_are_rate_limited_per_client(settings, s3, kb, rag, pdf_bytes):
    with TestClient(_app(settings, kb, rag, ai_requests_per_minute_per_client=2)) as c:
        doc = _ready_doc(c, kb, pdf_bytes)
        url = f"/api/v1/documents/{doc['id']}/chat"
        assert c.post(url, json={"question": "1?"}).status_code == 200
        assert c.post(f"/api/v1/documents/{doc['id']}/actions/summary").status_code == 200
        r = c.post(url, json={"question": "3?"})
        assert r.status_code == 429
        assert r.json()["error"]["code"] == "RATE_LIMITED"
        assert int(r.headers["retry-after"]) >= 1
        assert len(rag.calls) == 2  # Bedrock was not called for the limited request
        assert c.get("/api/v1/metrics").json()["rate_limited_total"] == 1
        # non-AI endpoints are not limited
        assert c.get(f"/api/v1/documents/{doc['id']}/chat").status_code == 200


def test_daily_cap_message(settings, s3, kb, rag, pdf_bytes):
    with TestClient(_app(settings, kb, rag, ai_requests_per_day=1)) as c:
        doc = _ready_doc(c, kb, pdf_bytes)
        url = f"/api/v1/documents/{doc['id']}/chat"
        c.post(url, json={"question": "1?"})
        r = c.post(url, json={"question": "2?"})
        assert r.status_code == 429
        assert "daily" in r.json()["error"]["message"]


def test_proxy_header_only_trusted_when_enabled(settings, s3, kb, rag, pdf_bytes):
    for trusted, expected in ((False, 429), (True, 200)):
        app = _app(settings, kb, rag, ai_requests_per_minute_per_client=1,
                   trust_proxy_headers=trusted)
        with TestClient(app) as c:
            doc = _ready_doc(c, kb, pdf_bytes)
            url = f"/api/v1/documents/{doc['id']}/chat"
            c.post(url, json={"question": "1?"}, headers={"X-Real-IP": "10.0.0.1"})
            r = c.post(url, json={"question": "2?"}, headers={"X-Real-IP": "10.0.0.2"})
            assert r.status_code == expected, trusted
