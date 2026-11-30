from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/metrics")
def get_metrics(request: Request) -> dict:
    """Process-local counters and latencies (NFR-05)."""
    return request.app.state.metrics.snapshot()
