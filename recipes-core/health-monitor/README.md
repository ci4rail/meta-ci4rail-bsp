Health monitor
==============

`ci4rail-health-monitor.service` probes the Critical services (list and probes
in `files/health_probes.py`, the only list of them in the Core OS) every 60 s
and reboots the device in an orderly way when one of them fails three probes
in a row after the 300 s grace period (`files/health_escalation.py`). Before
the reboot it names the service for the Reset reason
(`ci4rail-reset-reason mark-critical-service`). systemd supervises the monitor
itself (`WatchdogSec=60s`, `FailureAction=reboot`).

`ci4rail-health-status` (exit 0 = healthy, one-line reason) reports the latest
probe round; commit gating of rootfs and os-customization updates polls it.

Restart and start-limit settings of the Critical services and the protection of
this unit from `/etc` come from `systemd-watchdog-policy`. Design and limits:
yocto-images `docs/adr/0002-watchdog-and-health-concept.md`. Host-side tests:
yocto-images `tests/unit/test_health_monitor.py`.

After flashing, verify on the target:

    systemctl status ci4rail-health-monitor.service
    ci4rail-health-status
