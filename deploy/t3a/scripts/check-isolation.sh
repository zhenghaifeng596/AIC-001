#!/bin/sh
# SP-02 isolation checks for the T3-A Compose project.
#
# The script inspects only the new T3-A project, its two T3-A networks and
# short-lived probes with no mounts. It never touches the existing 8000 API or
# 55433 database.
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
T3A_DIR="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$T3A_DIR/../.." && pwd)"
T3A_RUNTIME_DIR="${T3A_RUNTIME_DIR:-$HOME/AIC001-T3A-Runtime-20270102}"
export T3A_RUNTIME_DIR

INTERNAL_NET="aic001-t3a-internal-20270102"
INGRESS_NET="aic001-t3a-ingress-20270102"
PYTHON_IMAGE="public.ecr.aws/docker/library/python@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f"

if [ ! -f "$T3A_RUNTIME_DIR/.provisioned" ]; then
  echo "T3A runtime is not provisioned." >&2
  exit 1
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/aic001-t3a-isolation.XXXXXX")"
chmod 700 "$TMP_DIR"
trap 'rm -rf "$TMP_DIR"' EXIT HUP INT TERM

CONFIG_JSON="$TMP_DIR/compose-config.json"
CONTAINERS_JSON="$TMP_DIR/containers.json"
NETWORKS_JSON="$TMP_DIR/networks.json"

"$T3A_DIR/scripts/compose.sh" config --format json >"$CONFIG_JSON"
CONTAINER_IDS="$("$T3A_DIR/scripts/compose.sh" ps -aq)"
if [ -z "$CONTAINER_IDS" ]; then
  echo "No T3-A containers exist yet; create the project first." >&2
  exit 1
fi
# shellcheck disable=SC2086
docker inspect $CONTAINER_IDS >"$CONTAINERS_JSON"
docker network inspect "$INTERNAL_NET" "$INGRESS_NET" >"$NETWORKS_JSON"

python3 - "$T3A_RUNTIME_DIR" "$REPO_ROOT" "$CONFIG_JSON" "$CONTAINERS_JSON" "$NETWORKS_JSON" <<'PY'
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

runtime, repo, config_path, containers_path, networks_path = sys.argv[1:]
config = json.loads(Path(config_path).read_text(encoding="utf-8"))
containers = json.loads(Path(containers_path).read_text(encoding="utf-8"))
networks = {
    entry["Name"]: entry
    for entry in json.loads(Path(networks_path).read_text(encoding="utf-8"))
}
services = config["services"]
expected_services = {
    "db",
    "migrate",
    "api",
    "edge",
    "ops-exporter",
    "alert-sink",
    "backup",
    "prometheus",
    "alertmanager",
}
assert set(services) == expected_services, sorted(services)

assert config["networks"]["backend"]["internal"] is True
assert not config["networks"]["ingress"].get("internal", False)
ingress_opts = config["networks"]["ingress"].get("driver_opts", {})
assert ingress_opts.get("com.docker.network.bridge.enable_ip_masquerade") == "false"
assert networks["aic001-t3a-internal-20270102"]["Internal"] is True
assert networks["aic001-t3a-ingress-20270102"]["Internal"] is False
assert networks["aic001-t3a-ingress-20270102"].get("Options", {}).get(
    "com.docker.network.bridge.enable_ip_masquerade"
) == "false"

expected_ports = {
    "8443": ("10443", "127.0.0.1"),
    "8080": ("10080", "127.0.0.1"),
}
for name, service in services.items():
    networks_for_service = sorted((service.get("networks") or {}).keys())
    expected_networks = ["backend", "ingress"] if name == "edge" else ["backend"]
    assert networks_for_service == expected_networks, (name, networks_for_service)
    assert service.get("read_only") is True, name
    assert service.get("privileged") is not True, name
    assert service.get("network_mode") != "host", name
    assert service.get("pid") != "host", name
    cap_add = sorted(service.get("cap_add") or [])
    if name == "edge":
        assert cap_add == ["NET_ADMIN", "SETGID", "SETUID"], cap_add
    else:
        assert not cap_add, (name, cap_add)
    ports = service.get("ports") or []
    if name != "edge":
        assert not ports, (name, ports)
    else:
        actual = {
            str(port["published"]): (str(port["target"]), port["host_ip"])
            for port in ports
        }
        assert actual == expected_ports, actual
    for volume in service.get("volumes") or []:
        source = str(volume.get("source", ""))
        target = str(volume.get("target", ""))
        assert "/var/run/docker.sock" not in source and "/var/run/docker.sock" not in target
        assert source != "/", (name, source)

