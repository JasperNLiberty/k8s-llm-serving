# Experiment 01 — Autoscaling vs a Static Fleet

## The one variable
We change **whether the fleet is elastic**: an HPA that scales `mock-backend`
replicas on CPU (min 2, max 20, target 50%) **vs** a static replica count. Same
image, same per-pod requests/limits (200m / 1000m), same cluster, same load — only
the control loop is on or off.

## Question
Under traffic that rises and falls, does an autoscaler actually track the demand
curve — adding capacity as load arrives and giving it back when load drains — in a
way no single static replica count can?

## Hypothesis / prediction
The HPA closes the loop that exp 02 of the benchmarks left open. Specifically:
1. **Idle:** the HPA holds the floor (minReplicas=2) and CPU sits near 0% — a static
   "sized-for-peak" fleet would be paying for ~18 idle pods here.
2. **Under load:** average CPU crosses the 50% target → replicas climb in steps
   toward maxReplicas, and **throughput rises with replica count** until the host's
   cores saturate.
3. **After load:** replicas scale back down to the floor.

A static fleet can't win both ends: sized for the trough it queues at peak; sized
for the peak it burns money at the trough. Elasticity is the only thing that fits a
time-varying curve.

## How it runs
- Cluster: `kind` (1 control-plane + 3 workers, `system-reserved: cpu=8` → ~2 allocatable each)
- Backend: `mock-backend`, requests 200m/128Mi, limits 1000m/256Mi, `WORKERS=1`
- HPA: `k8s/hpa.yaml` — CPU target 50% of the 200m request, min 2 / max 20
- Load (from inside the cluster, so kube-proxy load-balances — see study 03):
  ```sh
  make load-incluster   # Job: 32 concurrent, /work?ms=150, 180s
  ```

## How the data is metered (the trail to the evidence)
loadgen Job → **Service** `mock-backend` (kube-proxy LB) → pods → `/metrics`
(`work_jobs_total`, `work_queued`) → ServiceMonitor → Prometheus → Grafana
**TRAFFIC** row. Control plane: metrics-server feeds the HPA's CPU signal;
kube-state-metrics exposes `kube_horizontalpodautoscaler_status_current_replicas`
→ Grafana **SCALING** row. Cross-check with `kubectl -n serving get hpa,pods -w`.

## Evidence I will capture, and what each decides
| Evidence | Shows | Supports hypothesis if… | Disproves if… |
|---|---|---|---|
| `01-replicas-curve.txt` | sampled replicas + req/s over the run | replicas step up, throughput rises with them | replicas flat or throughput flat |
| `01-panel-replicas.png` | Grafana "Replicas (HPA current vs max)" | staircase up then down | no movement |
| `01-panel-throughput.png` | Grafana "Throughput (req/s)" | rises as replicas grow | flat |
| `01-panel-queue.png` | Grafana "Queue depth & inflight" | spikes on load, drains as replicas catch up | never drains |
