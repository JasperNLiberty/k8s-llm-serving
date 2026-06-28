# Evidence — Experiment 02

**Captured** (embedded in [`../analysis.md`](../analysis.md)):

| file | dashboard panel | shows |
|---|---|---|
| `02-panel-pending.png` | "Pending pods (cluster-autoscaler trigger)" | running→27, pending→13 |
| `02-panel-pods-per-node.png` | "Pods per node" | 9 per worker (even packing) |

Terminal evidence (node allocatable, the `Pending` reason, the quota `FailedCreate`)
is embedded in `analysis.md`. To regenerate the raw captures:

```sh
kubectl get nodes -o custom-columns='NODE:.metadata.name,CAP:.status.capacity.cpu,ALLOC:.status.allocatable.cpu'
kubectl -n serving scale deployment mock-backend --replicas=40   # (delete HPA + raise quota first)
kubectl -n serving get pods -o wide
kubectl -n serving describe pod <a-pending-pod> | grep -A3 Events
kubectl -n serving get events | grep quota
```

## Reproduce the panels
```sh
make grafana &
S=$(($(date +%s)*1000))
kubectl -n serving delete hpa mock-backend
kubectl -n serving patch resourcequota tenant-quota --type=merge \
  -p '{"spec":{"hard":{"limits.cpu":"50","requests.cpu":"12","pods":"60"}}}'
kubectl -n serving scale deployment mock-backend --replicas=40; sleep 40
E=$(($(date +%s)*1000))
make capture FROM=$((S-30000)) TO=$((E+15000)) \
  DIR=examples/02-bin-packing-and-quotas/screenshots PREFIX=02- PANELS=9,8
# restore: kubectl apply -f k8s/resourcequota.yaml -f k8s/deployment.yaml -f k8s/hpa.yaml
```
