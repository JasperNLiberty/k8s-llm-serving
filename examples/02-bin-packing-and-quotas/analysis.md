# Experiment 02 — Analysis

**Run:** 2026-06-20, kind 1+3 with each worker `system-reserved: cpu=8`,
`mock-backend` requests 200m / limits 1000m, namespace `serving` with `LimitRange`
+ `ResourceQuota`. Deployment scaled to 40 to exceed capacity.

## Verdict
> **Supported.** `requests` drove bin-packing: at 200m/pod the scheduler packed
> **9 pods onto each of the 3 workers (27 Running)** and pushed the overflow to
> **13 `Pending` with `Insufficient cpu`**. Separately, the `ResourceQuota` blocked
> creation at its budget with **`FailedCreate: exceeded quota`** — admission and
> scheduling fail in two distinct, observable ways.

## Evidence

### The capping that makes packing meaningful
```
NODE                            CAP_CPU  ALLOC_CPU
k8s-llm-serving-control-plane   10       10
k8s-llm-serving-worker          10       2
k8s-llm-serving-worker2         10       2
k8s-llm-serving-worker3         10       2
```
**What it means:** each kind node *container* sees all 10 host cores; without capping
the scheduler would think it has 30 cores and never pack tightly. `system-reserved:
cpu=8` hides 8 cores → **~2 allocatable/worker, ~6 schedulable total** → packing math
is real. (Control-plane is tainted, takes no app pods.)

### Bin-packing + the `Pending` overflow
```
Running pods per node:           Status breakdown:
  9  k8s-llm-serving-worker        27 Running
  9  k8s-llm-serving-worker2       13 Pending
  9  k8s-llm-serving-worker3
```
**What it means:** 9 × 200m = **1800m**, just under each worker's 2000m allocatable
(the last ~200m is taken by the CNI/kube-proxy DaemonSet). 40 desired − 27 placeable
= **13 Pending**. The reason, straight from the scheduler:
```
0/4 nodes are available: 1 node(s) had untolerated taint(s), 3 Insufficient cpu.
```
That `Insufficient cpu` is *exactly* the trigger a cluster-autoscaler watches to add
a node — demonstrated locally even though we can't add physical machines.

### The quota guard — a *different* failure
With the namespace `ResourceQuota` capping `limits.cpu`, scaling past the budget
never produced `Pending` pods — the pods were **never admitted**:
```
Error creating: pods "mock-backend-..." is forbidden: exceeded quota: tenant-quota,
  requested: limits.cpu=1, used: limits.cpu=12, limited: limits.cpu=12
```
**What it means:** `ResourceQuota` acts at **admission** (the ReplicaSet's
`FailedCreate`), before the scheduler ever sees the pod — vs node capacity, which
acts at **scheduling** (`Pending`). An operator must recognize both: one says "this
tenant is over budget," the other says "the cluster is out of room."
**Operational gotcha:** after repeated quota rejections the ReplicaSet enters
exponential backoff; raising the quota isn't enough — you must bounce replicas
(scale 0→N) to force a resync.

## Evidence — Grafana

### The over-subscription, drawn
![pending vs running](screenshots/02-panel-pending.png)

**What you're looking at:** total `running` (yellow) vs `pending` (green) pods in the
namespace as the Deployment is scaled to 40.
**What it means:** `running` steps to **27** (all the cluster can place) and `pending`
steps to **13** — the overflow the scheduler cannot fit. The green line is the
cluster-autoscaler trigger: on a cloud cluster it would prompt new nodes.

### Even bin-packing across nodes
![pods per node](screenshots/02-panel-pods-per-node.png)

**What it means:** the 27 placed pods sit **9 per worker** — every node filled to its
allocatable limit (9 × 200m ≈ 1800m of 2000m). Note this is *all nodes full*, so it
doesn't reveal the scheduler's spread-vs-pack preference. The even 9/9/9 here comes
from the **default** scheduler (`LeastAllocated`, which spreads) plus the deployment's
`topologySpreadConstraint`; the *filter* phase (requests vs allocatable) is what
produces the `Pending` overflow. For the isolated spread-vs-pack scheduler-strategy
demo (`MostAllocated` → 9/3/0), see [study 04](../04-bin-packing-strategy/).

## Numbers
| metric | value |
|---|---|
| allocatable CPU / worker | 2 (of 10 capacity) |
| pods packed / worker @ 200m | 9 (1800m of 2000m) |
| Running / Pending at 40 desired | 27 / 13 |
| quota cap hit at | `limits.cpu=12` → 12 pods admitted |
| pack-density gain if requests 500m→200m | 3–4 → 9 pods/node (~2.5×) |

## Caveats
- Single M1 via kind; node capacity is simulated by capping allocatable, which is the
  faithful way to make scheduling real on one host. Cluster autoscaling (adding nodes)
  is cloud-only — we show its *trigger* (`Pending`), not its fulfillment.
- `requests` should reflect the real working set; under-requesting packs denser but
  risks CPU contention/throttling under load. This study fixes requests and varies
  density/governance; right-sizing-vs-throttling is a tuning exercise on top.
