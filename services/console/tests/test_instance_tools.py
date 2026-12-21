"""Working in an instance (P005-C03, m5-console-design): the tools menu of each instance row, the instances table on its
own for the 10-second refresh and its access check, relative ages with the UTC start on hover, the terminal-like console
and the log toolbar, against a fake API server and a fake exec."""

import re
from datetime import datetime, timedelta

from tests.conftest import sign_in
from tests.fake_api_server import deployment, not_found, pod, pod_list

ORDERS_API = "/apps/orders/orders-api"
ORDERS_INSTANCE = f"{ORDERS_API}/instances/orders-api-a"
APP_DIRECTORY = "/home/site/wwwroot"


def serve_orders_api(api_server, *pods: dict) -> None:
    orders_api = deployment("orders", "orders-api", desired=len(pods) or 1)
    api_server.respond("/apis/apps/v1/namespaces/orders/deployments/orders-api", 200, orders_api)
    api_server.respond("/api/v1/namespaces/orders/pods", 200, pod_list(*pods))


def two_instances() -> tuple[dict, dict]:
    return pod("orders", "orders-api", "orders-api-a"), pod("orders", "orders-api", "orders-api-b")


def tool_links(html: str, instance: str) -> list[tuple[str, str]]:
    menu = html.split(f'<div class="menu" id="tools-{instance}" popover>', 1)[1].split("</div>", 1)[0]
    return re.findall(r'<a href="([^"]+)">.*?</svg>([^<]+)</a>', menu)


def test_each_instance_row_has_the_three_tools_linking_to_that_instance(client, api_server):
    serve_orders_api(api_server, *two_instances())
    sign_in(client)

    page = client.get(ORDERS_API).text

    for instance in ["orders-api-a", "orders-api-b"]:
        instance_url = f"{ORDERS_API}/instances/{instance}"
        assert f'popovertarget="tools-{instance}" aria-label="Tools of {instance}"' in page
        assert tool_links(page, instance) == [
            (f"{instance_url}/console", "Console"),
            (f"{instance_url}/files", "Files"),
            (f"{instance_url}/environment", "Environment &amp; processes"),
        ]


def test_each_instance_row_shows_its_console_and_files_without_opening_the_menu(client, api_server):
    serve_orders_api(api_server, *two_instances())
    sign_in(client)

    page = client.get(ORDERS_API).text

    for instance in ["orders-api-a", "orders-api-b"]:
        instance_url = f"{ORDERS_API}/instances/{instance}"
        assert f'<a class="icon-btn" href="{instance_url}/console" aria-label="Console of {instance}"' in page
        assert f'<a class="icon-btn" href="{instance_url}/files" aria-label="Files of {instance}"' in page


def test_an_instance_age_is_relative_with_its_utc_start_on_hover(client, api_server):
    started = pod("orders", "orders-api", "orders-api-a", age=timedelta(minutes=38, seconds=20))
    serve_orders_api(api_server, started)
    sign_in(client)

    page = client.get(ORDERS_API).text

    start = datetime.strptime(started["metadata"]["creationTimestamp"], "%Y-%m-%dT%H:%M:%SZ")
    assert f'<td title="Started {start:%Y-%m-%d %H:%M} UTC">38 min</td>' in page


def test_the_app_page_refreshes_its_instances_table_every_ten_seconds(client, api_server):
    serve_orders_api(api_server, *two_instances())
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert f'<div class="instances-table" data-refresh-url="{ORDERS_API}/instances" data-refresh-seconds="10">' in page
    assert '<script src="/static/instance.js" defer></script>' in page


def test_the_instances_fragment_answers_with_the_table_for_a_user_who_may_read_the_app(client, api_server):
    serve_orders_api(api_server, *two_instances())
    sign_in(client)

    response = client.get(f"{ORDERS_API}/instances")

    assert response.status_code == 200
    assert response.text.lstrip().startswith("<table>")
    assert 'popovertarget="tools-orders-api-a"' in response.text
    assert 'popovertarget="tools-orders-api-b"' in response.text
    assert "<html" not in response.text
    assert 'class="instances-table"' not in response.text


