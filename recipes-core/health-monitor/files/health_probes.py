"""Probes of the Health monitor: one per Critical service.

Each probe first asks systemd for the unit's state, then checks that the daemon itself answers. Every probe must
answer while mender-updated is installing an update, so none of them waits for an idle Mender daemon.
"""
import os
import subprocess
import time

from health_escalation import ProbeResult

# Fixed in the Core OS (ADR 0002): not configurable from /etc.
PROBE_TIMEOUT_S = 20

# The one list of Critical services in the Core OS: ci4rail-watchdog-generator (systemd-watchdog-policy) gives
# each of them its restart and start-limit settings. Order matters: when several services fail together, the first
# one is named. A hung containerd also stalls dockerd, so containerd comes first. The core API server drives updates
# through Mender, so it comes after the Mender daemons.
CRITICAL_SERVICES = [
    "NetworkManager.service",
    "containerd.service",
    "docker.service",
    "mender-authd.service",
    "mender-updated.service",
    "moducop-core-api-server.service",
]

# Daemon names for the journal, so a reboot message names e.g. dockerd as well as docker.service.
DAEMONS = {
    "NetworkManager.service": "NetworkManager",
    "containerd.service": "containerd",
    "docker.service": "dockerd",
    "mender-authd.service": "mender-auth daemon",
    "mender-updated.service": "mender-update daemon",
    "moducop-core-api-server.service": "core API server",
}

# Commands that only succeed if the daemon itself answers.
_LIVENESS = {
    "NetworkManager.service": [
        "busctl", "--timeout", str(PROBE_TIMEOUT_S), "--auto-start=no", "get-property",
        "org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager", "org.freedesktop.NetworkManager",
        "Version"],
    "containerd.service": ["ctr", "version"],
    "docker.service": ["docker", "info", "--format", "{{.ID}}"],
    # Answered by mender-authd without network access (FetchJwtToken would authenticate against the server).
    # The token is discarded.
    "mender-authd.service": [
        "busctl", "--timeout", str(PROBE_TIMEOUT_S), "--auto-start=no", "call", "io.mender.AuthenticationManager",
        "/io/mender/AuthenticationManager", "io.mender.Authentication1", "GetJwtToken"],
    # Answered by the server's update manager from its state, also while it runs an update.
    "moducop-core-api-server.service": [
        "curl", "--fail", "--silent", "--show-error", "--max-time", str(PROBE_TIMEOUT_S), "--output", "/dev/null",
        "http://127.0.0.1:8090/api/v1/software/core-os"],
}

_UNIT_PROPERTIES = ["ActiveState", "SubState", "MainPID", "ConditionResult"]


def probe(service: str, timeout: float = PROBE_TIMEOUT_S) -> ProbeResult:
    """Probe one Critical service; the whole probe gives up after `timeout` seconds."""
    deadline = time.monotonic() + timeout
    state = _run(["systemctl", "show", "--property", ",".join(_UNIT_PROPERTIES), service], deadline, timeout)
    if not isinstance(state, str):
        return state
    unit = dict(line.split("=", 1) for line in state.splitlines() if "=" in line)
    if unit.get("ActiveState") == "inactive" and unit.get("ConditionResult") == "no":
        # The Core OS doesn't run it on purpose, e.g. Mender daemons without connection settings.
        return ProbeResult.not_applicable("start condition not met")
    if unit.get("ActiveState") != "active":
        return ProbeResult.failed(f"unit is {unit.get('ActiveState')} ({unit.get('SubState')})")
    stopped = _stopped_main_process(unit.get("MainPID", "0"))
    if stopped:
        return ProbeResult.failed(stopped)
    if service in _LIVENESS:
        answer = _run(_LIVENESS[service], deadline, timeout)
        return answer if isinstance(answer, ProbeResult) else ProbeResult.ok()
    return ProbeResult.ok()


# Process states (proc(5)) of a main process that can't do any work. "D" (uninterruptible I/O) is left out:
# it is normal for mender-updated while it writes an update to eMMC.
_STOPPED_STATES = {"T": "stopped", "t": "stopped by a tracer", "Z": "a zombie", "X": "dead"}


def _stopped_main_process(main_pid):
    """Why the unit's main process can't work, or None. mender-updated has no IPC; this is what can be seen."""
    if main_pid in ("", "0"):
        return None
    try:
        with open(f"/proc/{main_pid}/stat") as stat:
            state = stat.read().rsplit(")", 1)[1].split()[0]
    except (OSError, IndexError):
        return f"main process {main_pid} is gone"
    if state in _STOPPED_STATES:
        return f"main process {main_pid} is {_STOPPED_STATES[state]}"
    return None


def _probe_env():
    """The monitor's environment without NOTIFY_SOCKET: only the monitor itself talks to systemd (NotifyAccess=main)."""
    return {k: v for k, v in os.environ.items() if k != "NOTIFY_SOCKET"}


def _run(command, deadline, timeout):
    """stdout of the command, or a failed ProbeResult. The command is killed at the probe's deadline."""
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, env=_probe_env(),
                              timeout=max(deadline - time.monotonic(), 0.01))
    except subprocess.TimeoutExpired:
        return ProbeResult.timeout(timeout)
    except OSError as error:
        return ProbeResult.failed(f"{command[0]}: {error.strerror}")
    if done.returncode != 0:
        message = done.stderr.strip().splitlines()
        return ProbeResult.failed(f"{command[0]} {command[1]}: "
                                  f"{message[-1] if message else f'exit status {done.returncode}'}")
    return done.stdout
