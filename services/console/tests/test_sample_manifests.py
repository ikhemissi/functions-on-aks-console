"""The sample apps hold no key, password, SAS or connection string: identity only (P001-C05-AC3)."""

import re
from pathlib import Path

SAMPLE_MANIFESTS = sorted((Path(__file__).parents[3] / "services" / "sample-apps").glob("*/manifests/*.yaml"))
SECRET_PATTERNS = {
    "storage account key": re.compile(r"AccountKey\s*=", re.IGNORECASE),
    "shared access key": re.compile(r"SharedAccessKey(Name)?\s*=", re.IGNORECASE),
    "SAS token": re.compile(r"SharedAccessSignature|[?&]sig=|\bsv=\d{4}-\d{2}-\d{2}", re.IGNORECASE),
    "connection string": re.compile(
        r"DefaultEndpointsProtocol=|Endpoint=sb://|InstrumentationKey=|ConnectionString", re.IGNORECASE
    ),
    "password": re.compile(r"password|passwd|pwd\s*=", re.IGNORECASE),
    "key setting": re.compile(r"name:\s*\S*(_KEY|__key|ApiKey|ClientSecret)\b", re.IGNORECASE),
}


def secrets_in(text: str) -> list[str]:
    return [kind for kind, pattern in SECRET_PATTERNS.items() if pattern.search(text)]


def test_the_sample_manifests_hold_no_key_password_sas_or_connection_string():
    assert SAMPLE_MANIFESTS, "no sample manifest found"

    findings = {str(path): secrets_in(path.read_text()) for path in SAMPLE_MANIFESTS}

    assert {path: kinds for path, kinds in findings.items() if kinds} == {}


def test_the_scan_catches_a_connection_string_and_a_sas_token():
    connection = "value: DefaultEndpointsProtocol=https;AccountName=demo;AccountKey=abc=="
    sas = "value: https://demo.blob.core.windows.net/c?sv=2024-11-04&sig=abc"

    assert "connection string" in secrets_in(connection)
    assert "SAS token" in secrets_in(sas)


def test_every_sample_app_opts_in_to_settings_set_in_the_console():
    deployments = [manifest for manifest in SAMPLE_MANIFESTS if manifest.name == "deployment.tmpl.yaml"]
    assert len(deployments) == 3
    for manifest in deployments:
        app = manifest.parent.parent.name
        text = manifest.read_text()

        assert f"name: {app}-console-settings" in text, manifest
        assert "optional: true" in text, manifest


def test_every_sample_app_sends_telemetry_with_its_own_identity_and_no_key():
    deployments = [manifest for manifest in SAMPLE_MANIFESTS if manifest.name == "deployment.tmpl.yaml"]
    assert len(deployments) == 3
    for manifest in deployments:
        client_id_value = manifest.parent.parent.name.upper().replace("-", "_") + "_CLIENT_ID"
        text = manifest.read_text()

        assert "name: APPLICATIONINSIGHTS_CONNECTION_STRING" in text, manifest
        assert 'value: "{{ .Env.APPLICATIONINSIGHTS_CONNECTION_STRING }}"' in text, manifest
        assert "name: APPLICATIONINSIGHTS_AUTHENTICATION_STRING" in text, manifest
        assert f'value: "Authorization=AAD;ClientId={{{{ .Env.{client_id_value} }}}}"' in text, manifest
        # The Functions host's AppRoleName, which the workbook selects the app by.
        assert f"name: WEBSITE_SITE_NAME\n              value: {manifest.parent.parent.name}\n" in text, manifest


def is_local_artefact(path: Path, root: Path) -> bool:
    """A virtual environment, cache or other hidden folder, absent from the repository."""
    return any(part.startswith((".", "__pycache__")) for part in path.relative_to(root).parts)


def test_no_instrumentation_key_in_the_sample_apps_or_the_terraform_root():
    repository = Path(__file__).parents[3]
    # The shared modules' tests use a fake connection string as a fixture; the sample's own files hold none.
    sample_apps = repository / "services" / "sample-apps"
    sample_app_files = [
        path for path in sample_apps.rglob("*") if path.is_file() and not is_local_artefact(path, sample_apps)
    ]
    terraform_root_files = sorted((repository / "infra").glob("*.tf")) + [repository / "infra" / "main.tfvars.json"]

    holding_a_key = [
        str(path) for path in sample_app_files + terraform_root_files if "InstrumentationKey=" in path.read_text()
    ]

    assert sample_app_files and terraform_root_files
    assert holding_a_key == []
