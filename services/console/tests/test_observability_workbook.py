"""The function apps workbook template (infra/workbooks/function-apps.json) renders to valid JSON and uses every query of
infra/workbooks/queries/ (P004-C01 to C03, design D4). Terraform renders it with templatefile; these tests stand in for
it with sample values, offline."""

import json
import re
from pathlib import Path

WORKBOOKS = Path(__file__).parents[3] / "infra" / "workbooks"
TEMPLATE = WORKBOOKS / "function-apps.json"
QUERY_FILES = sorted((WORKBOOKS / "queries").glob("*.kql"))

QUERY_PLACEHOLDER = re.compile(r'\$\{jsonencode\(queries\["([a-z0-9-]+)"\]\)\}')
ENCODED_PLACEHOLDER = re.compile(r"\$\{jsonencode\(([a-z_]+)\)\}")
PLAIN_PLACEHOLDER = re.compile(r"\$\{([a-z_]+)\}")
SAMPLE_VALUES = {
    "workspace_id": "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-demo/providers/"
    "Microsoft.OperationalInsights/workspaces/log-demo",
    "application_insights_id": "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-demo/providers/"
    "Microsoft.Insights/components/appi-demo",
    "cluster_id": "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-demo/providers/"
    "Microsoft.ContainerService/managedClusters/aks-demo",
    "node_resource_group": "MC_rg-demo_aks-demo_francecentral",
    "cluster_cost_query": '{"version":"ARMEndpoint/1.0","method":"POST"}',
}


def render(template: str) -> str:
    queries = {path.stem: path.read_text() for path in QUERY_FILES}
    rendered = QUERY_PLACEHOLDER.sub(lambda match: json.dumps(queries[match[1]]), template)
    rendered = ENCODED_PLACEHOLDER.sub(lambda match: json.dumps(SAMPLE_VALUES[match[1]]), rendered)
    return PLAIN_PLACEHOLDER.sub(lambda match: SAMPLE_VALUES[match[1]], rendered)


def cost_tab_steps() -> dict:
    workbook = json.loads(render(TEMPLATE.read_text()))
    cost_tab = next(item for item in workbook["items"] if item["name"] == "cost-tab")
    return {step["name"]: step for step in cost_tab["content"]["items"]}


def test_the_rendered_workbook_is_valid_json_with_no_placeholder_left():
    rendered = render(TEMPLATE.read_text())

    workbook = json.loads(rendered)

    assert workbook["version"] == "Notebook/1.0"
    assert "${" not in rendered


def test_every_query_file_is_used_by_the_workbook():
    assert QUERY_FILES, "no query file found"

    used = set(QUERY_PLACEHOLDER.findall(TEMPLATE.read_text()))

    assert {path.stem for path in QUERY_FILES} - used == set()


def test_the_workbook_has_the_usage_errors_and_cost_tabs():
    workbook = json.loads(render(TEMPLATE.read_text()))

    tabs = {item["conditionalVisibility"]["value"] for item in workbook["items"] if item["type"] == 12}

    assert tabs == {"usage", "errors", "cost"}


def test_namespace_and_app_default_to_their_first_value_rather_than_any_one():
    workbook = json.loads(render(TEMPLATE.read_text()))
    parameters = next(item for item in workbook["items"] if item["name"] == "parameters")["content"]["parameters"]

    dropdowns = {parameter["name"]: parameter for parameter in parameters if parameter["name"] in ("Namespace", "App")}

    assert set(dropdowns) == {"Namespace", "App"}
    for dropdown in dropdowns.values():
        assert "value::1" not in json.dumps(dropdown)
        assert "selected = row_number() == 1" in dropdown["query"]


def test_the_cost_view_no_longer_reads_a_cluster_daily_cost_text_parameter():
    rendered = render(TEMPLATE.read_text())

    assert "ClusterDailyCost" not in rendered
    assert all(step["type"] != 9 for step in cost_tab_steps().values())


def test_cost_per_app_merges_the_app_shares_with_the_cluster_cost_of_the_day():
    steps = cost_tab_steps()
    shares_query = steps["app-share-per-day"]["content"]["query"]

    for name in ("cost-per-app-per-day", "cost-per-app-per-day-chart"):
        merge_step = steps[name]["content"]
        merge = json.loads(merge_step["query"])
        (join,) = merge["merges"]
        cost_column = next(column for column in merge["projectRename"] if column.get("mergedName") == "cost")

        assert merge_step["queryType"] == 7
        assert (join["leftTable"], join["rightTable"]) == ("app-share-per-day", "cluster-cost-per-day")
        assert join["mergeType"] == "leftouter"
        assert (join["leftColumn"], join["rightColumn"]) == ("cost_date", "usage_day")
        assert '["share"] * ["cluster_cost"]' in cost_column["newItemData"][0]["criteriaContext"]["resultVal"]
    assert 'cost_date = toint(format_datetime(usage_day, "yyyyMMdd"))' in shares_query
    assert steps["cluster-cost-per-day"]["content"]["queryType"] == 12


def test_the_instances_chart_shows_zero_for_bins_without_a_running_pod():
    workbook = json.loads(render(TEMPLATE.read_text()))
    usage_tab = next(item for item in workbook["items"] if item["name"] == "usage-tab")
    instances_step = next(step for step in usage_tab["content"]["items"] if step["name"] == "instances")

    query = instances_step["content"]["query"]

    assert "make-series instances = dcount(Name) default = 0 on TimeGenerated" in query
    assert "from {TimeRange:start} to {TimeRange:end} step 5m" in query
    assert "summarize" not in query
    assert instances_step["content"]["timeContextFromParameter"] == "TimeRange"


def test_the_namespace_and_app_lists_do_not_follow_the_time_range():
    workbook = json.loads(render(TEMPLATE.read_text()))
    parameters = next(item for item in workbook["items"] if item["name"] == "parameters")["content"]["parameters"]
    lists = {parameter["name"]: parameter for parameter in parameters if parameter["name"] in ("Namespace", "App")}

    for parameter in lists.values():
        assert "timeContextFromParameter" not in parameter
        assert "{TimeRange}" not in parameter["query"]
        assert "ago(30d)" in parameter["query"]