allowed_prefixes = [
    os.path.realpath(os.path.join(runtime, "secrets")),
    os.path.realpath(os.path.join(runtime, "backups")),
    os.path.realpath(os.path.join(repo, "deploy", "t3a")),
]
managed_system_destinations = {
    "/etc/hosts",
    "/etc/hostname",
    "/etc/resolv.conf",
}
seen_services = set()
edge_found = False
for container in containers:
    labels = container.get("Config", {}).get("Labels", {}) or {}
    project = labels.get("com.docker.compose.project")
    service = labels.get("com.docker.compose.service")
    assert project == "aic001-t3a", (container.get("Name"), project)
    assert service in expected_services, service
    seen_services.add(service)
    host_config = container.get("HostConfig", {})
    assert host_config.get("Privileged") is not True, service
    assert host_config.get("ReadonlyRootfs") is True, service
    assert host_config.get("PidMode") not in {"host", "container:"}, service
    assert host_config.get("IpcMode") not in {"host"}, service
    assert host_config.get("NetworkMode") != "host", service
    assert host_config.get("Devices") in (None, []), service
    if service == "db":
        assert not host_config.get("CapDrop") or "ALL" not in host_config.get("CapDrop", [])
    else:
        assert "ALL" in (host_config.get("CapDrop") or []), service
    container_cap_add = sorted(
        name.removeprefix("CAP_") for name in (host_config.get("CapAdd") or [])
    )
    if service == "edge":
        assert container_cap_add == ["NET_ADMIN", "SETGID", "SETUID"], container_cap_add
    else:
        assert not container_cap_add, (service, container_cap_add)
    assert "no-new-privileges:true" in (host_config.get("SecurityOpt") or []), service
    log_config = host_config.get("LogConfig") or {}
    assert log_config.get("Type") == "json-file", (service, log_config)
    assert log_config.get("Config", {}).get("max-size") == "10m", (service, log_config)
    assert log_config.get("Config", {}).get("max-file") == "3", (service, log_config)

    for mount in container.get("Mounts", []):
        source = os.path.realpath(str(mount.get("Source", "")))
        destination = str(mount.get("Destination", ""))
        assert "/var/run/docker.sock" not in source
        assert "/var/run/docker.sock" not in destination
        if mount.get("Type") == "volume":
            assert str(mount.get("Name", "")).startswith("aic001-t3a-"), (
                service,
                mount,
            )
        elif mount.get("Type") == "bind":
            if destination in managed_system_destinations:
                continue
            assert any(
                source == prefix or source.startswith(prefix + os.sep)
                for prefix in allowed_prefixes
            ), (service, source, destination)
        else:
            raise AssertionError((service, mount))

    bindings = host_config.get("PortBindings") or {}
    if service == "edge":
        edge_found = True
        by_target = {
            str(target).split("/")[0]: bindings[target]
            for target in bindings
        }
        assert set(by_target) == {"10443", "10080"}, by_target
        assert by_target["10443"][0]["HostIp"] == "127.0.0.1"
        assert by_target["10443"][0]["HostPort"] == "8443"
        assert by_target["10080"][0]["HostIp"] == "127.0.0.1"
        assert by_target["10080"][0]["HostPort"] == "8080"
    else:
        assert not bindings, (service, bindings)

    runtime_networks = sorted(
        (container.get("NetworkSettings", {}).get("Networks") or {}).keys()
    )
    if runtime_networks:
        expected = ["aic001-t3a-internal-20270102"]
        if service == "edge":
            expected = [
                "aic001-t3a-internal-20270102",
                "aic001-t3a-ingress-20270102",
            ]
        assert runtime_networks == sorted(expected), (service, runtime_networks)

assert seen_services == expected_services, (seen_services, expected_services)
assert edge_found

print("compose_and_container_isolation_checks=PASS")
print("t3a_containers=" + ",".join(sorted(seen_services)))
print("published_ports=127.0.0.1:8080->edge:10080,127.0.0.1:8443->edge:10443")
print("no_docker_socket_no_privileged_no_host_namespace=YES")
print("root_filesystem_read_only=YES")
print("runtime_networks=internal-only+edge-only-ingress")
PY

probe_egress() {
  network="$1"
  docker run --rm --pull=never --network "$network" \
    --read-only --cap-drop=ALL --security-opt=no-new-privileges:true \
    --entrypoint python "$PYTHON_IMAGE" -c '
import json, socket
results = {}
for label, host, port in (
    ("internet_ip_443", "1.1.1.1", 443),
    ("internet_dns_443", "pypi.org", 443),
    ("host_docker_internal_8000", "host.docker.internal", 8000),
):
    try:
        with socket.create_connection((host, port), timeout=3):
            results[label] = "reachable"
    except OSError:
        results[label] = "blocked"
print(json.dumps(results, sort_keys=True))
'
}

INTERNAL_PROBE="$(probe_egress "$INTERNAL_NET")"
echo "internal_network_probe=$INTERNAL_PROBE"
echo "ingress_egress_is_tested_on_the_actual_Edge_image_with_its_output_firewall"

python3 - "$INTERNAL_PROBE" <<'PY'
import json
import sys

internal = json.loads(sys.argv[1])
if internal.get("internet_ip_443") != "blocked" or internal.get("internet_dns_443") != "blocked":
    raise SystemExit("internal network is not isolated from Internet egress")
print("internet_egress_blocked=YES")
print("host_gateway_probe_recorded=YES")
PY

set +e
EDGE_EGRESS_OUTPUT="$("$T3A_DIR/scripts/compose.sh" run --rm --no-deps -T \
  -e T3A_EDGE_TEST_MODE=egress-check edge 2>&1)"
EDGE_EGRESS_RC=$?
set -e
printf '%s\n' "$EDGE_EGRESS_OUTPUT"
if [ "$EDGE_EGRESS_RC" -ne 0 ] || ! printf '%s\n' "$EDGE_EGRESS_OUTPUT" | grep -q '^EDGE_EGRESS_CHECK=PASS$'; then
  echo "Edge egress firewall check failed." >&2
  exit 1
fi
echo "ISOLATION_CHECKS=PASS"
