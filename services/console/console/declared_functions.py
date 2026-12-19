"""The functions of a Function app and their triggers, as its team declares them on the Deployment (D51): Kubernetes
does not know an app's functions, so the annotation is the contract, like the label that marks the app (ADR-0003).
An app without it shows the scalers KEDA uses, or that nothing is declared."""

from dataclasses import dataclass

FUNCTIONS_ANNOTATION = "functions-console/functions"


@dataclass(frozen=True)
class DeclaredFunction:
    name: str
    trigger: str


def declared_functions(deployment) -> tuple[DeclaredFunction, ...]:
    """One function per line of the annotation, `name: trigger`; lines without both parts are left out."""
    annotations = deployment.metadata.annotations or {}
    declared = []
    for line in annotations.get(FUNCTIONS_ANNOTATION, "").splitlines():
        name, separator, trigger = line.partition(":")
        if separator and name.strip() and trigger.strip():
            declared.append(DeclaredFunction(name.strip(), trigger.strip()))
    return tuple(declared)


def trigger_summary(functions: tuple[DeclaredFunction, ...], keda_triggers: tuple[str, ...]) -> str:
    """What the app list shows: the declared triggers, else KEDA's scalers, else nothing."""
    if functions:
        return "; ".join(dict.fromkeys(function.trigger for function in functions))
    if keda_triggers:
        return ", ".join(keda_triggers) + " (KEDA)"
    return ""
