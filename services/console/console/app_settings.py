"""An app's settings as Kudu shows its environment (P001-C05): each name, where it comes from and its value. Values from a
Secret are masked and never read: the console's roles grant no access to Secrets (ADR-0002), so the console does not try.
"""

from collections.abc import Callable
from dataclasses import dataclass

SECRET_MASK = "••••"
SECRET_NOTE = "your role grants no access to secrets"

ConfigMapReader = Callable[[str], dict[str, str] | None]


@dataclass(frozen=True)
class Setting:
    name: str
    source: str
    value: str
    note: str = ""


def settings_of(container, read_config_map: ConfigMapReader) -> list[Setting]:
    """The settings of one container, in the order Kubernetes applies them: envFrom sources first, then env entries,
    which override them."""
    settings = []
    for env_source in container.env_from or []:
        settings += settings_from_env_source(env_source, read_config_map)
    for variable in container.env or []:
        settings.append(setting_from_variable(variable, read_config_map))
    return settings


def settings_from_env_source(env_source, read_config_map: ConfigMapReader) -> list[Setting]:
    prefix = env_source.prefix or ""
    if env_source.secret_ref is not None:
        # Listing a Secret's keys would mean reading the Secret.
        return [Setting(f"{prefix}* (every key)", f"secret {env_source.secret_ref.name}", SECRET_MASK, SECRET_NOTE)]
    config_map_name = env_source.config_map_ref.name
    source = f"config map {config_map_name}"
    data = read_config_map(config_map_name)
    if data is None:
        return [Setting(f"{prefix}* (every key)", source, "", "config map not found or not readable with your role")]
    return [Setting(f"{prefix}{key}", source, value) for key, value in sorted(data.items())]


def setting_from_variable(variable, read_config_map: ConfigMapReader) -> Setting:
    value_from = variable.value_from
    if value_from is None:
        return Setting(variable.name, "plain", variable.value or "")
    if value_from.secret_key_ref is not None:
        return Setting(variable.name, f"secret {value_from.secret_key_ref.name}", SECRET_MASK, SECRET_NOTE)
    if value_from.config_map_key_ref is not None:
        return setting_from_config_map_key(variable.name, value_from.config_map_key_ref, read_config_map)
    if value_from.field_ref is not None:
        return Setting(variable.name, "instance field", value_from.field_ref.field_path)
    if value_from.resource_field_ref is not None:
        return Setting(variable.name, "container resource", value_from.resource_field_ref.resource)
    return Setting(variable.name, "other", "", "source not shown by the console")


def setting_from_config_map_key(name: str, key_ref, read_config_map: ConfigMapReader) -> Setting:
    source = f"config map {key_ref.name}"
    data = read_config_map(key_ref.name)
    if data is None:
        return Setting(name, source, "", "config map not found or not readable with your role")
    if key_ref.key not in data:
        return Setting(name, source, "", f"key {key_ref.key} not found")
    return Setting(name, source, data[key_ref.key])
