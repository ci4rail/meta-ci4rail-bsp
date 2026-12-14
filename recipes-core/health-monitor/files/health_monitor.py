#!/usr/bin/env python3
"""Health monitor: probes the Critical services and reboots the device in an orderly way when one of them hangs.

Runs as ci4rail-health-monitor.service (Type=notify, WatchdogSec=): a hung monitor stops sending WATCHDOG=1 and
systemd reboots the device. All timings are fixed here, in the Core OS (ADR 0002).

Health state (read by commit gating through ci4rail-health-status):
  /run/ci4rail/health/healthy  exists iff the latest completed probe round found every Critical service healthy
  /run/ci4rail/health/status   one line: "healthy: ..." or "unhealthy: <service>: <why>"
Before it reboots, the monitor names the Critical service for the Reset reason with
`ci4rail-reset-reason mark-critical-service <unit>` (the reset-reason script owns the breadcrumbs).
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
from health_probes import CRITICAL_SERVICES, DAEMONS, PROBE_TIMEOUT_S, probe

# Fixed in the Core OS (ADR 0002): not configurable from /etc.
PROBE_INTERVAL_S = 60

STATE_DIR = Path("/run/ci4rail/health")
RESET_REASON = "/usr/libexec/ci4rail/ci4rail-reset-reason"
REBOOT = ["systemctl", "reboot"]
MONITOR_UNIT = "ci4rail-health-monitor.service"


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


def escalate(service, reason, reset_reason=RESET_REASON, reboot=REBOOT):
    """Name the service for the Reset reason (flushed to storage), then reboot in an orderly way.

    False if the reboot could not be requested; the monitor then fails and FailureAction= reboots.
    """
    log(2, f"Critical service {service} ({DAEMONS.get(service, service)}) failed {FAILURES_TO_REBOOT} probes "
           f"in a row ({reason}), rebooting")
    name_for_reset_reason(service, reset_reason)
    try:
        return subprocess.run(reboot, stdin=subprocess.DEVNULL, timeout=PROBE_TIMEOUT_S).returncode == 0
    except (OSError, subprocess.TimeoutExpired) as error:
        log(2, f"{' '.join(reboot)}: {error}")
        return False


def monitor_stopped(service_result, reset_reason=RESET_REASON):
    """ExecStopPost of the monitor: if it failed (e.g. its systemd watchdog expired), FailureAction= reboots;
    name the monitor itself as the Critical service, unless it already named the service it escalated."""
    if service_result in ("", "success"):
        return
    log(2, f"{MONITOR_UNIT} failed ({service_result})")
    name_for_reset_reason(MONITOR_UNIT, reset_reason, "--keep-existing")


def name_for_reset_reason(service, reset_reason, *options):
    """Leave the critical-service breadcrumb; a failure here must not keep the monitor from rebooting."""
    try:
        subprocess.run([reset_reason, "mark-critical-service", *options, service], stdin=subprocess.DEVNULL,
                       timeout=PROBE_TIMEOUT_S, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        log(3, f"could not name {service} for the Reset reason: {error}")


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

    def sleep_until(self, deadline, done=lambda: False, check_interval=0.2):
        """Wait until the monotonic deadline (or done(), checked every check_interval seconds) while keeping
        the service watchdog fed."""
        next_ping = time.monotonic()
        while not done() and time.monotonic() < deadline:
            if time.monotonic() >= next_ping:
                self.notify("WATCHDOG=1")
                next_ping = time.monotonic() + self.ping_interval
            time.sleep(max(min(check_interval, deadline - time.monotonic()), 0))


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
    parser.add_argument("--reset-reason", default=RESET_REASON, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stopped:
        monitor_stopped(os.environ.get("SERVICE_RESULT", ""), args.reset_reason)
        sys.exit(0)
    sys.exit(main())
