"""Tiny in-process counters exposed at GET /api/v1/metrics (NFR-05).

Process-local and reset on restart – enough for a demo and for spotting problems; swap for
CloudWatch / Prometheus in production.
"""

import threading
import time


class Metrics:
    COUNTERS = (
        "http_requests_total",
        "http_client_errors_total",
        "http_server_errors_total",
        "uploads_total",
        "questions_total",
        "study_actions_total",
        "bedrock_errors_total",
        "rate_limited_total",
    )

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started = time.monotonic()
        self._counters = dict.fromkeys(self.COUNTERS, 0)
        self._http_ms_total = 0.0
        self._answer_ms_total = 0.0
        self._answers = 0

    def incr(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counters[name] = self._counters.get(name, 0) + amount

    def record_request(self, status: int, duration_ms: float) -> None:
        with self._lock:
            self._counters["http_requests_total"] += 1
            self._http_ms_total += duration_ms
            if 400 <= status < 500:
                self._counters["http_client_errors_total"] += 1
            elif status >= 500:
                self._counters["http_server_errors_total"] += 1

    def record_answer(self, duration_ms: float) -> None:
        with self._lock:
            self._answers += 1
            self._answer_ms_total += duration_ms

    def snapshot(self) -> dict:
        with self._lock:
            requests = self._counters["http_requests_total"]
            return {
                "uptime_seconds": round(time.monotonic() - self._started, 1),
                **self._counters,
                "avg_http_latency_ms": round(self._http_ms_total / requests, 1) if requests else 0,
                "avg_answer_latency_ms": (
                    round(self._answer_ms_total / self._answers, 1) if self._answers else 0
                ),
            }
