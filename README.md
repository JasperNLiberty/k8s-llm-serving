# k8s-llm-serving

Local Kubernetes platform for LLM serving — the "user-of-systems → operator-of-systems"
step. Where the [serving benchmarks](https://github.com/JasperNLiberty/llm-serving-benchmarks)
**identified the decisions** (autoscale to the demand curve, right-size per task,
bin-pack the fleet), this repo **builds the systems that act on them**.

![k8s-llm-serving Grafana dashboard — traffic and scaling under an in-cluster load run](docs/dashboard-full.png)

*Live during a load run: throughput climbs to ~62 req/s as the HPA scales replicas
2→20 (available pods plateau at 11 — the node-capacity wall), with queue depth,
latency, CPU, per-node packing, and Pending pods all tracked in one view.*

## Honest framing (read this first)

This runs on a **single M1 Max**. To keep the demo legitimate:

- **The control plane is real.** The HPA control loop, manifests, custom-metrics
  plumbing, scale-up latency, and rolling behavior are *identical to production*
  and transfer 1:1 to a real multi-node cluster.
- **The backend is a CPU-bound mock**, not a real model. It burns *real, tunable*
  CPU per request (`/work?ms=`), so throughput scaling and HPA-on-CPU are genuine
  — and deliberately isolated from the single-GPU bottleneck that would make
  gateway replicas fake for real inference.
- **The cluster is single-node simulated as multi-node** via `kind` (each "node"
  is a container). Pod scheduling, spreading, and bin-packing are real; adding
  *physical* nodes (cluster autoscaling) is cloud-only — but we demonstrate its
  **trigger** locally (a `Pending` pod when reservations run out).

> Single-node kind cluster simulating multi-node; HPA mechanics real; fleet-level
> cost outcomes modeled from measured per-replica unit economics.

## What it demonstrates

| Phenomenon | How it's made real on one host |
|---|---|
| **Bin-packing** | Each kind node hides 8 cores via `system-reserved` → ~2 allocatable each, ~6 total. At 200m requests, ~30 pods fit before packing runs out. |
| **Pod spreading** | `topologySpreadConstraints` spread replicas across the 3 worker nodes. |
| **Pending / over-subscription** | Ask for more pods than fit → extras go `Pending` (the exact signal a cluster-autoscaler watches). |
| **HPA scale events** | Real CPU work pushes utilization past the 50% target → replicas climb 2→N→2. |
| **Resource governance** | `LimitRange` (nothing unbounded) + `ResourceQuota` (per-tenant cap, seeds FinOps). |

## Architecture

```
host (macOS, 10 cores)
└── Colima VM (10 cpu / 24 GB)  ← true physical ceiling
    └── kind cluster
        ├── control-plane
        └── worker x3  (system-reserved cpu=8 → ~2 allocatable each)
            └── mock-backend pods (Deployment + HPA), Service load-balances
```

## Quick start

```bash
make up        # colima + kind + metrics-server + build/load image + deploy
make nodes     # confirm each node shows ~2 allocatable CPU (the capping worked)
make pods      # see pods placed across nodes (bin-packing)

# terminal 2:
make forward   # port-forward Service to localhost:8000
# terminal 3:
make watch     # live HPA + pod view
# terminal 1:
make load CONC=16 MS=120 DUR=240   # drive load, watch replicas scale up

make down vm-down   # tear everything down
```

## Monitoring (dashboards)

```bash
make monitoring-up   # one-time: install Prometheus + Grafana + the dashboard
make grafana         # http://localhost:3000  (admin / admin) -> dashboard "k8s-llm-serving"
make prometheus      # http://localhost:9090  (raw queries / target health)
make k9s             # live terminal UI for operating the cluster
```

The **Grafana dashboard correlates traffic with scaling** — the whole story of
this project in one view:

| Row | Panels | Source |
|---|---|---|
| **Traffic** | throughput (req/s), queue depth & inflight, p50/p95 latency | app `/metrics` (`work_*`) |
| **Scaling** | replicas (HPA current vs max), CPU cores used, pods-per-node, Pending vs Running | kube-state-metrics |

Watch it during `make load`: *load rises → queue depth climbs → CPU crosses the
50% target → replicas scale up → queue drains.*

How it's wired: the stack is Prometheus-Operator based, so scraping is via a
**ServiceMonitor** (`k8s/servicemonitor.yaml`, labeled `release: monitoring` so the
operator adopts it), not the `prometheus.io/*` annotations. The dashboard is a
ConfigMap labeled `grafana_dashboard=1` that Grafana's sidecar auto-imports.

## Layout

```
app/main.py          FastAPI mock-inference backend (real CPU burn, /metrics, probes)
Dockerfile           python:3.12-slim, non-root, small image
k8s/
  kind-cluster.yaml  1 control-plane + 3 capped workers
  namespace.yaml     serving namespace (tenant boundary)
  deployment.yaml    requests 200m/128Mi, limits 1000m/256Mi, probes, spread
  service.yaml       ClusterIP load-balancing across pods
  hpa.yaml           CPU-target autoscaler (2→20)
  limitrange.yaml    default bounds for the namespace
  resourcequota.yaml hard tenant cap (FinOps groundwork)
loadgen/loadgen.py   stdlib load generator (drives /work)
Makefile             full lifecycle
examples/            case-study library (one folder per experiment, see below)
```

## Case studies (`examples/`)

The operator companion to [`llm-serving-benchmarks/examples`](https://github.com/JasperNLiberty/llm-serving-benchmarks):
each folder varies one Kubernetes property and tells a four-beat story
(`hypothesis` → evidence → `analysis` → business `story`), seeded with real
measurements from this cluster.

| # | Experiment | Decision it informs |
|---|---|---|
| [01](examples/01-autoscaling-vs-static/) | autoscaling vs a static fleet | autoscale to the demand curve (now *built*) |
| [02](examples/02-bin-packing-and-quotas/) | pod requests + governance | right-size requests; cap tenants with quotas |
| [03](examples/03-the-autoscaler-trap/) | how load is distributed | fix routing/signal before buying capacity |
| [04](examples/04-bin-packing-strategy/) | scheduler scoring: spread vs pack | pack the stateless tier for cost; spread the critical |

See [`examples/README.md`](examples/README.md) for the workflow and roadmap.

## Load testing: drive it from *inside* the cluster

```bash
make load-incluster   # Job hits the Service DNS; kube-proxy load-balances
```

**`kubectl port-forward svc/...` does NOT load-balance** — it funnels every
request to a *single* backing pod. A port-forward load run hit 1 pod (1491 jobs,
the rest 0) at 6.7 req/s, yet the HPA still scaled to 10 because it averages CPU
across pods — it scaled *uselessly* (9 idle replicas) and throughput never moved.
You can't autoscale your way out of a load-distribution bug.

Driving the same load from an in-cluster Job (`k8s/loadgen-job.yaml`, hitting
`mock-backend.serving.svc.cluster.local`) spread evenly across 11 pods (711–1085
jobs each) at ~62 req/s (~9×), and the HPA scaled 6→20 for the right reason.
Capstone: it *wanted* 20 but only ~11 fit on ~6 allocatable cores → the rest went
`Pending` and throughput plateaued — the exact point where **pod** autoscaling
hits node capacity and **cluster** autoscaling (cloud-only) would add machines.

## Notes / tradeoffs

- **CPU limits cause throttling.** The 1000m limit lets a pod use a full core for
  real throughput, while the 200m request keeps packing dense. In some production
  setups CPU limits are dropped entirely to avoid throttling; kept here for clarity.
- **GIL.** The burn loop hashes a >2KB buffer with `sha256`, which releases the
  GIL each update, so worker threads genuinely use multiple cores.

## Roadmap

- [x] **Observability** — Prometheus + Grafana (kube-prometheus-stack), traffic +
      scaling dashboard, k9s. See *Monitoring* above.
- [ ] **Module 4.3** — autoscaled-vs-flat cost model under a diurnal curve, from
      measured per-replica unit economics.
- [ ] **KEDA** — scale on `work_queued` (queue depth) instead of CPU.
- [ ] **Module 2.4 / FinOps** — Kubecost/OpenCost cost-per-model/-tenant dashboards.
- [ ] Canary / blue-green model rollouts; graceful drain.
- [ ] Helm/Kustomize packaging; optional ArgoCD (GitOps).
