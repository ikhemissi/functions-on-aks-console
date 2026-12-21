"""Looking inside an instance (P003): the command console, the file browser, the environment and the processes, and
who may open them (design D1-D9 of m3-debug-function-apps), against the fake API server and a fake exec."""

import base64
import re
from datetime import timedelta

from console import instances as instances_module
from console import shell
from console.instances import DOWNLOAD_LIMITS, CommandResult, ExecLimits
from tests.conftest import USER_AKS_TOKEN, sign_in
from tests.fake_api_server import config_map, deployment, pod, pod_list

ORDERS_INSTANCE = "/apps/orders/orders-api/instances/orders-api-a"
APP_DIRECTORY = "/home/site/wwwroot"
SECRET_ENV = [
    {"name": "FUNCTIONS_WORKER_RUNTIME", "value": "python"},
    {"name": "STORAGE_KEY", "valueFrom": {"secretKeyRef": {"name": "orders-secrets", "key": "storage-key"}}},
]


def serve_orders_api(api_server, env: list[dict] | None = None, env_from: list[dict] | None = None) -> None:
    orders_api = deployment("orders", "orders-api", desired=1, env=env, env_from=env_from)
    api_server.respond("/apis/apps/v1/namespaces/orders/deployments/orders-api", 200, orders_api)
    api_server.respond("/api/v1/namespaces/orders/pods", 200, pod_list(pod("orders", "orders-api", "orders-api-a")))


def console_command(directory: str, command: str) -> list[str]:
    return shell.grouped_command_argv(directory, command)


def run_in_console(client, command: str):
    page = client.get(f"{ORDERS_INSTANCE}/console").text
    token = re.search(r'name="change_token" value="([^"]+)"', page).group(1)
    client.post(f"{ORDERS_INSTANCE}/console", data={"change_token": token, "command": command})
    return client.get(f"{ORDERS_INSTANCE}/console")


# Command console (P003-C01)


def test_a_debugger_runs_a_command_in_the_instance_as_themselves(client, api_server, instances):
    serve_orders_api(api_server)
    instances.answer(console_command(APP_DIRECTORY, "ls /home/site/wwwroot"), stdout=b"function_app.py\nhost.json\n")
    sign_in(client)

    page = run_in_console(client, "ls /home/site/wwwroot")

    assert "host.json" in page.text
    assert "Exit code 0" in page.text
    call = instances.calls[-1]
    assert call.authorization == f"Bearer {USER_AKS_TOKEN}"
    assert (call.instance.pod, call.instance.container) == ("orders-api-a", "orders-api")


def test_the_working_directory_is_kept_between_commands(client, api_server, instances):
    serve_orders_api(api_server)
    instances.answer(console_command(APP_DIRECTORY, "cd /tmp"), stdout=b"/tmp\n")
    instances.answer(console_command("/tmp", "cat notes.txt"), stdout=b"hello\n")
    sign_in(client)

    run_in_console(client, "cd /tmp")
    page = run_in_console(client, "cat notes.txt")

    assert instances.calls[-1].argv == console_command("/tmp", "cat notes.txt")
    assert "hello" in page.text
    assert "<code>/tmp&gt;</code>" in page.text


def test_a_reader_is_refused_the_console_with_the_role_needed(client, api_server, instances):
    serve_orders_api(api_server)
    api_server.deny("create", "pods/exec", "orders")
    sign_in(client)

    response = client.get(f"{ORDERS_INSTANCE}/console")

    assert response.status_code == 403
    assert "Functions console debugger role" in response.text
    assert instances.calls == []


def test_an_exec_the_api_server_refuses_says_which_role_is_needed(client, api_server, instances):
    serve_orders_api(api_server)
    api_server.is_access_review_refused = True
    instances.is_exec_refused = True
    sign_in(client)

    response = client.get(f"{ORDERS_INSTANCE}/environment")

    assert response.status_code == 403
    assert "Functions console debugger role" in response.text


def test_a_refused_access_review_lets_the_api_server_decide_on_the_exec(client, api_server, instances):
    serve_orders_api(api_server)
    api_server.is_access_review_refused = True
    instances.answer(["ps", "-eo", "pid,pcpu,rss,args", "--no-headers"], stdout=b"    1  0.0  3200 sleep\n")
    sign_in(client)

    response = client.get(f"{ORDERS_INSTANCE}/processes")

    assert response.status_code == 200
    assert "Alex Developer" in response.text


def test_an_instance_of_another_app_is_not_opened(client, api_server, instances):
    serve_orders_api(api_server)
    sign_in(client)

    response = client.get("/apps/orders/orders-api/instances/invoice-worker-a/console")

    assert response.status_code == 404
    assert instances.calls == []


