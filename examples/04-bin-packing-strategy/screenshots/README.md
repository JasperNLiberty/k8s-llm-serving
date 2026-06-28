# Evidence — Experiment 04

**Captured** (embedded/referenced in [`../analysis.md`](../analysis.md)):

| file | shows |
|---|---|
| `04-spread.txt` | default scheduler → 4/4/4 (even spread) |
| `04-packed.txt` | bin-packer (`MostAllocated`) → 9/3/0 (packed, one node empty) |
| `04-pods-per-node.png` | grouped bar chart of the two placements (the visual exhibit) |

The per-node counts (the `.txt` files) are the source data; `04-pods-per-node.png` is
rendered from them by `tools/plot_binpack.py` (a grouped bar chart — the right shape
for "where pods land," unlike a time-series).

## Reproduce
```sh
kubectl apply -f k8s/bin-packer-scheduler.yaml -f k8s/binpack-demo.yaml
# (optional: scale the HPA-managed mock-backend to 0 first to free cores)
kubectl -n serving scale deploy mock-backend-spread --replicas=12; sleep 30
kubectl -n serving get pods -l variant=spread -o wide | awk 'NR>1{print $7}' | sort | uniq -c   # ~4/4/4
kubectl -n serving scale deploy mock-backend-spread --replicas=0

kubectl -n serving scale deploy mock-backend-packed --replicas=12; sleep 30
kubectl -n serving get pods -l variant=packed -o wide | awk 'NR>1{print $7}' | sort | uniq -c   # ~9/3/0
kubectl -n serving scale deploy mock-backend-packed --replicas=0
```
