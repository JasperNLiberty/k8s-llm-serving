# Experiment 01 — The Business Story

*A hypothetical to make the numbers matter. Fictional company; the data is real (see [analysis.md](analysis.md)).*

## The company
**Helio** runs a consumer AI app with strongly **diurnal** traffic — quiet
overnight, a sharp midday peak. In the benchmark study ([exp 02](https://github.com/JasperNLiberty/llm-serving-benchmarks/tree/main/examples/02-traffic-and-capacity))
they learned that latency and $/token trade off directly against utilization, and
that **no static fleet size fits a time-varying curve**. The verdict there was a
recommendation: *autoscale to the demand curve.* This is Helio actually building it.

## The problem / the decision on the table
Product still wants the tight latency SLA; Finance still wants utilization up. The
platform team has to turn "autoscale" from a slide into a running system — and prove
it does what the benchmark promised: **add capacity exactly when load arrives, and
give it back the moment it leaves.**

## What the experiment tells them
It works, and you can watch it happen. Under a rising load the HPA stepped the fleet
**6 → 10 → 14 → 18 → 20** and throughput climbed with it (**~19 → ~62 req/s**); when
the load stopped, it returned to a **2-replica floor** at near-zero CPU.

![replicas tracking load](screenshots/01-panel-replicas.png)

The contrast that matters to Finance: a fleet statically sized for the **peak** would
be running **18 idle pods every night**; sized for the **average** it would queue
and blow the SLA every midday. The autoscaler is the only design that gives Product
the peak headroom *and* Finance the idle economy — the same dollars, spent only when
they earn throughput.

One caveat the run also made honest: the HPA wanted 20 pods but the cluster could
only fit ~11 before pods went `Pending`. **Pod** autoscaling tracks demand up to the
**capacity of the nodes you have**; past that you need cluster autoscaling to add
machines. Helio's floor-and-ceiling HPA is correct; their *ceiling* must be matched
by a node pool that can actually hold it.

## The recommendation
> **Run the HPA with a baseline floor (minReplicas) for the trough and a burst
> ceiling (maxReplicas) for the peak — and back the ceiling with a node group that
> can schedule it.** The idle-pod cost a static-for-peak fleet would pay at 3am *is*
> the autoscaling budget; tracking the curve captures peak-time efficiency without
> paying for idle capacity the other 20 hours.

## The one-sentence executive summary
> For diurnal traffic the answer isn't a bigger or a cheaper fleet — it's an
> **elastic** one: an HPA that adds replicas as load arrives and releases them when
> it leaves, turning the benchmark's "autoscale" recommendation into measured
> 3×-throughput-on-demand with a 2-pod idle floor.
