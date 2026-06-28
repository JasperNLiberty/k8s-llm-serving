#!/usr/bin/env python3
"""Render the spread-vs-pack placement as a grouped bar chart (case study 04).

A time-series is the wrong shape for "where did the 12 pods land at one moment" —
this draws the measured per-node counts directly. Numbers come from the run in
examples/04-bin-packing-strategy/screenshots/04-{spread,packed}.txt.

    ./.venv/bin/pip install matplotlib
    ./.venv/bin/python tools/plot_binpack.py
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

NODES = ["worker", "worker2", "worker3"]
SPREAD = [4, 4, 4]   # default scheduler (LeastAllocated)
PACK = [9, 3, 0]     # bin-packer (MostAllocated)
OUT = Path(__file__).resolve().parent.parent / \
    "examples/04-bin-packing-strategy/screenshots/04-pods-per-node.png"

x = np.arange(len(NODES))
w = 0.38
fig, ax = plt.subplots(figsize=(8, 4.6))
b1 = ax.bar(x - w / 2, SPREAD, w, label="default scheduler  (LeastAllocated → spread)",
            color="#4C78A8")
b2 = ax.bar(x + w / 2, PACK, w, label="bin-packer  (MostAllocated → pack)",
            color="#F58518")
ax.bar_label(b1, padding=2)
ax.bar_label(b2, padding=2)
ax.annotate("node left empty\n→ a cluster-autoscaler\ncould remove it",
            xy=(2 + w / 2, 0.15), xytext=(1.45, 5.2), fontsize=8.5, color="#F58518",
            ha="left", arrowprops=dict(arrowstyle="->", color="#F58518", lw=1.2))
ax.set_xticks(x)
ax.set_xticklabels(NODES)
ax.set_ylabel("pods placed")
ax.set_ylim(0, 10)
ax.set_title("Where 12 identical pods land — same cluster, different scheduler")
ax.legend(loc="upper right", frameon=False, fontsize=9)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(OUT, dpi=150)
print(f"saved {OUT}")
