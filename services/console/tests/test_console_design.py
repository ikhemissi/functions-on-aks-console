"""The console's look (P005-C01, m5-console-design): local assets only, the app list's summary and chips, the app page's
header and tabs, and the app bar, against a fake API server."""

import re
from dataclasses import replace
from pathlib import Path

from tests.conftest import build_client, sign_in
from tests.fake_api_server import deployment, object_list, pod, pod_list

TEMPLATES = sorted((Path(__file__).parents[1] / "console" / "templates").glob("*.html"))
STYLESHEET = Path(__file__).parents[1] / "console" / "static" / "console.css"
ORDERS_API = "/apps/orders/orders-api"


def asset_paths(html: str) -> list[str]:
    """The `src` and `href` of stylesheets, scripts, images, icons and fonts (not of links a user follows)."""
    tags = re.findall(r"<(?:link|script|img|use|source|iframe)\b[^>]*>", html)
    return [path for tag in tags for path in re.findall(r'\b(?:src|href)="([^"]*)"', tag)]


def is_console_path(path: str) -> bool:
    return path.startswith("/") and not path.startswith("//")


def serve_three_apps_one_failing(api_server) -> None:
    apps = [
        deployment("invoices", "invoice-worker", desired=1),
        deployment("orders", "orders-api", desired=2),
        deployment("reports", "nightly-report", desired=1, ready=0),
    ]
    api_server.respond("/apis/apps/v1/deployments", 200, object_list("DeploymentList", "apps/v1", apps))
    worker = pod("invoices", "invoice-worker", "invoice-worker-a")
    api_server.respond("/api/v1/namespaces/invoices/pods", 200, pod_list(worker))
    orders = [pod("orders", "orders-api", "orders-api-a"), pod("orders", "orders-api", "orders-api-b")]
    api_server.respond("/api/v1/namespaces/orders/pods", 200, pod_list(*orders))
    crashing = pod("reports", "nightly-report", "nightly-report-a", is_ready=False, waiting_reason="CrashLoopBackOff")
    api_server.respond("/api/v1/namespaces/reports/pods", 200, pod_list(crashing))


def serve_orders_api(api_server) -> None:
    api_server.respond(
        "/apis/apps/v1/namespaces/orders/deployments/orders-api", 200, deployment("orders", "orders-api", desired=2)
    )
    orders = [pod("orders", "orders-api", "orders-api-a"), pod("orders", "orders-api", "orders-api-b")]
    api_server.respond("/api/v1/namespaces/orders/pods", 200, pod_list(*orders))


def test_every_template_loads_its_stylesheets_scripts_and_images_from_the_console_only():
    for template in TEMPLATES:
        paths = asset_paths(template.read_text())

        assert all(is_console_path(path) for path in paths), f"{template.name}: {paths}"


def test_the_stylesheet_loads_nothing_from_another_origin():
    stylesheet = STYLESHEET.read_text()

    assert "@import" not in stylesheet
    assert "url(" not in stylesheet


def test_the_rendered_pages_use_the_consoles_own_stylesheet_and_icons(client, api_server):
    serve_three_apps_one_failing(api_server)
    serve_orders_api(api_server)
    sign_in(client)

    for page in ["/", ORDERS_API, f"{ORDERS_API}/logs"]:
        paths = asset_paths(client.get(page).text)

        assert "/static/console.css" in paths
        assert "/static/icons.svg#apps" in paths
        assert all(is_console_path(path) for path in paths)
    assert client.get("/static/console.css").status_code == 200
    assert client.get("/static/icons.svg").status_code == 200


def test_the_stylesheet_follows_the_systems_dark_preference():
    stylesheet = STYLESHEET.read_text()

    assert "@media (prefers-color-scheme: dark)" in stylesheet


def test_the_summary_counts_apps_running_instances_and_failing_apps(client, api_server):
    serve_three_apps_one_failing(api_server)
    sign_in(client)

    page = client.get("/").text

    assert '<div class="stat"><b>3</b>apps</div>' in page
    assert '<div class="stat"><b>3</b>instances running</div>' in page
    assert '<div class="stat alert"><b>1</b>failing</div>' in page


def test_the_failing_app_comes_first_with_its_reason_in_an_error_chip(client, api_server):
    serve_three_apps_one_failing(api_server)
    sign_in(client)

    page = client.get("/").text

    chips = re.findall(r'<span class="chip (\w+)"><span class="dot"></span>([^<]+)</span>', page)
    assert chips == [
        ("fail", "Failing (keeps crashing after it starts)"),
        ("ok", "Running"),
        ("ok", "Running"),
    ]


def test_the_app_page_has_the_five_tabs(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    tabs = re.findall(r'<a class="tab" href="#(\w+)">([^<]+)</a>', page)
    assert tabs == [
        ("overview", "Overview"),
        ("instances", "Instances"),
        ("logs", "Logs"),
        ("settings", "Settings"),
        ("history", "History"),
    ]
    for section, _ in tabs:
        assert f'<section class="tab-panel" id="{section}"' in page


def test_the_app_page_header_shows_the_status_image_tag_and_restart(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    header = page.split('<div class="page-head">', 1)[1].split('<nav class="tabs"', 1)[0]
    assert '<span class="chip ok"><span class="dot"></span>Running · 2 / 2</span>' in header
    assert '<span class="chip outline mono" title="Image tag">' in header
    assert "Restart</button>" in header


def test_the_app_page_shows_breadcrumbs_to_the_app_list_and_namespace(client, api_server):
    serve_orders_api(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert '<nav class="crumbs" aria-label="Breadcrumbs"><a href="/">Function apps</a> › orders</nav>' in page


def test_the_app_bar_shows_the_user_and_sign_out(client, api_server):
    serve_three_apps_one_failing(api_server)
    sign_in(client)

    page = client.get("/").text

    app_bar = page.split('<header class="app-bar">', 1)[1].split("</header>", 1)[0]
    assert "Alex Developer" in app_bar
    assert '<span class="avatar" aria-hidden="true">AD</span>' in app_bar
    assert '<a href="/signout">Sign out</a>' in app_bar
    assert "chip outline" not in app_bar


def test_the_app_bar_shows_the_cluster_name_when_it_is_set(settings, identity, instances, clock, api_server):
    client = build_client(replace(settings, cluster_name="aks-funcaks-console"), identity, instances, clock)
    serve_three_apps_one_failing(api_server)
    sign_in(client)

    page = client.get("/").text

    assert '<span class="chip outline" title="Cluster">aks-funcaks-console</span>' in page