def test_the_instances_fragment_refuses_a_user_who_may_not_read_the_app(client, api_server):
    sign_in(client)

    response = client.get(f"{ORDERS_API}/instances")

    assert response.status_code == 403
    assert "orders-api-a" not in response.text


def test_the_instances_fragment_of_an_unknown_app_is_not_found(client, api_server):
    api_server.respond("/apis/apps/v1/namespaces/orders/deployments/orders-gone", 404, not_found())
    sign_in(client)

    response = client.get("/apps/orders/orders-gone/instances")

    assert response.status_code == 404


def test_the_instances_fragment_requires_sign_in(client, api_server):
    response = client.get(f"{ORDERS_API}/instances")

    assert response.status_code == 302
    assert response.headers["location"].startswith("/signin")


def test_the_console_page_streams_on_its_socket_and_still_posts_without_it(client, api_server, instances):
    serve_orders_api(api_server, pod("orders", "orders-api", "orders-api-a"))
    instances.answer(["/bin/sh", "-c", f"cd {APP_DIRECTORY} && ls"], stdout=b"host.json\n")
    sign_in(client)
    page = client.get(f"{ORDERS_INSTANCE}/console").text
    token = re.search(r'name="change_token" value="([^"]+)"', page).group(1)

    client.post(f"{ORDERS_INSTANCE}/console", data={"change_token": token, "command": "ls"})
    page = client.get(f"{ORDERS_INSTANCE}/console").text

    transcript = page.split(f'<div class="terminal" data-socket-url="{ORDERS_INSTANCE}/console/socket">', 1)[1]
    assert '<div class="transcript" role="log"' in transcript
    assert f'<pre class="entry" data-command="ls"><strong>{APP_DIRECTORY}&gt; ls</strong>' in transcript
    assert '<form class="prompt" method="post"' in transcript
    assert '<button type="button" class="stop" hidden>Stop</button>' in transcript
    assert '<script src="/static/instance.js" defer></script>' in page


def test_the_instance_pages_show_the_instance_tools_with_the_current_one_marked(client, api_server, instances):
    serve_orders_api(api_server, pod("orders", "orders-api", "orders-api-a"))
    sign_in(client)

    page = client.get(f"{ORDERS_INSTANCE}/console").text

    tabs = re.findall(r'<a class="instance-tab" href="([^"]+)"( aria-current="page")?>.*?</svg>([^<]+)</a>', page)
    assert tabs == [
        (f"{ORDERS_INSTANCE}/console", ' aria-current="page"', "Console"),
        (f"{ORDERS_INSTANCE}/files", "", "Files"),
        (f"{ORDERS_INSTANCE}/environment", "", "Environment"),
        (f"{ORDERS_INSTANCE}/processes", "", "Processes"),
    ]


def test_the_log_page_has_the_toolbar_filter_search_pause_and_wrap(client, api_server):
    sign_in(client)

    page = client.get(f"{ORDERS_API}/logs").text

    toolbar = page.split('<div class="log-toolbar" role="toolbar"', 1)[1].split("</div>", 1)[0]
    assert '<select id="log-instance"><option value="">All instances</option></select>' in toolbar
    assert '<input id="log-search" type="search"' in toolbar
    assert '<button type="button" id="log-pause" class="btn tonal" aria-pressed="false">Pause</button>' in toolbar
    assert '<input id="log-wrap" type="checkbox" checked> Wrap lines' in toolbar
    assert '<script src="/static/instance.js" defer></script>' in page


def test_the_instance_script_and_stylesheet_are_served_by_the_console(client):
    for asset in ["/static/instance.js", "/static/instance.css"]:
        response = client.get(asset)

        assert response.status_code == 200
        assert "http://" not in response.text and "https://" not in response.text
