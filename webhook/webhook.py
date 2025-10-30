from flask import Flask, request, jsonify
import ssl

app = Flask(__name__)

@app.route("/validate", methods=["POST"])
def validate():
    request_info = request.get_json()
    uid = request_info["request"]["uid"]
    pod = request_info["request"]["object"]

    violations = []

    # --- Rule 1: Allow only images from trusted registries ---
    trusted_registries = ["testtech.azurecr.io"]
    for container in pod.get("spec", {}).get("containers", []):
        image = container.get("image", "")
        if not any(image.startswith(reg) for reg in trusted_registries):
            violations.append(f"Image {image} not from trusted registry.")

    # --- Rule 2: Require 'network-policy' label ---
    labels = pod.get("metadata", {}).get("labels", {})
    if "network-policy" not in labels:
        violations.append("Pod missing required label: network-policy")

    # --- Build AdmissionReview-compliant response ---
    if violations:
        allowed = False
        message = "; ".join(violations)
    else:
        allowed = True
        message = "Pod validated successfully."

    admission_response = {
        "apiVersion": "admission.k8s.io/v1",
        "kind": "AdmissionReview",
        "response": {
            "uid": uid,
            "allowed": allowed,
            "status": {
                "message": message
            }
        }
    }

    return jsonify(admission_response)


if __name__ == "__main__":
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile="/tls/tls.crt", keyfile="/tls/tls.key")
    app.run(host="0.0.0.0", port=8443, ssl_context=context)
