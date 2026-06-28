# Experiment NN — <title>

## The one variable
We change **<X>** and hold everything else constant (<list the controls: image,
requests/limits, node capping, load shape, …>).

## Question
<The single question this experiment answers.>

## Hypothesis / prediction
<What we expect to see, and why — the mechanism. Be specific enough to be wrong.>

## How it runs
- Cluster: `kind` (1 control-plane + 3 workers, `system-reserved: cpu=8` → ~2 allocatable each)
- Backend: `mock-backend` (CPU-burn `/work?ms=`), requests `<r>` / limits `<l>`
- Load: `<exact make load-incluster / kubectl command>`
- Control plane: HPA `<target>`, metrics-server, kube-state-metrics

## How the data is metered (the trail to the evidence)
loadgen → **Service** `mock-backend` (kube-proxy LB) → backend pods → `/metrics`
(`work_*`) → **ServiceMonitor** → Prometheus → Grafana panel **<panel>** plots
`<promql>`. Control plane: `<kubectl ...>` / kube-state-metrics `<metric>`.

## Evidence I will capture, and what each decides
| Evidence | Shows | Supports hypothesis if… | Disproves if… |
|---|---|---|---|
| `NN-panel-<name>.png` | <Grafana panel> | <pattern> | <pattern> |
| `NN-<name>.txt` | <kubectl/PromQL output> | <pattern> | <pattern> |
