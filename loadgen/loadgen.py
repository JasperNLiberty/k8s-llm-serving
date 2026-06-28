#!/usr/bin/env python3
"""Fire CPU-work requests at the mock backend to drive HPA scale events.

Stdlib only. Each request asks a pod to burn `--ms` of real CPU; enough
concurrency pushes average CPU past the HPA target and you watch replicas climb.

    # in another terminal:  kubectl -n serving get hpa,pods -w
    python loadgen/loadgen.py --duration 180 --concurrency 12 --ms 100
"""

import argparse
import threading
import time
import urllib.request


def worker(stop_at, url, tally, lock):
    while time.time() < stop_at:
        key = "ok"
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                r.read()
        except Exception:
            key = "err"
        with lock:
            tally[key] += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="http://localhost:8000",
                    help="port-forward target for the Service")
    ap.add_argument("--ms", type=int, default=100, help="CPU burn per request")
    ap.add_argument("--duration", type=int, default=180)
    ap.add_argument("--concurrency", type=int, default=12)
    args = ap.parse_args()

    url = f"{args.target.rstrip('/')}/work?ms={args.ms}"
    stop_at = time.time() + args.duration
    tally = {"ok": 0, "err": 0}
    lock = threading.Lock()
    threads = [threading.Thread(target=worker, args=(stop_at, url, tally, lock))
               for _ in range(args.concurrency)]
    print(f"load: {args.concurrency} workers x {args.duration}s -> {url}")
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    rps = (tally["ok"] + tally["err"]) / args.duration
    print(f"done: {tally['ok']} ok, {tally['err']} errors  (~{rps:.1f} req/s)")


if __name__ == "__main__":
    main()
