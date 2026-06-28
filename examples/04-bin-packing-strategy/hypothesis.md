# Experiment 04 — Bin-Packing Strategy (spread vs pack)

## The one variable
We change **the scheduler's scoring strategy** and nothing else: the same 12 pods,
same requests (200m), same cluster, placed by either the **default scheduler**
(`NodeResourcesFit: LeastAllocated` → spread) or a second **`bin-packer`** scheduler
(`NodeResourcesFit: MostAllocated` → pack). Crucially, **neither deployment has a
`topologySpreadConstraint`**, so the placement difference is purely the scoring
strategy — not a spreading rule layered on top (the conflation in [study 02](../02-bin-packing-and-quotas/)).

## Question
Is "bin-packing" Kubernetes' default behaviour? And what actually controls whether
pods **pack onto as few nodes as possible** vs **spread evenly across nodes**?

## Hypothesis / prediction
There is **no single bin-packing algorithm**; placement is the kube-scheduler's
two-phase **filter → score**, and packing-vs-spreading is one scoring plugin
(`NodeResourcesFit`) with a configurable strategy:
- **`LeastAllocated` (the DEFAULT)** favours the *emptiest* node → **spreads**. So
  out of the box Kubernetes does the *opposite* of bin-packing. 12 pods → ~4/4/4.
- **`MostAllocated`** favours the *fullest* node → **packs**. 12 pods → fill one
  worker to capacity (~9), spill the rest to a second (~3), leave the third empty
  → ~9/3/0.

We also predict a catch: `MostAllocated` alone won't pack, because two *other*
default score plugins — `PodTopologySpread` (system-default constraints) and
`NodeResourcesBalancedAllocation` — actively favour spreading and will outvote it.
They must be disabled in the bin-packer profile for packing to win.

## How it runs
- Second scheduler: `k8s/bin-packer-scheduler.yaml` — a real `kube-scheduler`
  (v1.36.1) with `schedulerName: bin-packer`, `scoringStrategy.type: MostAllocated`,
  and `PodTopologySpread`/`NodeResourcesBalancedAllocation` score plugins disabled.
- Two deployments (`k8s/binpack-demo.yaml`), no spread constraint, no HPA, run one at
  a time at 12 replicas:
  ```sh
  kubectl apply -f k8s/bin-packer-scheduler.yaml -f k8s/binpack-demo.yaml
  kubectl -n serving scale deploy mock-backend-spread --replicas=12   # default sched
  kubectl -n serving scale deploy mock-backend-packed --replicas=12   # bin-packer
  ```

## How the data is metered (the trail to the evidence)
The whole story is **where the pods land**: `kubectl -n serving get pods -o wide`
grouped by node. Live: Grafana **"Pods per node"** panel
(`count by (node) (kube_pod_info{...})`). Confirm the scheduler used:
`kubectl get pod <p> -o jsonpath='{.spec.schedulerName}'`.

## Evidence I will capture, and what each decides
| Evidence | Shows | Supports hypothesis if… | Disproves if… |
|---|---|---|---|
| `04-spread.txt` | pods/node, default scheduler | even (~4/4/4) | lopsided |
| `04-packed.txt` | pods/node, bin-packer | lopsided (~9/3/0), one node empty | even |
| `04-pods-per-node.png` | bar chart of per-node counts | 4/4/4 vs 9/3/0 | identical bars |
