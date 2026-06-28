# Evidence — Experiment 03

**Captured** (embedded in [`../analysis.md`](../analysis.md)) — both from the *same*
port-forward run, one time window:

| file | dashboard panel | shows |
|---|---|---|
| `03-panel-replicas.png` | "Replicas (HPA: current vs max)" | HPA climbs 2→10 |
| `03-panel-throughput.png` | "Throughput (req/s)" | flat at ~6.6 req/s — the lie |

The decisive per-pod distribution (1 pod vs 11 pods) is captured as text in `analysis.md`.

## Reproduce
```sh
make grafana &
# Path A — the trap (funnels to ONE pod). Start from the HPA floor (2 replicas):
kubectl -n serving port-forward svc/mock-backend 8000:80 &   # ensure no stale :8000 forwards!
S=$(($(date +%s)*1000))
python3 loadgen/loadgen.py --concurrency 16 --ms 150 --duration 130
E=$(($(date +%s)*1000))
make capture FROM=$((S-5000)) TO=$((E+5000)) \
  DIR=examples/03-the-autoscaler-trap/screenshots PREFIX=03- PANELS=6,2
```

> Gotcha learned the hard way: multiple stale `kubectl port-forward` processes on
> :8000 collide ("error creating error stream: Timeout") and silently drop all load.
> `pkill -f "port-forward svc/mock-backend"` before starting a fresh one.
