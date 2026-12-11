"""The logs of a Function app's instances (P001-C04, design D8), always read with the signed-in user's token: a live
stream that follows every instance, one `pods/log` request each, and tags each line with its instance; and the last
lines an instance wrote before its latest restart. The WebSocket that carries the live lines is in console.log_socket.

Each followed instance has its own thread, because the Kubernetes client reads a followed log with blocking calls.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass

import urllib3
from kubernetes import client as kubernetes

from console import cluster
from console.settings import Settings

# How often the stream lists the app's instances again, so that new ones join it (P001-C04-AC2, decision D24).
RELIST_SECONDS = 5.0
# The lines of each instance shown when the stream opens; an instance that joins later is followed from its first line.
OPENING_TAIL_LINES = 100
PREVIOUS_LOG_LINES = 500


class InstanceNotFoundError(Exception):
    """The app has no instance of that name."""


@dataclass(frozen=True)
class LogLine:
    instance: str
    time: str
    text: str


def parse_log_line(instance: str, raw_line: bytes) -> LogLine:
    """A line of `pods/log` with `timestamps`: the time the container wrote it, a space, then the text."""
    time, _, text = raw_line.decode("utf-8", errors="replace").rstrip("\r\n").partition(" ")
    return LogLine(instance=instance, time=time, text=text)


def app_container_name(deployment) -> str:
    """The Functions host is the app's first container (decision D15); a sidecar's logs are not the app's."""
    return deployment.spec.template.spec.containers[0].name


def restart_count(pod, container: str) -> int:
    for status in pod.status.container_statuses or []:
        if status.name == container:
            return status.restart_count
    return 0


class AppLogStream:
    """Follows every instance of one app until closed, and hands each line to `on_line` from the instance's thread.

    An instance is followed once per container run: when its container restarts, the next listing follows the new
    container, whose log starts empty, so no line is sent twice.
    """

    def __init__(
        self,
        open_api_client: Callable[[], kubernetes.ApiClient],
        deployment,
        on_line: Callable[[LogLine], None],
    ) -> None:
        self._open_api_client = open_api_client
        self._deployment = deployment
        self._container = app_container_name(deployment)
        self._on_line = on_line
        self._lock = threading.Lock()
        self._followed_runs: set[tuple[str, int]] = set()
        self._open_responses: dict[tuple[str, int], urllib3.HTTPResponse] = {}
        self._is_closed = False
        self._has_listed_instances = False

    def join_new_instances(self) -> int:
        """Follows the instances not followed yet; returns how many instances the app has now."""
        with self._open_api_client() as api_client:
            pods = cluster.list_instances(api_client, self._deployment)
        tail_lines = None if self._has_listed_instances else OPENING_TAIL_LINES
        self._has_listed_instances = True
        for pod in pods:
            container_run = (pod.metadata.name, restart_count(pod, self._container))
            with self._lock:
                if self._is_closed or container_run in self._followed_runs:
                    continue
                self._followed_runs.add(container_run)
            threading.Thread(target=self._follow, args=(container_run, tail_lines), daemon=True).start()
        return len(pods)

    def close(self) -> None:
        """Ends every request to the cluster now, rather than when the instances next write a line (P001-C04-AC4)."""
        with self._lock:
            self._is_closed = True
            responses = list(self._open_responses.values())
        for response in responses:
            # shutdown() unblocks the follower thread waiting on the socket; close() alone would not.
            response.shutdown()
            response.close()

    def _follow(self, container_run: tuple[str, int], tail_lines: int | None) -> None:
        pod_name = container_run[0]
        namespace = self._deployment.metadata.namespace
        with self._open_api_client() as api_client:
            try:
                response = cluster.follow_instance_log(api_client, namespace, pod_name, self._container, tail_lines)
            except kubernetes.ApiException:
                # Most often the container has not started yet: the next listing tries again.
                with self._lock:
                    self._followed_runs.discard(container_run)
                return
            if not self._register(container_run, response):
                return
            try:
                self._forward_lines(pod_name, response)
            finally:
                with self._lock:
                    self._open_responses.pop(container_run, None)
                response.close()

    def _register(self, container_run: tuple[str, int], response: urllib3.HTTPResponse) -> bool:
        """Keeps the response so that close() can end it; False when the stream was closed in the meantime."""
        with self._lock:
            if not self._is_closed:
                self._open_responses[container_run] = response
                return True
        response.close()
        return False

    def _forward_lines(self, pod_name: str, response: urllib3.HTTPResponse) -> None:
        try:
            for raw_line in response:
                if self._is_closed:
                    return
                self._on_line(parse_log_line(pod_name, raw_line))
        except (urllib3.exceptions.HTTPError, OSError):
            # The connection ended: closed by close(), or the instance went away.
            return


def read_previous_log(settings: Settings, aks_token: str, namespace: str, name: str, instance: str) -> str | None:
    """The last lines of the instance before its latest restart (P001-C04-AC3), or None when it has not restarted."""
    with cluster.api_client_for(settings, aks_token) as api_client:
        deployment = cluster.read_labelled_deployment(api_client, namespace, name)
        instance_names = {pod.metadata.name for pod in cluster.list_instances(api_client, deployment)}
        if instance not in instance_names:
            raise InstanceNotFoundError
        container = app_container_name(deployment)
        return cluster.read_previous_log(api_client, namespace, instance, container, PREVIOUS_LOG_LINES)
