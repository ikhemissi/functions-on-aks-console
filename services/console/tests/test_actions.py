"""Actions and feedback on the app page (P005-C02, m5-console-design D4, D7): the dialog of each change form, the result
as a snackbar, the role banner per section and the key/value settings editor, against a fake API server. The script
only adds a step before the post; what it reads and fills in is checked here in the rendered page."""

import re
from pathlib import Path

from tests.conftest import sign_in
from tests.fake_api_server import config_map, deployment, pod, pod_list, scaled_object_list

STATIC = Path(__file__).parents[1] / "console" / "static"
ORDERS_API = "/apps/orders/orders-api"
ORDERS_DEPLOYMENT = "/apis/apps/v1/namespaces/orders/deployments/orders-api"
CONSOLE_SETTINGS = "/api/v1/namespaces/orders/configmaps/orders-api-console-settings"
OPTED_IN = [{"configMapRef": {"name": "orders-api-console-settings", "optional": True}}]
NOT_ALLOWED = "Your role on this namespace does not allow changes."


def serve_orders_api_with_two_instances(api_server) -> None:
    orders_api = deployment("orders", "orders-api", desired=2, env_from=OPTED_IN)
    api_server.respond(ORDERS_DEPLOYMENT, 200, orders_api)
    instances = [pod("orders", "orders-api", "orders-api-a"), pod("orders", "orders-api", "orders-api-b")]
    api_server.respond("/api/v1/namespaces/orders/pods", 200, pod_list(*instances))
    api_server.respond("/apis/keda.sh/v1alpha1/namespaces/orders/scaledobjects", 200, scaled_object_list())


def deny_every_change(api_server) -> None:
    for verb, resource in [("patch", "deployments"), ("create", "configmaps"), ("update", "configmaps")]:
        api_server.deny(verb, resource, "orders")


def dialog(page: str, dialog_id: str) -> str:
    return re.search(rf'<dialog class="dialog" id="{dialog_id}".*?</dialog>', page, re.DOTALL).group(0)


def section(page: str, section_id: str) -> str:
    after_opening_tag = page.split(f'<section class="tab-panel" id="{section_id}"', 1)[1].split(">", 1)[1]
    return after_opening_tag.split("</section>", 1)[0]


def plain_text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html)).strip()


# Dialogs (P005-C02-AC1)


