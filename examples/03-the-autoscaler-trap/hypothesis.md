# Experiment 03 — The Autoscaler Trap (when scaling lies)

## The one variable
We change **how load reaches the pods**: a host-side `kubectl port-forward svc/...`
**vs** an in-cluster Job hitting the Service DNS. Everything else — image, HPA,
requests, total offered concurrency — is held constant. Only the path the traffic
takes to the Service changes.

## Question
If you "turn on autoscaling," drive load, and watch the replica count climb — does
that prove the system is actually scaling? Can the HPA scale *up* while throughput
stays flat?

## Hypothesis / prediction
This is the trap, and we expect to walk into it:
1. **`kubectl port-forward svc/mock-backend` does not load-balance.** It binds to a
   *single* backing pod, so **all** traffic lands on one pod regardless of replica
   count. That one pod saturates; the rest stay idle.
2. **The HPA scales anyway — for the wrong reason.** It targets *average* CPU across
   pods. One hot pod at ~1000m against N pods × 200m request hits the 50% target at
   **N=10**, so the HPA dutifully spins up 9 idle replicas that never receive a
   request. **Replica count rises; throughput doesn't.**
3. **In-cluster load via the Service DNS** lets kube-proxy load-balance per
   connection → traffic spreads → throughput scales with replicas (until the node
   capacity wall from [study 02](../02-bin-packing-and-quotas/)).

Prediction: same offered load, ~10× difference in throughput and in pods-doing-work,
purely from the traffic path — and the autoscaler can't tell the difference.

## How it runs
- Cluster/backend: as repo default (kind 1+3, requests 200m/limits 1000m, HPA 2–20 @ 50%)
- **Path A (the trap):** `kubectl -n serving port-forward svc/mock-backend 8000:80`
  then `python3 loadgen/loadgen.py --concurrency 16 --ms 150 --duration 180`
- **Path B (correct):** `make load-incluster` (Job → `mock-backend.serving.svc.cluster.local`, 32 conc)

## How the data is metered (the trail to the evidence)
The smoking gun is **per-pod** `work_jobs_total` in Prometheus — did the work spread
or pile onto one pod?
```sh
curl -s 'http://localhost:9090/api/v1/query?query=work_jobs_total'   # per-pod counts
```
Cross-check with the loadgen's own req/s line and `kubectl -n serving get hpa`.

## Evidence I will capture, and what each decides
| Evidence | Shows | Supports hypothesis if… | Disproves if… |
|---|---|---|---|
| `03-portforward-distribution.txt` | per-pod jobs, Path A | 1 pod >0, all others 0 | spread across pods |
| `03-incluster-distribution.txt` | per-pod jobs, Path B | even spread across ~11 pods | piled on one |
| `03-throughput-compare.txt` | req/s A vs B | B ≈ 9× A | similar |
| `03-panel-replicas.png` + `03-panel-throughput.png` | Grafana, Path A | replicas climb 2→10 while req/s stays flat | both move together |