def test_a_command_without_the_sessions_token_is_not_run(client, api_server, instances):
    serve_orders_api(api_server)
    sign_in(client)

    response = client.post(f"{ORDERS_INSTANCE}/console", data={"change_token": "guessed", "command": "id"})

    assert response.status_code == 403
    assert instances.calls == []


def test_a_command_stopped_at_the_time_limit_says_so_and_its_process_group_is_interrupted(
    client, api_server, instances, monkeypatch
):
    monkeypatch.setattr(shell, "POSTED_COMMAND_LIMITS", ExecLimits(timeout_seconds=0.2, max_output_bytes=1_000))
    monkeypatch.setattr(instances_module, "STOP_GRACE_SECONDS", 0.1)
    serve_orders_api(api_server)
    stopped = CommandResult(stdout=b"", stderr=b"", exit_code=None, is_timed_out=True)
    instances.answer_with(console_command(APP_DIRECTORY, "sleep 60"), stopped)
    sign_in(client)

    page = run_in_console(client, "sleep 60")

    assert "Stopped after 0.2 seconds, the limit for a command." in page.text
    stop = instances.calls[-1]
    assert stop.argv == ["/bin/sh", "-c", "kill -INT -4242"]
    assert stop.authorization == f"Bearer {USER_AKS_TOKEN}"


def test_an_image_without_setsid_runs_the_command_alone_and_says_so(client, api_server, instances):
    serve_orders_api(api_server)
    instances.is_setsid_missing = True
    instances.answer(shell.ungrouped_command_argv(APP_DIRECTORY, "ls"), stdout=b"host.json\n")
    sign_in(client)

    page = run_in_console(client, "ls")

    assert "host.json" in page.text
    assert "setsid: not found" not in page.text
    assert shell.NO_PROCESS_GROUP_NOTE.replace("'", "&#39;") in page.text


def test_limits_are_described_in_seconds_or_minutes():
    assert shell.duration_of(30) == "30 seconds"
    assert shell.duration_of(300) == "5 minutes"


def test_a_console_unused_for_ten_minutes_closes_and_says_so(client, api_server, instances, clock):
    serve_orders_api(api_server)
    instances.answer(console_command(APP_DIRECTORY, "cd /tmp"), stdout=b"/tmp\n")
    sign_in(client)
    run_in_console(client, "cd /tmp")

    clock.advance(timedelta(minutes=10))
    page = client.get(f"{ORDERS_INSTANCE}/console")

    assert "closed after 10 minutes without a command" in page.text
    assert f"<code>{APP_DIRECTORY}&gt;</code>" in page.text
    assert "cd /tmp" not in page.text


# Files (P003-C02)


def test_a_directory_lists_its_entries_directories_first(client, api_server, instances):
    serve_orders_api(api_server)
    listing = (
        b"f\t120\t1765875600.0\thost.json\0d\t4096\t1765875600.0\t.python_packages\0f\t900\t1765875600.0\torders.py\0"
    )
    instances.answer(
        ["find", APP_DIRECTORY, "-mindepth", "1", "-maxdepth", "1", "-printf", r"%y\t%s\t%T@\t%f\0"], listing
    )
    sign_in(client)

    response = client.get(f"{ORDERS_INSTANCE}/files?path={APP_DIRECTORY}")

    names = re.findall(r'<td><a href="[^"]+">([^<]+)</a></td>', response.text)
    assert names == [".python_packages/", "host.json", "orders.py"]
    assert "2025-12-16 09:00 UTC" in response.text


def test_a_file_name_with_shell_characters_is_given_as_an_argument(client, api_server, instances):
    serve_orders_api(api_server)
    sign_in(client)

    client.get(f"{ORDERS_INSTANCE}/files/download", params={"path": "/home/site/wwwroot/a;rm -rf x"})

    assert instances.calls[0].argv == ["stat", "--printf", r"%F\t%s", "--", "/home/site/wwwroot/a;rm -rf x"]
    assert len(instances.calls) == 1


def test_a_downloaded_file_has_the_exact_content(client, api_server, instances):
    serve_orders_api(api_server)
    content = b'{\n  "version": "2.0"\n}\n\x00\xff'
    host_json = f"{APP_DIRECTORY}/host.json"
    instances.answer(["stat", "--printf", r"%F\t%s", "--", host_json], stdout=f"regular file\t{len(content)}".encode())
    instances.answer(["base64", "-w", "0", "--", host_json], stdout=base64.b64encode(content))
    sign_in(client)

    response = client.get(f"{ORDERS_INSTANCE}/files/download", params={"path": host_json})

    assert response.status_code == 200
    assert response.content == content
    assert response.headers["content-disposition"] == 'attachment; filename="host.json"'
    assert instances.calls[-1].limits == DOWNLOAD_LIMITS