def test_each_change_form_has_its_dialog_with_the_effect_stated(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    forms = dict(re.findall(r'<form method="post" action="[^"]*/(\w+)" data-dialog="([\w-]+)">', page))
    assert forms == {"restart": "restart-dialog", "scaling": "scaling-dialog", "settings": "settings-dialog"}
    assert "Restart orders-api?" in dialog(page, "restart-dialog")
    assert "orders-api runs the new number of instances; it has 2 now." in dialog(page, "scaling-dialog")
    assert "The next deployment of the app resets these limits to its manifest." in dialog(page, "scaling-dialog")
    assert "Save the settings and restart orders-api?" in dialog(page, "settings-dialog")
    assert "Its 2 instances are replaced one at a time." in dialog(page, "settings-dialog")
    assert "confirm(" not in page


def test_the_restart_dialog_states_the_instance_count_and_that_they_are_replaced_one_at_a_time(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    restart_dialog = dialog(client.get(ORDERS_API).text, "restart-dialog")

    assert "<p>Its 2 instances are replaced one at a time.</p>" in restart_dialog
    assert '<form method="dialog" class="actions">' in restart_dialog
    assert '<button type="submit" class="btn text" value="cancel">Cancel</button>' in restart_dialog
    assert '<button type="submit" class="btn" value="confirm">Restart</button>' in restart_dialog


def test_the_change_forms_still_post_with_the_change_token_without_the_script(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    change_forms = re.findall(
        r'<form method="post"[^>]*>\s*<input type="hidden" name="change_token" value="[^"]+">', page
    )
    assert len(change_forms) == 3


def test_a_reader_gets_no_change_dialog(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    deny_every_change(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert "<dialog" not in page


# Snackbars (P005-C02-AC2)


def test_the_result_of_a_change_shows_as_a_snackbar_that_the_script_can_dismiss(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    page = client.get(f"{ORDERS_API}?done=settings").text

    assert (
        '<div class="snackbar" role="status">Settings saved; the app is restarting to use them. '
        '<button type="button" class="btn text" data-dismiss hidden>Dismiss</button></div>'
    ) in page


def test_an_unknown_result_shows_no_snackbar(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    page = client.get(f"{ORDERS_API}?done=anything").text

    assert 'class="snackbar"' not in page


def test_a_refusal_keeps_its_page_with_the_reason_in_an_alert(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    response = client.post(f"{ORDERS_API}/restart", data={"change_token": "not-the-sessions-token"})

    assert response.status_code == 403
    assert '<div class="banner error" role="alert">' in response.text
    assert "This form has expired" in response.text


# Role banners (P005-C02-AC3)


def test_the_banner_names_the_role_a_reader_needs_once_per_section(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    deny_every_change(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    overview, settings = section(page, "overview"), section(page, "settings")
    assert page.count('<div class="banner"') == 2
    assert plain_text(overview.split('<div class="card">')[0]) == (
        "Your role on orders allows reading only: to restart or scale the app, "
        "ask for the Functions console operator role."
    )
    assert plain_text(settings.split('<div class="card">')[0]) == (
        "Your role on orders allows reading only: to change the settings set in the console, "
        "ask for the Functions console operator role."
    )


def test_a_readers_disabled_controls_keep_the_reason_as_a_tooltip(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    deny_every_change(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    for label in ["Restart", "Save scaling", "Save and restart"]:
        tooltip = (
            f'<span class="why-disabled" title="{NOT_ALLOWED}"><button type="submit" disabled>{label}</button></span>'
        )
        assert tooltip in page


def test_an_operator_sees_no_banner(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert 'class="banner' not in page
    assert "why-disabled" not in page


# Settings editor (P005-C02-AC4)


def test_the_settings_editor_renders_one_row_per_console_setting(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    saved = {"ORDERS_CURRENCY": "EUR", "ORDERS_MAX_LINES": "50"}
    api_server.respond(CONSOLE_SETTINGS, 200, config_map("orders", "orders-api-console-settings", saved))
    sign_in(client)

    page = client.get(ORDERS_API).text

    editor = page.split('<div class="settings-editor" data-settings-editor hidden>', 1)[1].split("<template>")[0]
    rows = re.findall(r'data-setting-name value="([^"]*)".*?data-setting-value value="([^"]*)"', editor, re.DOTALL)
    assert rows == [("ORDERS_CURRENCY", "EUR"), ("ORDERS_MAX_LINES", "50")]
    assert "data-add-setting" in page and page.count("data-remove-setting") == 3  # two rows and the new-row template


def test_the_settings_editor_posts_the_same_name_value_format(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    saved = {"ORDERS_CURRENCY": "EUR", "ORDERS_MAX_LINES": "50"}
    api_server.respond(CONSOLE_SETTINGS, 200, config_map("orders", "orders-api-console-settings", saved))
    sign_in(client)

    page = client.get(ORDERS_API).text

    editor_inputs = re.findall(r"<input [^>]*data-setting-(?:name|value)[^>]*>", page)
    assert all(" name=" not in field for field in editor_inputs)
    textarea = re.search(r'<textarea name="settings"[^>]*>(.*?)</textarea>', page, re.DOTALL).group(1)
    assert textarea == "ORDERS_CURRENCY=EUR\nORDERS_MAX_LINES=50\n"


def test_a_reader_gets_the_settings_editor_disabled(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    api_server.respond(
        CONSOLE_SETTINGS, 200, config_map("orders", "orders-api-console-settings", {"ORDERS_CURRENCY": "EUR"})
    )
    deny_every_change(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert '<input aria-label="Name" data-setting-name value="ORDERS_CURRENCY" placeholder="NAME" disabled>' in page
    assert '<button type="button" class="btn tonal" data-add-setting disabled>Add a setting</button>' in page


# Assets (P005-C01-AC5)


def test_the_actions_script_and_stylesheet_are_served_by_the_console(client, api_server):
    serve_orders_api_with_two_instances(api_server)
    sign_in(client)

    page = client.get(ORDERS_API).text

    assert '<script src="/static/actions.js" defer></script>' in page
    assert '<link rel="stylesheet" href="/static/actions.css">' in page
    assert client.get("/static/actions.js").status_code == 200
    assert client.get("/static/actions.css").status_code == 200
    assert "url(" not in (STATIC / "actions.css").read_text()
    assert "fetch(" not in (STATIC / "actions.js").read_text()
