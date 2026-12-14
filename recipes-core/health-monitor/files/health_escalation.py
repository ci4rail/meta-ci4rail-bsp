"""Probe-and-escalation decision of the Health monitor.

Pure logic, no I/O: it is fed the probe results of each round and decides whether the system is healthy and
whether a Critical service has to be escalated to an orderly reboot. Kept apart from the probes so it can be
unit-tested on the host (spec #157, Seam 2).
"""
from dataclasses import dataclass
from typing import Mapping, Optional, Sequence

# Fixed in the Core OS (ADR 0002): not configurable from /etc.
GRACE_PERIOD_S = 300
FAILURES_TO_REBOOT = 3


@dataclass(frozen=True)
class ProbeResult:
    healthy: bool
    detail: str

    @classmethod
    def ok(cls, detail="ok"):
        return cls(True, detail)

    @classmethod
    def failed(cls, detail):
        return cls(False, detail)

    @classmethod
    def timeout(cls, seconds):
        return cls(False, f"no answer within {seconds:g} s")

    @classmethod
    def not_applicable(cls, detail):
        """The Core OS intentionally doesn't run the service (e.g. Mender without connection settings)."""
        return cls(True, f"not running on purpose: {detail}")


MISSING = ProbeResult.failed("probe did not return")


@dataclass(frozen=True)
class Verdict:
    healthy: bool
    reason: str  # one line
    reboot: Optional[str]  # the Critical service to escalate to an orderly reboot


class Escalation:
    def __init__(self, services: Sequence[str]):
        self._services = list(services)
        self._failures = {service: 0 for service in self._services}

    def observe(self, uptime: float, results: Mapping[str, ProbeResult]) -> Verdict:
        results = {service: results.get(service, MISSING) for service in self._services}
        in_grace_period = uptime < GRACE_PERIOD_S
        for service in self._services:
            if results[service].healthy or in_grace_period:
                self._failures[service] = 0
            else:
                self._failures[service] += 1
        reboot = next((s for s in self._services if self._failures[s] >= FAILURES_TO_REBOOT), None)
        unhealthy = [s for s in self._services if not results[s].healthy]
        if reboot is not None:
            unhealthy.remove(reboot)
            unhealthy.insert(0, reboot)
        if not unhealthy:
            return Verdict(healthy=True, reason="all critical services healthy", reboot=None)
        first = unhealthy[0]
        detail = " ".join(results[first].detail.split())
        return Verdict(healthy=False, reason=f"{first}: {detail}", reboot=reboot)