def test_a_file_above_100_mb_is_refused_with_its_size(client, api_server, instances):
    serve_orders_api(api_server)
    large_file = "/tmp/dump.bin"
    instances.answer(["stat", "--printf", r"%F\t%s", "--", large_file], stdout=b"regular file\t209715200")
    sign_in(client)

    response = client.get(f"{ORDERS_INSTANCE}/files/download", params={"path": large_file})

    assert response.status_code == 400
    assert "The file is 200 MB; downloads are limited to 100 MB." in response.text
    assert len(instances.calls) == 1


def test_no_argument_sent_to_an_instance_holds_a_nul_character(client, api_server, instances):
    """An exec argument with a NUL fails in the instance ("invalid argument", seen on the cluster 2026-12-16)."""
    serve_orders_api(api_server)
    sign_in(client)

    client.get(f"{ORDERS_INSTANCE}/files?path={APP_DIRECTORY}")
    client.get(f"{ORDERS_INSTANCE}/files/download", params={"path": f"{APP_DIRECTORY}/host.json"})

    assert instances.calls
    assert all("\0" not in argument for call in instances.calls for argument in call.argv)


# Environment and processes (P003-C03)


def environment_rows(html: str) -> dict[str, tuple[str, str]]:
    rows = re.findall(r"<tr><td>([^<]+)</td><td>([^<]+)</td><td>(.*?)</td></tr>", html)
    return {name: (source, value) for name, source, value in rows}


def test_the_environment_shows_runtime_variables_and_masks_secret_ones(client, api_server, instances):
    console_settings = [{"configMapRef": {"name": "orders-api-console-settings", "optional": True}}]
    serve_orders_api(api_server, env=SECRET_ENV, env_from=console_settings)
    settings_path = "/api/v1/namespaces/orders/configmaps/orders-api-console-settings"
    api_server.respond(
        settings_path, 200, config_map("orders", "orders-api-console-settings", {"ORDERS_CURRENCY": "EUR"})
    )
    environ = b"FUNCTIONS_WORKER_RUNTIME=python\0STORAGE_KEY=s3cr3t\0ORDERS_CURRENCY=EUR\0HOSTNAME=orders-api-a\0PATH=/usr/bin\0"
    instances.answer(["cat", "/proc/1/environ"], stdout=environ)
    sign_in(client)

    rows = environment_rows(client.get(f"{ORDERS_INSTANCE}/environment").text)

    assert rows["FUNCTIONS_WORKER_RUNTIME"] == ("deployment", "python")
    assert rows["STORAGE_KEY"][0] == "secret orders-secrets"
    assert "s3cr3t" not in rows["STORAGE_KEY"][1]
    assert rows["ORDERS_CURRENCY"] == ("config map orders-api-console-settings", "EUR")
    assert rows["HOSTNAME"] == ("Kubernetes", "orders-api-a")
    assert rows["PATH"] == ("image or runtime", "/usr/bin")


def test_with_a_whole_secret_in_env_from_unexplained_variables_are_masked(client, api_server, instances):
    serve_orders_api(api_server, env_from=[{"secretRef": {"name": "orders-secrets"}}])
    instances.answer(["cat", "/proc/1/environ"], stdout=b"API_KEY=k3y\0HOSTNAME=orders-api-a\0")
    sign_in(client)

    page = client.get(f"{ORDERS_INSTANCE}/environment").text

    assert "k3y" not in page
    assert "may come from secret orders-secrets" in page
    assert environment_rows(page)["HOSTNAME"] == ("Kubernetes", "orders-api-a")


PS_OUTPUT = b"    1  0.0  3200 /bin/sh /opt/startup/start.sh\n   17  2.5 98304 /azure-functions-host/Microsoft.Azure.WebJobs.Script.WebHost\n"


def test_the_processes_show_id_cpu_memory_and_command(client, api_server, instances):
    serve_orders_api(api_server)
    instances.answer(["ps", "-eo", "pid,pcpu,rss,args", "--no-headers"], stdout=PS_OUTPUT)
    sign_in(client)

    page = client.get(f"{ORDERS_INSTANCE}/processes").text

    assert "<tr><td>17</td><td>2.5</td><td>96.0</td><td>/azure-functions-host/" in page
    assert f'data-refresh-url="{ORDERS_INSTANCE}/processes/table" data-refresh-seconds="5"' in page
    assert '<script src="/static/instance.js" defer></script>' in page


def test_the_processes_table_alone_is_served_for_the_refresh(client, api_server, instances):
    serve_orders_api(api_server)
    instances.answer(["ps", "-eo", "pid,pcpu,rss,args", "--no-headers"], stdout=PS_OUTPUT)
    sign_in(client)

    response = client.get(f"{ORDERS_INSTANCE}/processes/table")

    assert response.text.lstrip().startswith("<table>")
    assert "<tr><td>1</td><td>0.0</td><td>3.1</td><td>/bin/sh /opt/startup/start.sh</td></tr>" in response.text
