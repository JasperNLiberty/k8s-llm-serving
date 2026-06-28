CLUSTER := k8s-llm-serving
IMAGE   := mock-backend:dev
NS      := serving

.PHONY: help vm-up cluster-up image deploy up metrics-server load pods watch hpa down vm-down monitoring-up grafana prometheus k9s

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
	  awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n",$$1,$$2}'

vm-up:           ## start the Colima VM (the physical ceiling for the whole cluster)
	colima start --cpu 10 --memory 24 --disk 60

cluster-up:      ## create the kind cluster (1 control-plane + 3 capped workers)
	kind create cluster --config k8s/kind-cluster.yaml

metrics-server:  ## install metrics-server (HPA needs it); patch for kind's self-signed certs
	kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
	kubectl -n kube-system patch deployment metrics-server --type=json \
	  -p '[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
	kubectl -n kube-system rollout status deployment metrics-server

image:           ## build the backend image and load it into the kind cluster
	docker build -t $(IMAGE) .
	kind load docker-image $(IMAGE) --name $(CLUSTER)

deploy:          ## apply all manifests
	kubectl apply -f k8s/namespace.yaml
	kubectl apply -f k8s/limitrange.yaml
	kubectl apply -f k8s/resourcequota.yaml
	kubectl apply -f k8s/deployment.yaml
	kubectl apply -f k8s/service.yaml
	kubectl apply -f k8s/hpa.yaml
	kubectl apply -f k8s/servicemonitor.yaml
	kubectl -n $(NS) rollout status deployment mock-backend

up: vm-up cluster-up metrics-server image deploy  ## full bring-up from nothing

monitoring-up:   ## install Prometheus+Grafana (kube-prometheus-stack) + the dashboard
	helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
	helm repo update
	helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
	  -n monitoring --create-namespace \
	  --set alertmanager.enabled=false --set grafana.adminPassword=admin \
	  --set prometheus.prometheusSpec.retention=2h \
	  --set 'grafana.grafana\.ini.auth\.anonymous.enabled=true' \
	  --set 'grafana.grafana\.ini.auth\.anonymous.org_role=Viewer'
	kubectl -n monitoring create configmap mock-backend-dashboard \
	  --from-file=k8s/grafana-dashboard.json --dry-run=client -o yaml | kubectl apply -f -
	kubectl -n monitoring label configmap mock-backend-dashboard grafana_dashboard=1 --overwrite
	kubectl -n monitoring rollout status deploy/monitoring-grafana

grafana:         ## open Grafana at http://localhost:3000  (admin / admin)
	@echo "Grafana -> http://localhost:3000  (admin / admin); dashboard 'k8s-llm-serving'"
	kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80

prometheus:      ## open Prometheus at http://localhost:9090
	kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090

k9s:             ## live terminal UI (start in the serving namespace)
	k9s -n $(NS)

capture-setup:   ## one-time: venv + Playwright/Chromium for Grafana panel capture
	python3 -m venv .venv
	./.venv/bin/pip install playwright
	./.venv/bin/playwright install chromium

# Capture Grafana panels for a case study. Drive load yourself, note the epoch-ms
# window, then e.g.:
#   make capture FROM=<ms> TO=<ms> DIR=examples/01-.../screenshots PREFIX=01- PANELS=6,2,3
capture:         ## capture dashboard panels (needs FROM/TO/DIR/PREFIX/PANELS; Grafana on :3000)
	./.venv/bin/python tools/capture.py --from $(FROM) --to $(TO) \
	  --out-dir $(DIR) --prefix $(PREFIX) --panels $(PANELS)

forward:         ## port-forward the Service to localhost:8000 (run in its own terminal)
	kubectl -n $(NS) port-forward svc/mock-backend 8000:80

load:            ## drive load via port-forward (NOTE: funnels to ONE pod; use load-incluster for real LB)
	python3 loadgen/loadgen.py --concurrency $(or $(CONC),12) --ms $(or $(MS),100) --duration $(or $(DUR),180)

load-incluster:  ## drive load from inside the cluster (kube-proxy load-balances across pods)
	kubectl -n $(NS) create configmap loadgen-script --from-file=loadgen.py=loadgen/loadgen.py \
	  --dry-run=client -o yaml | kubectl apply -f -
	kubectl -n $(NS) delete job loadgen --ignore-not-found
	kubectl apply -f k8s/loadgen-job.yaml
	kubectl -n $(NS) logs -f job/loadgen

pods:            ## show pods with their node placement (see bin-packing)
	kubectl -n $(NS) get pods -o wide

watch:           ## live view of HPA + pods during a load run
	watch -n 2 'kubectl -n $(NS) get hpa,pods -o wide'

hpa:             ## describe the HPA (scale decisions + events)
	kubectl -n $(NS) describe hpa mock-backend

nodes:           ## node allocatable CPU (confirms the system-reserved capping)
	kubectl get nodes -o custom-columns='NODE:.metadata.name,ALLOC_CPU:.status.allocatable.cpu,CAP_CPU:.status.capacity.cpu'

down:            ## delete the kind cluster
	kind delete cluster --name $(CLUSTER)

vm-down:         ## stop the Colima VM
	colima stop
