"""CPU-bound mock inference backend.

Stands in for a real model server so the *Kubernetes* mechanics (bin-packing,
HPA, scale events, rolling updates) can be exercised honestly on a single M1 --
without the single-GPU bottleneck that makes gateway replicas fake for real
inference. Each /work request burns a tunable amount of *real* CPU, so:

  - one pod ~= one CPU job at a time (WORKERS=1) -> clean per-replica unit cost,
  - more replicas genuinely absorb more load until the host's cores saturate,
  - CPU utilization is a meaningful HPA signal (no sleeping, no faking).

The burn loop uses hashlib.sha256 over a >2KB buffer, which releases the GIL on
each update -- so the worker threads actually run on multiple cores instead of
serializing behind the interpreter lock.

Conventions mirror mini-llm-gateway: FastAPI, prometheus_client, /metrics mount,
structured JSON access logs, /healthz for liveness and /readyz for readiness.
"""

import asyncio
import hashlib
import json
import logging
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from prometheus_client import Counter, Gauge, Histogram, make_asgi_app

# --- config (all overridable via env so the Deployment can tune per-pod) -------
WORKERS = int(os.getenv("WORKERS", "1"))          # concurrent CPU jobs per pod
DEFAULT_MS = int(os.getenv("DEFAULT_WORK_MS", "50"))  # default burn per request
POD_NAME = os.getenv("POD_NAME", os.getenv("HOSTNAME", "local"))

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(message)s",   # the message is already a JSON line
)
logger = logging.getLogger("mock-backend")

# --- metrics (queue depth is the KEDA scaling signal we'll wire up later) ------
WORK_TOTAL = Counter("work_jobs_total", "Completed work jobs", ["pod"])
WORK_INFLIGHT = Gauge("work_inflight", "Jobs currently burning CPU", ["pod"])
WORK_QUEUED = Gauge("work_queued", "Jobs waiting for a worker slot", ["pod"])
WORK_SECONDS = Histogram(
    "work_duration_seconds", "Wall time per work job", ["pod"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)

_BLOCK = b"\0" * 65536  # >2KB so each sha256 update releases the GIL


def _burn(ms: int) -> int:
    """Burn ~ms milliseconds of real CPU. Returns iterations done (work proof)."""
    end = time.perf_counter() + ms / 1000.0
    digest = _BLOCK
    iters = 0
    while time.perf_counter() < end:
        digest = hashlib.sha256(digest + _BLOCK).digest()
        iters += 1
    return iters


app = FastAPI(title="mock-inference-backend")

# Bound concurrency to WORKERS. The semaphore lets us measure queue depth (jobs
# waiting) vs inflight (jobs running) -- the pool would otherwise hide the queue.
_pool = ThreadPoolExecutor(max_workers=WORKERS)
_sem = asyncio.Semaphore(WORKERS)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """One JSON access-log line per request, with a correlation id."""
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.error(json.dumps({"request_id": request_id, "status": 500}))
        raise
    path = request.url.path
    if path in ("/healthz", "/readyz") or path.startswith("/metrics"):
        level = logging.DEBUG
    elif response.status_code >= 500:
        level = logging.WARNING
    else:
        level = logging.INFO
    logger.log(level, json.dumps({
        "ts": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "pod": POD_NAME,
        "method": request.method,
        "path": path,
        "status": response.status_code,
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
    }))
    response.headers["X-Request-ID"] = request_id
    return response


@app.get("/work")
async def work(ms: int = DEFAULT_MS):
    """Burn `ms` of CPU on a bounded worker pool. Excess requests queue."""
    loop = asyncio.get_running_loop()
    WORK_QUEUED.labels(POD_NAME).inc()
    async with _sem:
        WORK_QUEUED.labels(POD_NAME).dec()
        WORK_INFLIGHT.labels(POD_NAME).inc()
        start = time.perf_counter()
        try:
            iters = await loop.run_in_executor(_pool, _burn, ms)
        finally:
            WORK_INFLIGHT.labels(POD_NAME).dec()
        elapsed = time.perf_counter() - start
    WORK_SECONDS.labels(POD_NAME).observe(elapsed)
    WORK_TOTAL.labels(POD_NAME).inc()
    return {"pod": POD_NAME, "ms": ms, "iters": iters,
            "elapsed_ms": round(elapsed * 1000, 1)}


@app.get("/healthz")
def healthz():
    """Liveness: is the process up and the event loop responsive?"""
    return {"status": "ok", "pod": POD_NAME}


@app.get("/readyz")
def readyz():
    """Readiness: is this pod ready to take traffic? (Always ready here.)"""
    return {"status": "ready", "pod": POD_NAME, "workers": WORKERS}


# Prometheus metrics at /metrics (mounted last so it doesn't shadow routes).
app.mount("/metrics", make_asgi_app())
