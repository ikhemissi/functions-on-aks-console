"""Runs in a pod with the console's service account (infra/scripts/check-on-behalf-of.sh): exchanges the user's token,
read from stdin, on their behalf for an AKS API server token, then checks what the API server sees (ADR-0002, V4).
Standard library only, so that it runs in a plain Python image.
"""

import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AKS_API_SCOPE = "6dae42f8-4368-4678-94ff-3960e28e3630/.default"  # Azure Kubernetes Service AAD Server
API_SERVER = "https://kubernetes.default.svc"
SERVICE_ACCOUNT_DIR = Path("/var/run/secrets/kubernetes.io/serviceaccount")
TLS = ssl.create_default_context(cafile=str(SERVICE_ACCOUNT_DIR / "ca.crt"))


def exchange_on_behalf_of(user_token: str) -> str:
    """The workload identity's federated token proves the pod is the console's app registration: no secret."""
    form = urllib.parse.urlencode(
        {
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "requested_token_use": "on_behalf_of",
            "client_id": os.environ["AZURE_CLIENT_ID"],
            "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
            "client_assertion": Path(os.environ["AZURE_FEDERATED_TOKEN_FILE"]).read_text(),
            "assertion": user_token,
            "scope": AKS_API_SCOPE,
        }
    ).encode()
    authority = os.environ["AZURE_AUTHORITY_HOST"].rstrip("/")
    token_url = f"{authority}/{os.environ['AZURE_TENANT_ID']}/oauth2/v2.0/token"
    try:
        with urllib.request.urlopen(token_url, data=form, timeout=30) as response:
            return json.load(response)["access_token"]
    except urllib.error.HTTPError as error:
        detail = json.load(error)
        first_line = detail.get("error_description", "").splitlines()[0]
        sys.exit(f"on-behalf-of exchange FAILED: {detail.get('error')} {first_line}")


def call_api(token: str, path: str, body: dict | None = None) -> tuple[int, dict | None]:
    data = json.dumps(body).encode() if body else None
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    request = urllib.request.Request(API_SERVER + path, headers=headers, data=data)
    try:
        with urllib.request.urlopen(request, context=TLS, timeout=30) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, None


def main() -> None:
    user_token, expected_user = sys.stdin.read().split("\n")

    aks_token = exchange_on_behalf_of(user_token)
    print("on-behalf-of exchange: ok, token for the AKS API server received")

    status, pods = call_api(aks_token, "/api/v1/namespaces/kube-system/pods?limit=5")
    if status != 200:
        sys.exit(f"Kubernetes API as the user FAILED: HTTP {status}")
    print(f"Kubernetes API as the user: ok, {len(pods['items'])} pods listed in kube-system")

    review = {"apiVersion": "authentication.k8s.io/v1", "kind": "SelfSubjectReview"}
    _, result = call_api(aks_token, "/apis/authentication.k8s.io/v1/selfsubjectreviews", review)
    seen_as = (result or {}).get("status", {}).get("userInfo", {}).get("username", "")
    is_user = seen_as.lower() == expected_user.lower()
    print(f"API server sees the signed-in user: {'yes' if is_user else 'NO'}")

    console_token = (SERVICE_ACCOUNT_DIR / "token").read_text()
    status, _ = call_api(console_token, "/api/v1/namespaces/kube-system/pods?limit=5")
    print(f"The console's own identity is denied: {'yes' if status == 403 else 'NO'} (HTTP {status})")


if __name__ == "__main__":
    main()
