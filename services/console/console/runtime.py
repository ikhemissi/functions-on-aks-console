"""An instance's actual environment and its processes (P003-C03; design D5-D7 of m3-debug-function-apps). The
environment is the main process's, as it runs; each variable is attributed to where the Deployment declares it, and
values that may come from a Secret are masked (D40), since the console cannot read Secrets to know their keys."""

import re
from dataclasses import dataclass

from console.app_settings import SECRET_MASK, ConfigMapReader

ENVIRONMENT_ARGV = ["cat", "/proc/1/environ"]
PROCESSES_ARGV = ["ps", "-eo", "pid,pcpu,rss,args", "--no-headers"]
# Variables Kubernetes sets for every container: the pod's name, and each Service's address in the namespace.
KUBERNETES_VARIABLE = re.compile(r"^(HOSTNAME|KUBERNETES_.*|.*_SERVICE_HOST|.*_SERVICE_PORT(_.*)?|.*_PORT(_.*)?)$")


@dataclass(frozen=True)
class EnvironmentVariable:
    name: str
    value: str
    source: str
    note: str = ""


@dataclass(frozen=True)
class Process:
    pid: int
    cpu_percent: float
    memory_mb: float
    command: str


def parse_environ(output: bytes) -> dict[str, str]:
    variables = {}
    for entry in output.split(b"\0"):
        name, separator, value = entry.decode("utf-8", errors="replace").partition("=")
        if name and separator:
            variables[name] = value
    return variables


def declared_sources(container, read_config_map: ConfigMapReader) -> tuple[dict[str, str], dict[str, str], list[str]]:
    """Where the container declares each name: (non-secret sources, secret sources, Secrets taken whole by envFrom)."""
    plain, secret, whole_secrets = {}, {}, []
    for env_source in container.env_from or []:
        prefix = env_source.prefix or ""
        if env_source.secret_ref is not None:
            whole_secrets.append(env_source.secret_ref.name)
            continue
        config_map_name = env_source.config_map_ref.name
        for key in read_config_map(config_map_name) or {}:
            plain[f"{prefix}{key}"] = f"config map {config_map_name}"
    # env entries override envFrom ones, as in Kubernetes.
    for variable in container.env or []:
        source_of_value = variable.value_from
        if source_of_value is not None and source_of_value.secret_key_ref is not None:
            secret[variable.name] = f"secret {source_of_value.secret_key_ref.name}"
            plain.pop(variable.name, None)
        else:
            plain[variable.name] = declared_source_of(source_of_value)
            secret.pop(variable.name, None)
    return plain, secret, whole_secrets


def declared_source_of(value_from) -> str:
    if value_from is None:
        return "deployment"
    if value_from.config_map_key_ref is not None:
        return f"config map {value_from.config_map_key_ref.name}"
    return "Kubernetes"


def attribute_environment(
    variables: dict[str, str], container, read_config_map: ConfigMapReader
) -> list[EnvironmentVariable]:
    plain, secret, whole_secrets = declared_sources(container, read_config_map)
    attributed = []
    for name in sorted(variables):
        attributed.append(attribute_variable(name, variables[name], plain, secret, whole_secrets))
    return attributed


def attribute_variable(
    name: str, value: str, plain: dict[str, str], secret: dict[str, str], whole_secrets: list[str]
) -> EnvironmentVariable:
    if name in secret:
        return EnvironmentVariable(name, SECRET_MASK, secret[name], "from a Secret")
    if name in plain:
        return EnvironmentVariable(name, value, plain[name])
    if KUBERNETES_VARIABLE.match(name):
        return EnvironmentVariable(name, value, "Kubernetes")
    if whole_secrets:
        secrets = ", ".join(whole_secrets)
        return EnvironmentVariable(name, SECRET_MASK, "image or secret", f"may come from secret {secrets}")
    return EnvironmentVariable(name, value, "image or runtime")


def parse_processes(output: bytes) -> list[Process]:
    processes = []
    for line in output.decode("utf-8", errors="replace").splitlines():
        fields = line.split(maxsplit=3)
        if len(fields) < 4:
            continue
        pid, cpu, rss_kilobytes, command = fields
        processes.append(Process(int(pid), float(cpu), round(int(rss_kilobytes) / 1024, 1), command))
    return processes
