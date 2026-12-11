"""Changes an operator makes on an app (P002-C01 to C03) and the guard in front of them (design D3, D5 of
m2-manage-function-apps), against the fake API server: what is written, with whose token, and what is refused."""

import re

from tests.conftest import USER_AKS_TOKEN, sign_in
from tests.fake_api_server import (
    ACCESS_REVIEWS_PATH,
    config_map,
    deployment,
    pod,
    pod_list,
    scaled_object,
    scaled_object_list,
)

ORDERS_API = "/apps/orders/orders-api"
INVOICE_WORKER = "/apps/invoices/invoice-worker"
ORDERS_DEPLOYMENT = "/apis/apps/v1/namespaces/orders/deployments/orders-api"
WORKER_DEPLOYMENT = "/apis/apps/v1/namespaces/invoices/deployments/invoice-worker"
WORKER_SCALED_OBJECT = "/apis/keda.sh/v1alpha1/namespaces/invoices/scaledobjects/invoice-worker"
CONSOLE_SETTINGS = "/api/v1/namespaces/orders/configmaps/orders-api-console-settings"
CONFIG_MAPS = "/api/v1/namespaces/orders/configmaps"
OPTED_IN = [{"configMapRef": {"name": "orders-api-console-settings", "optional": True}}]
DEPLOYMENT_ENV = [{"name": "FUNCTIONS_WORKER_RUNTIME", "value": "python"}]


def serve_orders_api(api_server, is_opted_in: bool = True) -> None:
    orders_api = deployment(
        "orders", "orders-api", desired=1, env=DEPLOYMENT_ENV, env_from=OPTED_IN if is_opted_in else None
    )
    api_server.respond(ORDERS_DEPLOYMENT, 200, orders_api)
    api_server.respond("/api/v1/namespaces/orders/pods", 200, pod_list(pod("orders", "orders-api", "orders-api-a")))
    api_server.respond("/apis/keda.sh/v1alpha1/namespaces/orders/scaledobjects", 200, scaled_object_list())


def serve_invoice_worker(api_server) -> None:
    api_server.respond(WORKER_DEPLOYMENT, 200, deployment("invoices", "invoice-worker", desired=0))
    api_server.respond("/api/v1/namespaces/invoices/pods", 200, pod_list())
    worker_scaler = scaled_object("invoices", "invoice-worker", minimum=0, maximum=10)
    api_server.respond(
        "/apis/keda.sh/v1alpha1/namespaces/invoices/scaledobjects", 200, scaled_object_list(worker_scaler)
    )
    api_server.respond(WORKER_SCALED_OBJECT, 200, worker_scaler)


def change_token(client, app_page: str = ORDERS_API) -> str:
    return re.search(r'name="change_token" value="([^"]+)"', client.get(app_page).text).group(1)


def post_change(client, path: str, fields: dict[str, str], app_page: str = ORDERS_API, **headers):
    data = {"change_token": change_token(client, app_page), **fields}
    return client.post(path, data=data, headers=headers or None)


def changes_written(api_server) -> list[dict]:
    return [write for write in api_server.writes if write["path"] != ACCESS_REVIEWS_PATH]


# Guard (design D5)


