# Experiment 03 — The Business Story

*A hypothetical to make the numbers matter. Fictional company; the data is real (see [analysis.md](analysis.md)).*

## The company
**Borealis** ships an AI feature that got slow under launch traffic. The on-call
engineer enabled the HPA, re-ran their load test, and watched the replica count
climb from 2 to 10 — "autoscaling is working." But users were still slow, and the
cloud bill went **up**, not the latency **down**. Leadership wants to know why they're
paying for 10 pods and getting the throughput of one.

## The problem / the decision on the table
**Is the autoscaler broken, is the cluster too small, or is something else wrong?**
The instinct is to raise `maxReplicas` and add nodes — spend more. Before signing off
on a bigger cluster, the platform team needs to know whether the replicas they're
already paying for are doing any work.

## What the experiment tells them
The replica count was lying. Their load test drove traffic through a host
`port-forward`, which **funnels every request to a single pod** — so 9 of the 10
replicas the HPA spun up never received a request. The HPA scaled anyway because it
watches *average* CPU, and one saturated pod hidden behind nine idle ones averages
out to exactly its target. **More pods, same throughput, bigger bill.**

![replicas climb 2→10](screenshots/03-panel-replicas.png)
![throughput stays flat at ~6.6 req/s](screenshots/03-panel-throughput.png)

*Same window, same run: the HPA scaled the fleet 2→10 while throughput never moved
off ~6.6 req/s — every new replica sat idle behind the single pod the port-forward
was pinned to.*

Re-running the identical load through real cluster networking (so kube-proxy
load-balances) spread the work across all pods and threw **~9× the throughput** —
with no change to the cluster at all. The problem was never capacity; it was the
**load path** and the **scaling signal**.

## The recommendation
> **Before adding capacity, prove the capacity you have is being used:** check
> *per-pod* request rate, not just the replica count. Load-test through real cluster
> networking (an Ingress or in-cluster Job), and scale on a per-pod-saturation signal
> (queue depth) rather than cluster-average CPU, which masks a hot-spotted fleet.
> Borealis's fix cost **$0** — it was a routing-and-signal bug, not a capacity one.

## The one-sentence executive summary
> A rising replica count is not proof of scaling: if load is hot-spotted on one pod,
> the HPA will scale up on *average* CPU and your bill will rise while throughput
> stays flat — always verify per-pod distribution and scale on saturation, not
> averages, before buying more cluster.
