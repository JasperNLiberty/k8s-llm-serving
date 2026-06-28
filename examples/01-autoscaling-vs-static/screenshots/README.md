# Evidence — Experiment 01

**Captured** (embedded in [`../analysis.md`](../analysis.md)):

| file | dashboard panel | shows |
|---|---|---|
| `01-panel-replicas.png` | "Replicas (HPA: current vs max)" | current 3→20, available plateaus at 11 (node wall) |
| `01-panel-throughput.png` | "Throughput (req/s)" | rises with available pods |
| `01-panel-queue.png` | "Queue depth & inflight" | spikes then drains |

Terminal evidence (sampled replicas/throughput curve) is also in `analysis.md`.

## Reproduce
```sh
make capture-setup                       # one-time: venv + Playwright
make grafana &                           # Grafana on :3000 (anonymous Viewer)
S=$(($(date +%s)*1000)); make load-incluster; E=$(($(date +%s)*1000))
make capture FROM=$((S-5000)) TO=$((E+5000)) \
  DIR=examples/01-autoscaling-vs-static/screenshots PREFIX=01- PANELS=6,2,3
```
