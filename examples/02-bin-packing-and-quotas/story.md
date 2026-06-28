# Experiment 02 — The Business Story

*A hypothetical to make the numbers matter. Fictional company; the data is real (see [analysis.md](analysis.md)).*

## The company
**Junction** runs an internal AI platform: a dozen product teams each ship their own
inference microservices onto one **shared** Kubernetes cluster. Two recurring fires:
(1) the cluster keeps filling up and nobody can tell whether it's "really full" or
just badly packed, and (2) one team's runaway rollout occasionally starves everyone
else. FinOps wants a per-team cost cap; SRE wants nodes packed efficiently before
buying more.

## The problem / the decision on the table
**How do we fit more services per node *and* guarantee no single team can hog the
cluster — without hand-policing every Deployment?** Right now most teams either set no
resource requests (so the scheduler can't pack safely) or copy-paste a giant request
"to be safe" (so nodes look full at 30% real usage).

## What the experiment tells them
`requests` are the currency the scheduler packs on, and governance is two cheap
objects:
- **Right-size requests and you pack denser.** At 200m/pod the scheduler fit **9 pods
  per worker**; a padded 500m request would fit only 3–4 — the same hardware holds
  **~2.5× more** services purely from honest requests.
- **The cluster tells you which problem you have.** Overflow pods sit `Pending` with
  `Insufficient cpu` (out of room → time to add nodes); over-budget pods get
  `FailedCreate: exceeded quota` (that *team* is over budget → not a capacity problem).

![pending vs running under over-subscription](screenshots/02-panel-pending.png)

- **A `ResourceQuota` per namespace = a per-team core budget**, enforced at admission
  so a bad rollout is rejected instantly instead of evicting its neighbors. A
  `LimitRange` sets defaults so a team that forgets to set requests can't run unbounded.

## The recommendation
> **Make every namespace a tenant: a `LimitRange` for sane defaults (nothing
> unbounded) and a `ResourceQuota` for the team's core/RAM budget — and right-size
> `requests` to the real working set.** Junction can host ~2.5× the services per node
> and turn "the cluster is full" into a precise, per-team, dollar-attributable signal
> (the same quota becomes the FinOps showback boundary — see roadmap study 06).

## The one-sentence executive summary
> On shared infrastructure, honest `requests` plus a per-namespace `LimitRange` +
> `ResourceQuota` are what convert "the cluster feels full" into "team X is at 80% of
> its 4-core budget" — packing ~2.5× denser while making over-subscription a governed,
> attributable event instead of an outage.
