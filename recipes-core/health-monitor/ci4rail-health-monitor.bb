SUMMARY = "Health monitor of the Critical services"
DESCRIPTION = "Probes the Critical services (Mender, container runtime, networking, core API server) and reboots the device \
in an orderly way when one of them hangs. Supervised by systemd's per-service watchdog. Provides \
ci4rail-health-status for commit gating. The Critical services are listed once, in health_probes.py; \
systemd-watchdog-policy gives each of them its restart and start-limit settings (README.md)."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

inherit allarch systemd

SRC_URI = "\
    file://health_monitor.py \
    file://health_escalation.py \
    file://health_probes.py \
    file://ci4rail-health-status \
    file://ci4rail-health-monitor.service \
"
S = "${WORKDIR}"

SYSTEMD_SERVICE:${PN} = "ci4rail-health-monitor.service"

do_install() {
    install -d ${D}${libexecdir}/ci4rail/health-monitor
    install -m 0755 ${WORKDIR}/health_monitor.py ${D}${libexecdir}/ci4rail/health-monitor/
    install -m 0644 ${WORKDIR}/health_escalation.py ${WORKDIR}/health_probes.py \
        ${D}${libexecdir}/ci4rail/health-monitor/
    install -d ${D}${bindir}
    install -m 0755 ${WORKDIR}/ci4rail-health-status ${D}${bindir}/
    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/ci4rail-health-monitor.service ${D}${systemd_system_unitdir}/
}

FILES:${PN} += "${systemd_system_unitdir}"

# Probes use systemctl/busctl (systemd), docker, ctr (containerd), which come with the Critical services, and curl
# (core API server), which the base image installs.
# ci4rail-reset-reason records which Critical service the monitor rebooted for.
RDEPENDS:${PN} = "python3-core python3-io ci4rail-reset-reason"
