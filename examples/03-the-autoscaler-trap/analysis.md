# Experiment 03 — Analysis

**Run:** 2026-06-20, kind 1+3, `mock-backend` requests 200m / limits 1000m, HPA
2–20 @ 50% CPU. Two paths, same offered load shape: **A** host `port-forward` (16
concurrent), **B** in-cluster Job via Service DNS (32 concurrent), 180 s each.

## Verdict
> **Surprised — the trap is real.** With `kubectl port-forward svc/...`, **one pod
> did all the work (1491 jobs; every other pod: 0)** at **6.7 req/s** — yet the HPA
> still scaled to 10 replicas. Replica count rose; throughput didn't. Driving the
> *same* load in-cluster spread it across **11 pods (711–1085 jobs each)** at
> **~62 req/s (~9×)**. **You cannot autoscale your way out of a load-distribution bug,
> and the replica count will happily lie to you about it.**

## Evidence

### Path A — port-forward funnels to ONE pod
```
work_jobs_total (per pod):
  mock-backend-...-cmpqt   1491
  (every other pod)        0
loadgen: 1210 ok, 0 errors (~6.7 req/s)   HPA: scaled 2 -> 10
```
**What it means:** `kubectl port-forward svc/...` resolves the Service to a *single*
endpoint and sends everything there — it is **not** a load balancer. So 9 of the 10
replicas the HPA created never saw a request.
**Why the HPA scaled anyway:** it averages CPU across all pods. One pod pegged at its
1000m limit, spread over N pods each requesting 200m, gives average utilization
`1000m / (N × 200m)` = the **50% target exactly at N=10**. The autoscaler did precisely
what it was told — and it was useless, because the signal (cluster-average CPU) hid a
single saturated pod behind nine idle ones.

### Path B — in-cluster load actually balances
```
work_jobs_total (per pod): 711, 794, 817, 823, 824, 986, 1002, 1039, 1046, 1058, 1085
pods receiving traffic: 11        total: 10,185 jobs        ~62 req/s
HPA: scaled 6 -> 10 -> 14 -> 18 -> 20
```
**What it means:** hitting `mock-backend.serving.svc.cluster.local` from inside the
cluster lets **kube-proxy load-balance per connection**, so work spreads evenly and
**throughput scales with replicas** — ~9× the funnel path from the *same* offered load.

### The capstone — even correct scaling hits the wall
The HPA wanted 20 but only **~11 pods fit** on ~6 allocatable cores; the rest went
`Pending` and throughput plateaued at ~62 req/s. **Pod** autoscaling tracks demand
only up to **node** capacity — past that you need cluster autoscaling (cloud-only).
Ties directly to [study 02](../02-bin-packing-and-quotas/).

## Evidence — Grafana (Path A, the trap)

![replicas climb 2→10](screenshots/03-panel-replicas.png)
![throughput flat at ~6.6 req/s](screenshots/03-panel-throughput.png)

**What you're looking at:** the *same* port-forward run, two panels on one time
window — HPA replicas (top) and fleet throughput (bottom).
**What it means:** the HPA scaled the fleet **2 → 10** while throughput never left
**~6.6 req/s**. Every replica after the first sat idle behind the single pod the
port-forward was pinned to. **The replica count rose; the work didn't.** This is the
picture of an autoscaler "working" while delivering nothing — the lie, in two frames.

## Numbers
| metric | Path A (port-forward) | Path B (in-cluster) |
|---|---:|---:|
| pods doing work | **1** | **11** |
| throughput | 6.7 req/s | ~62 req/s |
| jobs spread | 1491 / 0 / 0 … | 711–1085 (even) |
| HPA outcome | scaled to 10 *uselessly* | scaled to 20 *for the right reason* |

## Caveats
- Single M1 via kind; the load-balancing behavior, HPA averaging math, and the
  capacity wall are all real and transfer 1:1.
- `port-forward` is a debugging tool, not an ingress; this isn't a Kubernetes "bug" —
  it's a classic misuse that produces a very convincing false signal. That's the lesson.
- The fix on the *signal* side (scale on per-pod queue depth via KEDA, not
  cluster-average CPU) is the roadmap KEDA study; the fix on the *path* side is to
  load-test through real cluster networking (a Job, or an Ingress), as done here.
