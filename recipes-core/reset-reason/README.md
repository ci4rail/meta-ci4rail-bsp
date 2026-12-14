Reset reason
============

`ci4rail-reset-reason.service` classifies early at each boot why the device
restarted (`power-on`, `reboot`, `critical-service <unit>`, `kernel-panic`,
`watchdog`) from the PMIC (PCA9450 `PWRON_STAT`), the watchdog's bootstatus,
ramoops records in pstore and breadcrumbs in `/data/ci4rail/reset-reason/`.
The result goes to `/run/ci4rail/reset-reason`, one journal line and the Mender
inventory attribute `reset_reason` (`mender-inventory-reset-reason`).

`ci4rail-reset-reason` owns all breadcrumbs: `mark-shutdown` (orderly shutdown,
from the unit's `ExecStop`) and `mark-critical-service <unit>` (run by the
Health monitor before its reboot). The hardware inputs are not yet verified on
hardware; see the top of `files/ci4rail-reset-reason`. Host-side tests:
yocto-images `tests/unit/test_reset_reason.py`.

After flashing, verify on the target:

    cat /run/ci4rail/reset-reason
    journalctl -b -t ci4rail-reset-reason
