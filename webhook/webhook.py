from flask import Flask, request, jsonify
from kubernetes import client, config
import ssl

app = Flask(__name__)

# Load K8s in-cluster authentication
config.load_incluster_config()


def namespace_policy_is_secure(namespace):
    """
    Validates:
    ✅ NetworkPolicy exists
    ✅ Has BOTH ingress and egress rules
    ❌ Blocks allow-all ingress or allow-all egress (default deny must be applied)
    """

    api = client.NetworkingV1Api()
    policies = api.list_namespaced_network_policy(namespace)

    found_secure_policy = False

    for policy in policies.items:
        has_ingress = bool(policy.spec.ingress)
        has_egress = bool(policy.spec.egress)

        if not (has_ingress and has_egress):
            continue

        # Check ingress does not allow *all* (empty ingress means allow all)
        for rule in policy.spec.ingress:
            if not rule.from_ or rule.from_ == [{}]:  # empty means allow all
                return False

        # Check egress does not allow *all* (empty egress means allow all)
        for rule in policy.spec.egress:
            if not rule.to or rule.to == [{}]:
                return False

        found_secure_policy = True

    return found_secure_policy


@app.route("/validate", methods=["POST"])
def validate():
    request_info = request.get_json()
    uid = request_info["request"]["uid"]
    pod = request_info["request"]["object"]
    namespace = request_info["request"]["namespace"]

    violations = []

    # ✅ Rule 1: Registry validation
    trusted_registries = ["testtech.azurecr.io"]
    for container in pod.get("spec", {}).get("containers", []):
        image = container.get("image", "")
        if not any(image.startswith(reg) for reg in trusted_registries):
            violations.append(f"Image {image} not from trusted registry")

    # ✅ Rule 2: Required label for tenancy
    labels = pod.get("metadata", {}).get("labels", {})
    if "environment" not in labels:
        violations.append("Pod missing required label: environment")

    # ✅ Rule 3: NetworkPolicy enforcement (multi-tenant isolation)
    if not namespace_policy_is_secure(namespace):
        violations.append(
            f"Namespace '{namespace}' does not enforce secure network isolation "
            "(requires NetworkPolicy with ingress + egress + deny-all default rules)."
        )

    allowed = len(violations) == 0

    admission_response = {
        "apiVersion": "admission.k8s.io/v1",
        "kind": "AdmissionReview",
        "response": {
            "uid": uid,
            "allowed": allowed,
            "status": {"message": " | ".join(violations) if violations else "Pod validated successfully ✅"}
        }
    }

    return jsonify(admission_response)


if __name__ == "__main__":
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile="/tls/tls.crt", keyfile="/tls/tls.key")
    app.run(host="0.0.0.0", port=8443, ssl_context=context)
