# DevOps Microservices Project

A small Flask-based e-commerce application for a Jenkins + Docker + Kubernetes + Prometheus/Grafana lab.

## Architecture
- `frontend`: browser UI; calls Product and Order services.
- `product-service`: product catalogue API; reads products from MySQL.
- `order-service`: creates and lists orders in MySQL and validates products through Product Service.
- `mysql`: persistent database.
- `functional-tests`: Selenium browser tests.
- `kubernetes`: Minikube deployment manifests.
- `Jenkinsfile`: CI/CD pipeline template.

## Local development (without Docker)
Start MySQL and create the database using `database/init.sql`. Then run each Flask service with its environment variables. The default local URLs are:
- Product API: `http://127.0.0.1:5001`
- Order API: `http://127.0.0.1:5002`
- Frontend: `http://127.0.0.1:5000`

## Build images
Replace `YOUR_DOCKERHUB_USERNAME` with your Docker Hub username:
```bash
docker build -t YOUR_DOCKERHUB_USERNAME/product-service:dev ./product-service
docker build -t YOUR_DOCKERHUB_USERNAME/order-service:dev ./order-service
docker build -t YOUR_DOCKERHUB_USERNAME/frontend:dev ./frontend
```

## Kubernetes
1. Edit `kubernetes/namespace.yml` only if you want a different namespace.
2. Set your Docker Hub image names in the three Deployment manifests.
3. Apply the manifests:
```bash
kubectl apply -f kubernetes/
kubectl get pods,svc,pvc -n devops-project
```
4. Wait for MySQL and the application Pods to become Ready:
```bash
kubectl rollout status deployment/mysql -n devops-project
kubectl rollout status deployment/product-service -n devops-project
kubectl rollout status deployment/order-service -n devops-project
kubectl rollout status deployment/frontend -n devops-project
```
5. Access the UI:
```bash
kubectl port-forward -n devops-project svc/frontend-service 8085:80
```
Open http://127.0.0.1:8085.

## Important configuration
- The manifests use a static hostPath PersistentVolume for a single-node Minikube lab. This is not production storage.
- Change the sample database password before any shared or public deployment.
- HPA requires Metrics Server: `minikube addons enable metrics-server`. CPU utilisation is relative to CPU requests.
- Jenkins needs Docker with the Compose plugin, kubectl, helm, a kubeconfig for the cluster, and the `dockerhub-credentials` credential.
- Set `DOCKERHUB_USER` in the Jenkinsfile. Deployment manifests are templates: the pipeline fills in the user and image tag, so do not `kubectl apply` them unedited.
- Functional tests run against a temporary Docker Compose stack before anything is deployed.

## Prometheus application metrics
Each Flask service exposes `/metrics`. Apply `kubernetes/servicemonitors.yml` after installing kube-prometheus-stack. The ServiceMonitor uses the common Helm release label `release: prometheus`; verify that label matches your Prometheus Operator configuration.

## Load testing
Install Locust and run:
```bash
python3 -m pip install locust
locust -f locustfile.py --host http://127.0.0.1:8085
```
Use the Locust UI to increase users gradually. Record actual results; do not fabricate performance measurements.

## Test endpoints
- `GET /health` on each service
- `GET /api/products` on Product Service
- `GET /api/orders` on Order Service
- Frontend UI at `/`
- `GET /metrics` on each Flask service