def test_a_change_without_the_sessions_token_is_refused_and_nothing_is_written(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    response = client.post(f"{ORDERS_API}/restart", data={"change_token": "guessed"})

    assert response.status_code == 403
    assert "This form has expired" in response.text
    assert changes_written(api_server) == []


def test_a_change_posted_by_another_site_is_refused(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    response = post_change(client, f"{ORDERS_API}/restart", {}, Origin="https://elsewhere.example")

    assert response.status_code == 403
    assert "not sent from a page of the console" in response.text
    assert changes_written(api_server) == []


# Restart (P002-C01)


def test_a_restart_patches_the_pod_template_with_the_users_token(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    response = post_change(client, f"{ORDERS_API}/restart", {}, Origin="https://console.example")

    assert response.status_code == 303
    assert response.headers["location"] == f"{ORDERS_API}?done=restart"
    [patch] = api_server.writes_to(ORDERS_DEPLOYMENT)
    assert patch["method"] == "PATCH"
    assert patch["authorization"] == f"Bearer {USER_AKS_TOKEN}"
    assert "kubectl.kubernetes.io/restartedAt" in patch["body"]["spec"]["template"]["metadata"]["annotations"]


def test_a_reader_sees_change_controls_disabled_with_the_reason(client, api_server):
    serve_orders_api(api_server)
    for verb, resource in [("patch", "deployments"), ("create", "configmaps"), ("update", "configmaps")]:
        api_server.deny(verb, resource, "orders")
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert re.search(r"<button type=\"submit\" disabled>Restart</button>", page)
    assert "Your role on this namespace does not allow changes." in page


def test_controls_stay_enabled_when_access_reviews_are_not_answered(client, api_server):
    serve_orders_api(api_server)
    api_server.is_access_review_refused = True
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert '<button type="submit" >Restart</button>' in page


def test_a_change_the_cluster_refuses_shows_the_reason(client, api_server):
    serve_orders_api(api_server)
    api_server.refuse_writes_to(ORDERS_DEPLOYMENT)
    sign_in(client)

    response = post_change(client, f"{ORDERS_API}/restart", {})

    assert response.status_code == 403
    assert "Your role on this namespace does not allow changes." in response.text


# Scaling (P002-C02)


def test_raising_the_maximum_patches_the_scaled_object(client, api_server):
    serve_invoice_worker(api_server)
    sign_in(client)

    response = post_change(
        client, f"{INVOICE_WORKER}/scaling", {"minimum": "0", "maximum": "20"}, app_page=INVOICE_WORKER
    )

    assert response.headers["location"] == f"{INVOICE_WORKER}?done=scaling"
    [patch] = api_server.writes_to(WORKER_SCALED_OBJECT)
    assert patch["body"] == {"spec": {"minReplicaCount": 0, "maxReplicaCount": 20}}
    assert patch["authorization"] == f"Bearer {USER_AKS_TOKEN}"


def test_limits_outside_0_to_100_or_a_minimum_above_the_maximum_are_refused(client, api_server):
    serve_invoice_worker(api_server)
    sign_in(client)

    too_high = post_change(client, f"{INVOICE_WORKER}/scaling", {"minimum": "0", "maximum": "101"}, INVOICE_WORKER)
    inverted = post_change(client, f"{INVOICE_WORKER}/scaling", {"minimum": "5", "maximum": "2"}, INVOICE_WORKER)

    assert too_high.status_code == 400 and "between 0 and 100" in too_high.text
    assert inverted.status_code == 400 and "minimum cannot be above the maximum" in inverted.text
    assert changes_written(api_server) == []


def test_an_app_without_keda_gets_its_instance_count_patched(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    post_change(client, f"{ORDERS_API}/scaling", {"instances": "2"})

    [patch] = api_server.writes_to(ORDERS_DEPLOYMENT)
    assert patch["body"] == {"spec": {"replicas": 2}}


def test_the_page_says_the_next_deploy_resets_the_limits(client, api_server):
    serve_invoice_worker(api_server)
    sign_in(client)

    page = client.get(f"{INVOICE_WORKER}?done=scaling").text

    assert "The next deployment of the app resets these limits to its manifest." in page


# Settings (P002-C03, ADR-0006)


def test_saving_settings_creates_the_consoles_config_map_then_restarts(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    response = post_change(client, f"{ORDERS_API}/settings", {"settings": "ORDERS_CURRENCY=EUR\n\nORDERS_MAX_LINES=50"})

    assert response.headers["location"] == f"{ORDERS_API}?done=settings"
    [created] = api_server.writes_to(CONFIG_MAPS)
    assert created["method"] == "POST"
    assert created["body"]["metadata"]["name"] == "orders-api-console-settings"
    assert created["body"]["data"] == {"ORDERS_CURRENCY": "EUR", "ORDERS_MAX_LINES": "50"}
    assert [write["method"] for write in api_server.writes_to(ORDERS_DEPLOYMENT)] == ["PATCH"]


def test_saving_settings_replaces_an_existing_console_config_map(client, api_server):
    serve_orders_api(api_server)
    api_server.respond(CONSOLE_SETTINGS, 200, config_map("orders", "orders-api-console-settings", {"OLD": "1"}))
    sign_in(client)

    post_change(client, f"{ORDERS_API}/settings", {"settings": "ORDERS_CURRENCY=EUR"})

    [replaced] = [write for write in api_server.writes_to(CONSOLE_SETTINGS) if write["method"] == "PUT"]
    assert replaced["body"]["data"] == {"ORDERS_CURRENCY": "EUR"}


def test_console_settings_show_set_in_the_console(client, api_server):
    serve_orders_api(api_server)
    api_server.respond(
        CONSOLE_SETTINGS, 200, config_map("orders", "orders-api-console-settings", {"ORDERS_CURRENCY": "EUR"})
    )
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert re.search(r"<td>ORDERS_CURRENCY</td>\s*<td>set in the console</td>\s*<td>EUR", page)


def test_a_setting_the_deployment_sets_is_refused(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    response = post_change(client, f"{ORDERS_API}/settings", {"settings": "FUNCTIONS_WORKER_RUNTIME=dotnet"})

    assert response.status_code == 400
    assert "set by the deployment; change it in the app&#39;s pipeline" in response.text
    assert changes_written(api_server) == []


def test_a_badly_written_setting_is_refused(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    response = post_change(client, f"{ORDERS_API}/settings", {"settings": "not a setting"})

    assert response.status_code == 400
    assert "Line 1" in response.text


def test_an_app_that_does_not_opt_in_shows_the_line_to_add_and_refuses_edits(client, api_server):
    serve_orders_api(api_server, is_opted_in=False)
    sign_in(client)

    page = client.get(ORDERS_API).text
    response = post_change(client, f"{ORDERS_API}/settings", {"settings": "ORDERS_CURRENCY=EUR"})

    assert "name: orders-api-console-settings" in page and "optional: true" in page
    assert response.status_code == 400
    assert changes_written(api_server) == []
