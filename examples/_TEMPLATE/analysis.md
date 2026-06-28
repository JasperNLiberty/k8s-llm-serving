# Experiment NN — Analysis

**Run:** <date>, kind 1+3 (~2 allocatable CPU/worker), `mock-backend` requests
`<r>`/limits `<l>`, `<load>`. Grafana window pinned to the run.

## Verdict
> **<Supported / Disproved / Surprised>.** <one-sentence result with the headline number.>

## Evidence

### <Figure 1 title>
![<alt>](screenshots/NN-....png)

**What you're looking at:** <axes, lines, units — or the kubectl columns.>
**What it means:** <the mechanism the curve/output reveals.>
**Vs hypothesis:** <does it match? where did it differ?>

### <Figure 2 / terminal capture>
```
<real kubectl / PromQL output>
```

<repeat>

## Numbers
| metric | value |
|---|---|
| … | … |

## Caveats
- Single M1 via kind; the control-plane mechanics are real, the physical fleet is host-bounded.
- <other measurement limits>
