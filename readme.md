# 🛡️ Zero-Trust Admission Controller (ZTAC) for Kubernetes (AKS)

A **Kubernetes Validating Admission Webhook** implemented in **Python (Flask)** that enforces **Zero-Trust security rules** before pods are created.

## 📋 Prerequisites

- Azure Kubernetes Service (AKS) cluster
- Azure Container Registry (ACR)
- `kubectl` configured for your AKS cluster
- `docker` CLI
- `openssl` for certificate generation

## 🚀 Deployment Steps

### 1. Build and Push Docker Image

With the Dockerfile available in the directory, build the Docker image for the webhook server with defined zero-trust rules:

```bash
docker build -t <your-acr>.azurecr.io/ztac-webhook:latest .
docker push <your-acr>.azurecr.io/ztac-webhook:latest
```

Login to ACR if needed:
```bash
az acr login --name <YOUR_ACR>
```

### 2. Generate TLS Certificates

Kubernetes webhooks require TLS with SAN (Subject Alternative Name) matching the service DNS:

```bash
openssl req -x509 -newkey rsa:4096 -sha256 -days 365 -nodes \
  -keyout tls.key \
  -out tls.crt \
  -subj "/CN=ztac-webhook.ztac-system.svc" \
  -addext "subjectAltName = DNS:ztac-webhook.ztac-system.svc"
```

Create the namespace and secret in Kubernetes:

```bash
kubectl create namespace ztac-system

kubectl create secret tls ztac-tls \
  --cert=tls.crt \
  --key=tls.key \
  -n ztac-system
```

### 3. Deploy Webhook (Deployment + Service)

Apply the manifests to deploy the webhook into namespace:

```bash
kubectl apply -f manifests/deployment.yaml -n ztac-system
kubectl apply -f manifests/service.yaml -n ztac-system
```

Confirm the pod is running:

```bash
kubectl get pods -n ztac-system
```

### 4. Configure Validating Webhook with CA Bundle

Base64 encode the TLS certificate:

```bash
cat tls.crt | base64 -w0
```

Copy the output and paste it into `manifests/validatingwebhook.yaml`, replacing:

```yaml
caBundle: <BASE64_CA_CERT>
```

Apply the webhook configuration which is cluster-scoped:

```bash
kubectl apply -f manifests/validatingwebhook.yaml
```

Verify the webhook is registered:

```bash
kubectl get validatingwebhookconfigurations
```

### 5. Test Pod Admissions

Test the webhook by attempting to create pods that should be denied:

```bash
kubectl apply -f sample-testing/pod-deny-image.yaml -n ztac-system
kubectl apply -f sample-testing/pod-deny-netpol.yaml -n ztac-system
```

Test with an allowed pod:

```bash
kubectl apply -f sample-testing/pod-allow.yaml -n ztac-system
```

## 🔄 How It Works

The admission controller enforces zero-trust policies through the following flow:

```
kubectl apply → kube-apiserver → ValidatingWebhook (ZTAC) → ALLOW / DENY
```

**Security Rules Enforced:**
- ✅ Only allows images from trusted registries
- ✅ Requires `environment` label on all pods

## 🧹 Cleanup

To remove all resources:

```bash
kubectl delete ns ztac-system
kubectl delete validatingwebhookconfigurations ztac-webhook
```