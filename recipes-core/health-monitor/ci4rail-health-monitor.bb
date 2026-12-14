SUMMARY = "Health monitor of the Critical services"
DESCRIPTION = "Probes the Critical services (Mender, container runtime, networking) and reboots the device \
in an orderly way when one of them hangs. Supervised by systemd's per-service watchdog. Provides \
ci4rail-health-status for commit gating and makes systemd reboot when a Critical service keeps crashing."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

inherit allarch systemd

SRC_URI = "\
    file://health_monitor.py \
    file://health_escalation.py \
    file://health_probes.py \
    file://ci4rail-health-status \
    file://ci4rail-health-monitor.service \
    file://50-ci4rail-critical-service.conf \
"
S = "${WORKDIR}"

CRITICAL_SERVICES = "mender-updated mender-authd docker containerd systemd-networkd"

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
    for service in ${CRITICAL_SERVICES}; do
        install -d ${D}${systemd_system_unitdir}/${service}.service.d
        install -m 0644 ${WORKDIR}/50-ci4rail-critical-service.conf \
            ${D}${systemd_system_unitdir}/${service}.service.d/
    done
}

FILES:${PN} += "${systemd_system_unitdir}"

# Probes use systemctl/busctl (systemd), docker, ctr (containerd); those come with the Critical services.
RDEPENDS:${PN} = "python3-core python3-io"
