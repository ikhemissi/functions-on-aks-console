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
