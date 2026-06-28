# Experiment 01 — Analysis

**Run:** 2026-06-20, kind 1+3 (~2 allocatable CPU/worker), `mock-backend` requests
200m / limits 1000m, in-cluster load Job (32 concurrent, `/work?ms=150`, 180 s).
HPA min 2 / max 20, CPU target 50%. Grafana window pinned to the run.

## Verdict
> **Supported.** The HPA tracked the demand curve: idle it held the floor at 2
> replicas (~0–1% CPU); under load it scaled **6 → 10 → 14 → 18 → 20** in ~85 s and
> **throughput rose with it, ~19 → ~62 req/s**; when load stopped it scaled back to
> 2. No static replica count delivers both the idle economy and the peak throughput.

## Evidence — the scale-up curve (terminal capture)

```
t        replicas  running  req/s   queued
17s      6         7        18.9    27
34s      10        11       34.3    21
51s      14        12       47.8    22
68s      18        12       55.4    27
85s      20        12       60.9    19
102s     20        12       61.7    27
...      20        12       61.x    ~25
170s     20        11       55.2    0     <- load draining
```

**What you're looking at:** the HPA's `replicas` field, pods actually `Running`, the
fleet's req/s, and total queue depth, sampled every ~17 s during the run.
**What it means:** as queue depth and CPU rose, the control loop added replicas in
steps, and **each step bought throughput** (19 → 62 req/s). This is the loop exp 02
of the benchmarks said Helio needed — now running, not hypothesized.
**Vs hypothesis:** matches beats 1–3 exactly (floor when idle, climb under load,
return to floor after).

### Idle holds the floor
With no traffic the HPA sits at **minReplicas=2** and per-pod CPU is ~0–1%. A fleet
statically sized for the peak (20 pods) would be running **18 idle pods** here — the
exact waste a static-for-peak design pays all night.

### The honest ceiling (where elasticity meets physics)
The HPA *wanted* 20 but only **~11 pods were ever `Running`** — the rest sat
`Pending` because 20 × 200m exceeds the ~6 allocatable cores. Throughput therefore
plateaued at ~62 req/s. The **pod** autoscaler did its job; it hit the **node**
capacity wall, which is exactly where cluster autoscaling (adding machines, cloud-only)
takes over. See [study 02](../02-bin-packing-and-quotas/) and [study 03](../03-the-autoscaler-trap/).

## Evidence — Grafana panels

### Replicas: the HPA tracks the load
![replicas current vs max vs available](screenshots/01-panel-replicas.png)

**What you're looking at:** green `current` (HPA desired replicas), yellow `max`
(the ceiling, 20), blue `available` (pods actually Running).
**What it means:** `current` climbs 3→20 as load arrives — but `available` plateaus
at **11**, because 20 × 200m exceeds the ~6 allocatable cores. The gap between the
green and blue lines *is* the node-capacity wall, drawn live.

### Throughput rises with the working replicas
![throughput](screenshots/01-panel-throughput.png)

**What it means:** req/s climbs alongside the *available* pods and plateaus when they
do — throughput is bounded by pods doing work, not by the HPA's desired count.

### Queue depth: fills, then drains
![queue depth & inflight](screenshots/01-panel-queue.png)

**What it means:** the backlog spikes at load onset and drains as replicas come
online — the autoscaler catching up to demand.

## Numbers
| metric | value |
|---|---|
| idle replicas (floor) | 2 |
| peak replicas desired / running | 20 / ~11 (node-capacity capped) |
| throughput, start → peak | ~19 → ~62 req/s (~3.3×) |
| scale-up time (2→20 desired) | ~85 s |
| requests served / errors | 10,185 / 0 |

## Caveats
- Single M1 via kind: the HPA control loop, metrics plumbing, and scale events are
  real and transfer 1:1; the absolute throughput is host-bounded.
- This study shows the **mechanism**. The **dollar** comparison (autoscaled vs
  static-for-peak vs static-for-average over a diurnal curve) is the next study
  (Module 4.3) — it monetizes the idle-pod waste quantified here.
- The scale-down stabilization window is 60 s (`hpa.yaml`) to avoid flapping, so the
  return to the floor lags the load drop by ~1 min by design.
