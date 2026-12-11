"""The settings on the app page (P001-C05-AC1, AC2): each name with its source and plain value, config map values read with
the user's own token, secret values masked without any call to the Secrets API; against a fake API server."""

import re

from tests.conftest import USER_AKS_TOKEN, sign_in
from tests.fake_api_server import config_map, deployment, pod_list

SETTINGS = [
    {"name": "FUNCTIONS_WORKER_RUNTIME", "value": "python"},
    {"name": "ORDERS_PAGE_SIZE", "valueFrom": {"configMapKeyRef": {"name": "orders-settings", "key": "pageSize"}}},
    {"name": "PAYMENT_API_TOKEN", "valueFrom": {"secretKeyRef": {"name": "orders-secrets", "key": "paymentToken"}}},
]
SETTINGS_FROM_SOURCES = [{"configMapRef": {"name": "orders-flags"}}, {"secretRef": {"name": "orders-func-keys"}}]


def serve_orders_api_with_settings(api_server) -> None:
    orders_api = deployment("orders", "orders-api", env=SETTINGS, env_from=SETTINGS_FROM_SOURCES)
    api_server.respond("/apis/apps/v1/namespaces/orders/deployments/orders-api", 200, orders_api)
    api_server.respond("/api/v1/namespaces/orders/pods", 200, pod_list())
    settings = config_map("orders", "orders-settings", {"pageSize": "50"})
    api_server.respond("/api/v1/namespaces/orders/configmaps/orders-settings", 200, settings)
    flags = config_map("orders", "orders-flags", {"SHOW_DISCOUNTS": "true"})
    api_server.respond("/api/v1/namespaces/orders/configmaps/orders-flags", 200, flags)


def setting_rows(html: str) -> dict[str, tuple[str, str]]:
    """Setting name -> (source, value with its note), from the settings table."""
    settings_table = html.split("<h2>Settings</h2>", 1)[1]
    rows = re.findall(r"<tr>\s*<td>([^<]*)</td>\s*<td>([^<]*)</td>\s*<td>(.*?)</td>\s*</tr>", settings_table, re.DOTALL)
    return {name: (source, re.sub(r"<[^>]+>", "", value)) for name, source, value in rows}


def test_each_setting_shows_its_source_and_plain_values_in_clear(client, api_server):
    serve_orders_api_with_settings(api_server)
    sign_in(client)

    settings = setting_rows(client.get("/apps/orders/orders-api").text)

    assert settings["FUNCTIONS_WORKER_RUNTIME"] == ("plain", "python")
    assert settings["ORDERS_PAGE_SIZE"] == ("config map orders-settings", "50")
    assert settings["SHOW_DISCOUNTS"] == ("config map orders-flags", "true")


def test_config_maps_are_read_with_the_users_own_token(client, api_server):
    serve_orders_api_with_settings(api_server)
    sign_in(client)

    client.get("/apps/orders/orders-api")

    config_map_reads = [request for request in api_server.requests if "/configmaps/" in request["path"]]
    assert {request["path"].rsplit("/", 1)[1] for request in config_map_reads} == {"orders-settings", "orders-flags"}
    assert all(request["authorization"] == f"Bearer {USER_AKS_TOKEN}" for request in config_map_reads)


def test_secret_values_are_masked_and_the_secrets_api_is_never_called(client, api_server):
    serve_orders_api_with_settings(api_server)
    sign_in(client)

    settings = setting_rows(client.get("/apps/orders/orders-api").text)

    masked = "•••• (your role grants no access to secrets; managed where the Secret is managed)"
    assert settings["PAYMENT_API_TOKEN"] == ("secret orders-secrets", masked)
    assert settings["* (every key)"] == ("secret orders-func-keys", masked)
    assert not any("/secrets" in request["path"] for request in api_server.requests)


def test_a_config_map_the_user_cannot_read_is_shown_without_its_value(client, api_server):
    serve_orders_api_with_settings(api_server)
    del api_server.responses["/api/v1/namespaces/orders/configmaps/orders-settings"]
    sign_in(client)

    settings = setting_rows(client.get("/apps/orders/orders-api").text)

    assert settings["ORDERS_PAGE_SIZE"] == (
        "config map orders-settings",
        " (config map not found or not readable with your role)",
    )
