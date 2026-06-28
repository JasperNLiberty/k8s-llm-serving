# Experiment 02 — Bin-Packing & Tenant Quotas

## The one variable
We change **how much each pod reserves and how the namespace is governed** — the
pod's `requests`, plus the `LimitRange`/`ResourceQuota` on the namespace. Same image
and workload; we vary the resource accounting that the scheduler and admission
controller act on.

## Question
On a fixed pool of cores, what actually determines how many pods fit, what happens
when you ask for more than fits, and how do you stop one tenant from starving the
cluster?

## Hypothesis / prediction
**`requests` are the currency of bin-packing**, and there are two distinct limits:
1. **Scheduling (node capacity):** the scheduler packs pods until a node's
   *allocatable* CPU is exhausted; at 200m/pod on ~2 allocatable cores/node it should
   fit ~9–10 pods/node, and the overflow goes **`Pending`** with `Insufficient cpu` —
   the exact signal a cluster-autoscaler watches.
2. **Admission (quota):** a `ResourceQuota` rejects pods *before* they're created
   once the namespace's total request/limit budget is hit — a **different** failure
   (`FailedCreate: exceeded quota`) from `Pending`.

So: smaller requests pack denser; a quota caps a tenant before they can over-pack;
and the two guardrails fail in two visibly different ways.

## How it runs
- Cluster: `kind` 1+3, each worker `system-reserved: cpu=8` → **~2 allocatable CPU** (capped on purpose)
- Backend: `mock-backend`, requests **200m**/128Mi, limits **1000m**/256Mi
- Governance: `k8s/limitrange.yaml` (defaults so nothing runs unbounded),
  `k8s/resourcequota.yaml` (tenant cap)
- Drive it past capacity:
  ```sh
  kubectl get nodes -o custom-columns='NODE:.metadata.name,CAP:.status.capacity.cpu,ALLOC:.status.allocatable.cpu'
  kubectl -n serving scale deployment mock-backend --replicas=40
  ```

## How the data is metered (the trail to the evidence)
Scheduler decisions: `kubectl -n serving get pods -o wide` (placement per node),
`kubectl describe pod <pending>` (the `FailedScheduling` reason). Admission:
`kubectl -n serving get events | grep quota`. Grafana **SCALING** row:
`kube_pod_status_phase` (Running vs Pending), `count by (node) (kube_pod_info)`.

## Evidence I will capture, and what each decides
| Evidence | Shows | Supports hypothesis if… | Disproves if… |
|---|---|---|---|
| `02-nodes-allocatable.txt` | CAP=10 vs ALLOC=2 per worker | capping worked, packing is meaningful | ALLOC=10 (no capping) |
| `02-packing.txt` | Running pods per node + Pending count | ~9/node, overflow Pending | uneven / no Pending |
| `02-pending-reason.txt` | `describe` of a Pending pod | `Insufficient cpu` | scheduled fine |
| `02-quota-failure.txt` | `FailedCreate: exceeded quota` events | admission blocks before scheduling | pods created then Pending |
| `02-panel-pending.png` | Grafana Pending vs Running | step to ~27 Running / ~13 Pending | no Pending |
