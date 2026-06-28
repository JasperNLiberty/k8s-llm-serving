# Examples — Orchestration Case Studies

Each subdirectory here is **one self-contained experiment**: a single Kubernetes
property is varied (autoscaling on/off, pod resource requests, load distribution)
while everything else is held constant. Every experiment tells the same four-beat
story, so it reads like a case study and converts directly into a blog post.

This is the **operator** companion to [`llm-serving-benchmarks/examples`](https://github.com/JasperNLiberty/llm-serving-benchmarks):
the benchmarks **identified the decisions** (autoscale to the demand curve,
right-size per task); here we **build the systems that act on them** and measure
the result. Where the benchmark studies metered a single gateway, these meter a
*fleet* under a real Kubernetes control plane.

> **Honest framing.** Everything runs on one M1 Max via `kind` (see the repo
> [README](../README.md)). The HPA control loop, scheduler, requests/limits, and
> kube-proxy load-balancing are **real and transfer 1:1 to production**; the
> "fleet" is bounded by one host's cores. We measure the unit and the mechanics;
> the physical scale is what a cloud cluster would extend.

## Anatomy of an experiment

```
NN-short-name/
  hypothesis.md     # the one variable, the prediction, exact commands, the metering trail
  analysis.md       # the evidence (real kubectl output + Grafana panels) + verdict
  story.md          # a hypothetical company, its problem, and the decision this informs
  screenshots/      # Grafana panels + terminal captures (named, time-pinned, never overwritten)
```

| File | Beat | Blog-post role |
|---|---|---|
| `hypothesis.md` | *What & why* | the setup / intro |
| `screenshots/` | *Evidence* | the figures |
| `analysis.md` | *What it means* | the body |
| `story.md` | *So what* | the takeaway / call to action |

## The workflow (how to run one)

1. **Write `hypothesis.md` first.** State the one variable, the controls, the
   prediction, the exact commands, and **how the data flows** (loadgen → Service →
   pods → `/metrics` → ServiceMonitor → Prometheus → which Grafana panel; control
   plane → metrics-server/kube-state-metrics → HPA / panels). Name the evidence you
   intend to capture and say what each will prove or disprove.
2. **Bring the stack up** (from the repo root):
   ```sh
   make up            # colima + kind + metrics-server + build/load + deploy
   make monitoring-up # Prometheus + Grafana + dashboard
   make grafana       # http://localhost:3000  (admin / admin), dashboard "k8s-llm-serving"
   ```
3. **Run the experiment and pin the time window.** Record the start time, drive
   load **from inside the cluster** (`make load-incluster` — kube-proxy
   load-balances; a host `port-forward` funnels to ONE pod, see study 03), record
   the end, then capture Grafana for *exactly that window* so the panel can't drift.
   Capture terminal evidence too:
   ```sh
   kubectl -n serving get hpa,pods -o wide          # scaling + placement
   kubectl get nodes -o custom-columns=...           # allocatable (capping)
   curl .../api/v1/query?query=work_jobs_total       # per-pod distribution
   ```
4. **Write `analysis.md`.** Embed each exhibit, explain what the curve/output *is*,
   and give the verdict against the hypothesis (supported / disproved / surprised).
5. **Write `story.md`.** Wrap it in a concrete business decision in dollars/latency/risk.

## Evidence conventions

- **Two kinds of evidence:** live **Grafana panels** (`NN-panel-<name>.png` from the
  `k8s-llm-serving` dashboard) and **terminal captures** (`kubectl`/PromQL output,
  saved as `.txt` or fenced directly in `analysis.md`). k8s state is mostly textual,
  so terminal output is first-class evidence here, not an afterthought.
- **Time-pinned.** Capture Grafana with an explicit window matching the run so
  re-runs don't clobber a different experiment's evidence.
- **One folder per experiment.** Never share a `screenshots/` folder across studies.
- **Capture tool:** [`tools/capture.py`](../tools/capture.py) (headless Chromium via
  Playwright — no image-renderer plugin, which has no darwin-arm64 build). One-time
  `make capture-setup`; Grafana must allow anonymous viewing (`make monitoring-up`
  sets `auth.anonymous=Viewer`). Then `make capture FROM=<ms> TO=<ms> DIR=<...>
  PREFIX=NN- PANELS=<ids>`. Panel ids: 2 throughput, 3 queue, 4 latency, 6 replicas,
  7 cpu, 8 pods-per-node, 9 pending.

## Index

| # | Experiment | Variable | Decision it informs |
|---|---|---|---|
| 01 | [autoscaling-vs-static](01-autoscaling-vs-static/) | HPA on vs a static fleet | autoscale to the demand curve (now *built*) |
| 02 | [bin-packing-and-quotas](02-bin-packing-and-quotas/) | pod resource requests + governance | right-size requests; cap tenants with quotas |
| 03 | [the-autoscaler-trap](03-the-autoscaler-trap/) | how load is distributed | fix routing before scaling; scale on the right signal |
| 04 | [bin-packing-strategy](04-bin-packing-strategy/) | scheduler scoring: spread vs pack | pack the stateless tier for cost; spread the critical one |

Together they cover what an operator actually owns: **elasticity** (01),
**density & governance** (02), **the failure modes that make autoscaling lie** (03),
and **the placement strategy that trades cost against resilience** (04).

### Roadmap (next studies)
- **05 — autoscaled-vs-flat cost** (Module 4.3): per-replica unit economics × the
  diurnal curve → dollars saved by tracking demand vs provisioning for peak.
- **06 — queue-depth scaling (KEDA):** scale on `work_queued` instead of CPU — the
  LLM-native signal.
- **07 — FinOps showback** (Module 2.4): Kubecost cost-per-tenant from the quotas in study 02.

See [`_TEMPLATE/`](_TEMPLATE/) to start a new one.
