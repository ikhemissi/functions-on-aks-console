"""An app's deployment history (P002-C04, design D6 of m2-manage-function-apps), from the ReplicaSets the cluster keeps."""

import re

from tests.conftest import sign_in
from tests.fake_api_server import deployment, replica_set, replica_set_list

HISTORY = "/apps/orders/orders-api/history"


def history_rows(html: str) -> list[tuple[str, ...]]:
    body = html.split("<tbody>")[1].split("</tbody>")[0]
    return [tuple(re.findall(r"<td>(.*?)</td>", row)) for row in body.split("</tr>") if "<td>" in row]


def serve_history(api_server, current_revision: int, *replica_sets: dict) -> None:
    orders_api = deployment("orders", "orders-api", revision=current_revision)
    api_server.respond("/apis/apps/v1/namespaces/orders/deployments/orders-api", 200, orders_api)
    api_server.respond("/apis/apps/v1/namespaces/orders/replicasets", 200, replica_set_list(*replica_sets))


def test_three_deployments_are_listed_newest_first_with_the_current_one_marked(client, api_server):
    serve_history(
        api_server,
        3,
        replica_set("orders", "orders-api", 1, "registry.example/orders-api:1", "2026-12-09T10:00:00Z"),
        replica_set("orders", "orders-api", 3, "registry.example/orders-api:3", "2026-12-11T10:00:00Z"),
        replica_set("orders", "orders-api", 2, "registry.example/orders-api:2", "2026-12-10T10:00:00Z"),
    )
    sign_in(client)

    rows = history_rows(client.get(HISTORY).text)

    assert [row[0] for row in rows] == ["3 (current)", "2", "1"]
    assert [row[1] for row in rows] == ["3", "2", "1"]
    assert rows[0][2] == "2026-12-11 10:00 UTC"
    assert {row[3] for row in rows} == {"Image deployed"}


def test_a_restart_is_its_own_entry_labelled_as_a_restart(client, api_server):
    serve_history(
        api_server,
        2,
        replica_set("orders", "orders-api", 1, "registry.example/orders-api:1", "2026-12-10T10:00:00Z"),
        replica_set("orders", "orders-api", 2, "registry.example/orders-api:1", "2026-12-11T10:00:00Z"),
    )
    sign_in(client)

    rows = history_rows(client.get(HISTORY).text)

    assert rows[0] == ("2 (current)", "1", "2026-12-11 10:00 UTC", "Restart or settings change")
    assert rows[1][3] == "Image deployed"


def test_replica_sets_of_another_deployment_are_not_listed(client, api_server):
    other = replica_set("orders", "orders-api", 7, "registry.example/other:1", "2026-12-11T10:00:00Z")
    other["metadata"]["ownerReferences"][0]["name"] = "another-app"
    serve_history(
        api_server,
        1,
        replica_set("orders", "orders-api", 1, "registry.example/orders-api:1", "2026-12-11T09:00:00Z"),
        other,
    )
    sign_in(client)

    rows = history_rows(client.get(HISTORY).text)

    assert [row[0] for row in rows] == ["1 (current)"]
