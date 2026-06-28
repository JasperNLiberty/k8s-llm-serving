# Experiment 04 — Analysis

**Run:** 2026-06-24, kind 1+3 (~2 allocatable CPU/worker), 12 pods at 200m requests,
no `topologySpreadConstraint` on either deployment. Default scheduler
(`LeastAllocated`) vs second `bin-packer` scheduler (`MostAllocated`, with
`PodTopologySpread` + `NodeResourcesBalancedAllocation` score plugins disabled).

## Verdict
> **Supported — including the catch.** The *default* scheduler **spread** the 12 pods
> evenly (**4 / 4 / 4**); the `MostAllocated` bin-packer **packed** them (**9 / 3 / 0**)
> — one worker filled to capacity, the next took the remainder, the third stayed
> empty. And `MostAllocated` only worked **after** disabling two competing
> spread-favouring score plugins; with them on, it also produced 4/4/4.

## Evidence — where the pods landed (the decisive view)

Same 12 pods, same requests, same cluster. Only the scheduler differs:

```
DEFAULT scheduler (LeastAllocated → spread)      bin-packer (MostAllocated → pack)
  worker    4                                      worker    9   <- filled to capacity
  worker2   4                                      worker2   3   <- remainder
  worker3   4                                      worker3   0   <- untouched
```

**What you're looking at:** a count of the 12 pods per worker node, under each scheduler.
**What it means:** `LeastAllocated` scores the *emptiest* node highest, so each new pod
goes to whichever node is currently least full → even 4/4/4. `MostAllocated` scores
the *fullest* node highest, so pods pile onto one worker until it can't fit another
(≈9 × 200m ≈ its allocatable), then spill to the next → 9/3/0.
**Vs hypothesis:** exact match, including which node empties.

## Evidence — placement, side by side
![pods per node: spread vs pack](screenshots/04-pods-per-node.png)

**What you're looking at:** the measured per-node counts as bars — blue = default
scheduler, orange = bin-packer. Blue is flat at **4/4/4**; orange is **9/3/0**, with
`worker3` left completely empty.
**What it means:** spreading uses all three nodes evenly; packing consolidates onto two
and frees the third — a node a cluster-autoscaler could then remove. *(Chart rendered
from the counts above via `tools/plot_binpack.py`.)*

## The catch (why naive MostAllocated didn't pack)

`MostAllocated` is a *score*, and it competes with the scheduler's other default score
plugins. Two of them favour spreading and outvoted it on the first try (12 pods →
4/4/4 even with `MostAllocated` set):

- **`NodeResourcesBalancedAllocation`** — rewards nodes whose CPU/mem usage is balanced.
- **`PodTopologySpread`** — applies *system-default* spread constraints across
  `kubernetes.io/hostname` even when the pod declares none.

Disabling both in the bin-packer profile let `MostAllocated` dominate → 9/3/0. **Lesson:
a scheduler "strategy" is the *sum* of its enabled plugins, not one switch.**

## Numbers
| metric | default (LeastAllocated) | bin-packer (MostAllocated) |
|---|---|---|
| placement of 12 pods | 4 / 4 / 4 | 9 / 3 / 0 |
| nodes used | 3 of 3 | 2 of 3 (one left free) |
| failure blast radius (lose the busiest node) | 4 pods (33%) | 9 pods (75%) |
| spare node for a burst / drain | none (all balanced) | a whole empty worker |

## Caveats
- Single M1 via kind; the scheduler, profiles, and plugin behaviour are real and
  transfer 1:1. Node "capacity" (~9 pods) is set by our `system-reserved` capping.
- Packing here is measured in **pod count** because every pod has equal requests; the
  scheduler actually packs on **requested CPU/mem**, not pod count.
- `MostAllocated` here is a *second* scheduler (the standard "multiple schedulers"
  pattern) so the default behaviour is untouched. In production you'd more often set
  the strategy on the *cluster's* scheduler via `KubeSchedulerConfiguration`.
- This is the honest, isolated demonstration of the scheduler strategy that
  [study 02](../02-bin-packing-and-quotas/) referred to loosely as "bin-packing" —
  study 02 actually showed capacity/`Pending` (the *filter* phase) plus spreading.
