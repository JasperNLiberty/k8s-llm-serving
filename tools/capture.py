#!/usr/bin/env python3
"""Headless-browser Grafana panel capture for the k8s-llm-serving dashboard.

Apple-Silicon friendly: no Grafana image-renderer plugin (no darwin-arm64 build),
just a real headless Chromium loading the already-provisioned dashboard. Grafana
must allow anonymous viewing (the repo enables auth.anonymous=Viewer) so no login
is needed. Capture-only by design: drive the load yourself (so each case study can
shape its own scenario), record the epoch-ms window, then pin the capture to it.

Setup (one time):
    python3 -m venv .venv && ./.venv/bin/pip install playwright
    ./.venv/bin/playwright install chromium

Usage (Grafana port-forwarded to :3000):
    ./.venv/bin/python tools/capture.py --from <ms> --to <ms> \
        --out-dir examples/01-autoscaling-vs-static/screenshots \
        --prefix 01- --panels 6,2,3
"""

import argparse
import sys
from pathlib import Path

UID = "k8s-llm-serving"
DASH_SOLO = f"/d-solo/{UID}/{UID}"
DASH_FULL = f"/d/{UID}/{UID}"
# id -> friendly filename slug (matches grafana-dashboard.json)
PANEL_SLUG = {
    2: "throughput", 3: "queue", 4: "latency",
    6: "replicas", 7: "cpu", 8: "pods-per-node", 9: "pending",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--grafana", default="http://localhost:3000")
    ap.add_argument("--from", dest="frm", required=True, help="epoch-ms or e.g. now-15m")
    ap.add_argument("--to", default="now", help="epoch-ms or 'now'")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--prefix", default="")
    ap.add_argument("--panels", default="", help="comma-separated panel ids, e.g. 6,2,3")
    ap.add_argument("--theme", default="light", choices=["light", "dark"])
    ap.add_argument("--full", action="store_true", help="also capture the whole board")
    args = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright missing: ./.venv/bin/pip install playwright && "
                 "./.venv/bin/playwright install chromium")

    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rng = f"from={args.frm}&to={args.to}&theme={args.theme}"
    panels = [int(p) for p in args.panels.split(",") if p.strip()]
    if not panels and not args.full:
        sys.exit("nothing to capture: pass --panels and/or --full")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(device_scale_factor=2)
        page = ctx.new_page()
        page.set_viewport_size({"width": 1100, "height": 460})
        for pid in panels:
            slug = PANEL_SLUG.get(pid, f"panel-{pid}")
            page.goto(f"{args.grafana}{DASH_SOLO}?panelId={pid}&{rng}", wait_until="load")
            page.wait_for_timeout(2800)  # let the time-series render
            fn = out / f"{args.prefix}panel-{slug}.png"
            page.screenshot(path=str(fn))
            print(f"  saved {fn.name}")
        if args.full:
            page.set_viewport_size({"width": 1500, "height": 1300})
            page.goto(f"{args.grafana}{DASH_FULL}?{rng}&kiosk", wait_until="load")
            page.wait_for_timeout(2500)
            for _ in range(6):
                page.mouse.wheel(0, 500)
                page.wait_for_timeout(300)
            page.mouse.wheel(0, -6000)
            page.wait_for_timeout(2000)
            page.screenshot(path=str(out / f"{args.prefix}dashboard-full.png"), full_page=True)
            print(f"  saved {args.prefix}dashboard-full.png")
        browser.close()
    print(f"done — {out}")


if __name__ == "__main__":
    main()
