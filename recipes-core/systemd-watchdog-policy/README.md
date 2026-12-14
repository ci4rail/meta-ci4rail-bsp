Core OS watchdog policy
=======================

The watchdog settings belong to the Core OS; an os-customization cannot weaken
them (yocto-images `docs/adr/0002-watchdog-and-health-concept.md`). The
customization is laid over `/etc` by `os-customization-preinit`, so everything
here lives in `/usr` (dm-verity protected) and keeps `/etc` from winning:

| What | How |
|---|---|
| systemd manager watchdog (`RuntimeWatchdogSec=30s`, `RebootWatchdogSec=2min`) | `50-ci4rail-watchdog.conf` in `/usr/lib/systemd/system.conf.d`, applied after `/etc/systemd/system.conf`; also discards `ManagerEnvironment=` from `/etc` |
| `/etc` directories that would beat the above | `systemd-conf-guard` runs between preinit and systemd (`/sbin/init.real`, wired in by `classes/ci4rail_systemd_conf_guard.inc`) and hides `/etc/systemd/system.conf.d`, `/etc/systemd/system.control` and `/etc/systemd/system-generators` behind empty read-only mounts |
| Units of the watchdog chain (`ci4rail-health-monitor`, `ci4rail-reset-reason`, `ci4rail-watchdog-sysctl`) | `ci4rail-watchdog-generator` copies them into `/run/systemd/generator.early` (before `/etc/systemd/system` in the unit search path) with their wants links, and shadows `/etc` drop-ins for them with empty files |
| Restart and start limit of the Critical services | the generator places `50-ci4rail-critical-service.conf` for each Critical service (list: `health_probes.py` of `ci4rail-health-monitor`) and shadows every `/etc` drop-in that applies to them with a copy without the protected settings |
| Kernel panic and lockup settings | Kconfig defaults (`linux-toradex/watchdog.cfg`); `ci4rail-watchdog-sysctl.service` applies `ci4rail-watchdog-sysctl.conf` again after `systemd-sysctl`, so `/etc/sysctl.d` cannot weaken them (other sysctls of a customization still apply) |

Host-side tests: yocto-images `tests/unit/test_systemd_conf_guard.py` and
`tests/unit/test_watchdog_generator.py`. On the target, the security baseline
(`tests/config/security_baseline.yaml`, `watchdog`) checks the effective values
and `test_watchdog.py::test_watchdog_settings_not_customizable` tries the
overrides.

After flashing, verify on the target:

    findmnt /etc/systemd/system.conf.d /etc/systemd/system.control /etc/systemd/system-generators
    systemctl show -p RuntimeWatchdogUSec -p RebootWatchdogUSec
    ls /run/systemd/generator.early
    systemctl show -p Restart -p StartLimitAction docker.service
    systemctl status ci4rail-watchdog-sysctl.service
    sysctl kernel.panic kernel.softlockup_panic kernel.hardlockup_panic kernel.watchdog
