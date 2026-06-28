# Experiment 04 — The Business Story

*A hypothetical to make the numbers matter. Fictional company; the data is real (see [analysis.md](analysis.md)).*

## The company
**Cirrus** runs its inference fleet on cloud VMs, and **every node is a line item**.
Their platform lead notices the cluster is only ~55% utilised — pods are spread thin
across many nodes, each node half-empty — and wants to **pack tighter and switch off
the nodes that frees up** to cut the bill. The SRE pushes back: "pack everything onto
fewer machines and one failure takes out half our capacity."

## The problem / the decision on the table
**Should we tell the scheduler to bin-pack (`MostAllocated`) to consolidate onto fewer
nodes and cut cost — or keep the default spread (`LeastAllocated`) for resilience?**
First they have to even understand *why* the cluster spreads — they assumed packing
was the default. It isn't.

## What the experiment tells them
The same 12 pods land completely differently depending on one scheduler setting:

```
default (spread):  4 / 4 / 4   — all 3 nodes half-full
bin-packer (pack): 9 / 3 / 0   — 2 nodes used, 1 completely free
```

![pods per node, spread vs pack](screenshots/04-pods-per-node.png)

- **The savings are real:** packing emptied an entire node. With a cluster-autoscaler,
  that idle node **scales away** → you stop paying for it. Across a big fleet,
  `MostAllocated` is how you push utilisation up and node count (cost) down.
- **The risk is also real:** packed, losing the busy node drops **9 of 12 pods (75%)**
  vs **4 (33%)** when spread — and there's no half-empty headroom to absorb a traffic
  spike; tight-packed nodes are already full.
- **It's not one switch:** turning on `MostAllocated` did nothing until two other
  default plugins (`PodTopologySpread`, `NodeResourcesBalancedAllocation`) were
  disabled. Knowing the scheduler is a *stack of scoring plugins* is the actual skill.

## The recommendation
> **Bin-pack to cut cost, but not blindly.** Switch the batch/stateless tier to
> `MostAllocated` so freed nodes scale away — and protect against the blast-radius by
> keeping anti-affinity / `topologySpreadConstraints` on the *critical* replicas and a
> small headroom buffer. Pack the cattle, spread the crown jewels. Cirrus gets most of
> the utilisation win without making a single node failure an outage.

## The one-sentence executive summary
> Kubernetes spreads by default (`LeastAllocated`); flipping the scheduler to
> `MostAllocated` bin-packs pods onto fewer nodes — directly trading **resilience and
> burst headroom for a lower node count (cost)** — so pack the stateless tier to save
> money, but keep your critical replicas spread.
