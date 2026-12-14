#!/usr/bin/env python3
"""Health monitor: probes the Critical services and reboots the device in an orderly way when one of them hangs.

Runs as ci4rail-health-monitor.service (Type=notify, WatchdogSec=): a hung monitor stops sending WATCHDOG=1 and
systemd reboots the device. All timings are fixed here, in the Core OS (ADR 0002).

Health state (read by commit gating through ci4rail-health-status):
  /run/ci4rail/health/healthy  exists iff the latest completed probe round found every Critical service healthy
  /run/ci4rail/health/status   one line: "healthy: ..." or "unhealthy: <service>: <why>"
Breadcrumb (read by the reset-reason classifier):
  /data/ci4rail/reset-reason/critical-service  the unit name of the service that caused the reboot
"""
import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

from health_escalation import FAILURES_TO_REBOOT, Escalation, Verdict
from health_probes import CRITICAL_SERVICES, PROBE_TIMEOUT_S, probe

# Fixed in the Core OS (ADR 0002): not configurable from /etc.
PROBE_INTERVAL_S = 60

STATE_DIR = Path("/run/ci4rail/health")
BREADCRUMB_DIR = Path("/data/ci4rail/reset-reason")
REBOOT = ["systemctl", "reboot"]
MONITOR_UNIT = "ci4rail-health-monitor.service"

# Daemon names for the journal, so a reboot message names e.g. dockerd as well as docker.service.
DAEMONS = {
    "systemd-networkd.service": "systemd-networkd",
    "containerd.service": "containerd",
    "docker.service": "dockerd",
    "mender-authd.service": "mender-auth daemon",
    "mender-updated.service": "mender-update daemon",
}


class HealthState:
    """The health state other Core OS components query (via ci4rail-health-status)."""

    def __init__(self, directory: Path):
        self._dir = Path(directory)

    def reset(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        (self._dir / "healthy").unlink(missing_ok=True)
        self._write_status("unhealthy: no probe round completed yet")

    def publish(self, verdict: Verdict):
        self._dir.mkdir(parents=True, exist_ok=True)
        healthy = self._dir / "healthy"
        if verdict.healthy:
            self._write_status(f"healthy: {verdict.reason}")
            healthy.touch()
        else:
            healthy.unlink(missing_ok=True)
            self._write_status(f"unhealthy: {verdict.reason}")

    def _write_status(self, line):
        tmp = self._dir / "status.tmp"
        tmp.write_text(line + "\n")
        tmp.replace(self._dir / "status")


def escalate(service, reason, breadcrumb_dir=BREADCRUMB_DIR, reboot=REBOOT):
    """Name the service in the critical-service breadcrumb, flush it to storage, then reboot in an orderly way."""
    log(2, f"Critical service {service} ({DAEMONS.get(service, service)}) failed {FAILURES_TO_REBOOT} probes "
           f"in a row ({reason}), rebooting")
    write_breadcrumb(service, breadcrumb_dir)
    return subprocess.run(reboot, stdin=subprocess.DEVNULL, timeout=PROBE_TIMEOUT_S).returncode == 0


def monitor_stopped(service_result, breadcrumb_dir=BREADCRUMB_DIR):
    """ExecStopPost of the monitor: if it failed (e.g. its systemd watchdog expired), FailureAction= reboots;
    name the monitor itself as the Critical service, unless it already named the service it escalated."""
    if service_result in ("", "success"):
        return
    log(2, f"{MONITOR_UNIT} failed ({service_result})")
    if not (Path(breadcrumb_dir) / "critical-service").exists():
        write_breadcrumb(MONITOR_UNIT, breadcrumb_dir)


def write_breadcrumb(service, breadcrumb_dir):
    breadcrumb_dir = Path(breadcrumb_dir)
    breadcrumb_dir.mkdir(parents=True, exist_ok=True)
    tmp = breadcrumb_dir / "critical-service.tmp"
    with open(tmp, "w") as file:
        file.write(service + "\n")
        file.flush()
        os.fsync(file.fileno())
    tmp.replace(breadcrumb_dir / "critical-service")
    os.sync()


def log(priority, message):
    """One journal line with a syslog priority (sd-daemon(3) prefix)."""
    print(f"<{priority}>{message}", file=sys.stderr, flush=True)


class Systemd:
    """sd_notify(3) without libsystemd."""

    def __init__(self):
        address = os.environ.get("NOTIFY_SOCKET", "")
        self._address = "\0" + address[1:] if address.startswith("@") else address
        watchdog_usec = int(os.environ.get("WATCHDOG_USEC", "0") or 0)
        # Ping at half the watchdog timeout, as sd_watchdog_enabled(3) recommends; at least every 10 s.
        self.ping_interval = min(watchdog_usec / 2e6, 10) if watchdog_usec else 10

    def notify(self, message):
        if not self._address:
            return
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_CLOEXEC) as sock:
            sock.sendto(message.encode(), self._address)

    def sleep_until(self, deadline, done=lambda: False):
        """Wait until the monotonic deadline (or done()) while keeping the service watchdog fed."""
        while not done() and time.monotonic() < deadline:
            time.sleep(max(min(self.ping_interval, deadline - time.monotonic()), 0))
            self.notify("WATCHDOG=1")


def uptime():
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def probe_round(systemd):
    """Probe every Critical service in parallel; a probe that does not come back has no result."""
    results = {}

    def run(service):
        results[service] = probe(service)

    threads = [threading.Thread(target=run, args=(s,), daemon=True) for s in CRITICAL_SERVICES]
    for thread in threads:
        thread.start()
    # Each probe kills its commands at PROBE_TIMEOUT_S; the margin only covers the kill itself.
    systemd.sleep_until(time.monotonic() + PROBE_TIMEOUT_S + 5,
                        done=lambda: not any(t.is_alive() for t in threads))
    return dict(results)


def main():
    systemd = Systemd()
    state = HealthState(STATE_DIR)
    state.reset()
    policy = Escalation(CRITICAL_SERVICES)
    systemd.notify("READY=1")
    log(6, f"Probing {', '.join(CRITICAL_SERVICES)} every {PROBE_INTERVAL_S} s")
    last_reason = None
    next_round = time.monotonic()
    while True:
        started = uptime()
        verdict = policy.observe(started, probe_round(systemd))
        state.publish(verdict)
        if verdict.reason != last_reason:
            log(6 if verdict.healthy else 4, f"{'healthy' if verdict.healthy else 'unhealthy'}: {verdict.reason}")
            last_reason = verdict.reason
        if verdict.reboot:
            break
        next_round += PROBE_INTERVAL_S
        systemd.sleep_until(next_round)
    if not escalate(verdict.reboot, verdict.reason):
        log(2, "systemctl reboot failed")
        return 1
    # Keep the service watchdog fed while systemd shuts down; if the reboot never comes, fail so that
    # FailureAction= reboots.
    systemd.sleep_until(time.monotonic() + 600)
    return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stopped", action="store_true",
                        help="run as ExecStopPost: record a failure of the monitor itself ($SERVICE_RESULT)")
    parser.add_argument("--breadcrumb-dir", type=Path, default=BREADCRUMB_DIR, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stopped:
        monitor_stopped(os.environ.get("SERVICE_RESULT", ""), args.breadcrumb_dir)
        sys.exit(0)
    sys.exit(main())
