SUMMARY = "Core OS watchdog policy, protected from os-customizations"
DESCRIPTION = "systemd services the Hardware watchdog at runtime (30 s) and bounds \
the final reboot phase (2 min); the kernel resets on panics and lockups; the units of \
the watchdog chain and the restart/start-limit settings of the Critical services hold. \
systemd-conf-guard runs between os-customization-preinit and systemd and hides the /etc \
directories that could override this; ci4rail-watchdog-generator puts the units and \
settings in front of /etc; ci4rail-watchdog-sysctl.service applies the kernel settings \
after /etc/sysctl.d (ADR 0002, README.md). The image wires the guard in as /sbin/init.real \
(classes/ci4rail_systemd_conf_guard.inc)."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

inherit allarch systemd

SRC_URI = "\
    file://50-ci4rail-watchdog.conf \
    file://systemd-conf-guard \
    file://ci4rail-watchdog-generator \
    file://50-ci4rail-critical-service.conf \
    file://ci4rail-watchdog-sysctl.conf \
    file://ci4rail-watchdog-sysctl.service \
"
S = "${WORKDIR}"

SYSTEMD_SERVICE:${PN} = "ci4rail-watchdog-sysctl.service"

do_install() {
    install -d ${D}${systemd_unitdir}/system.conf.d
    install -m 0644 ${WORKDIR}/50-ci4rail-watchdog.conf ${D}${systemd_unitdir}/system.conf.d/
    install -d ${D}${sbindir}
    install -m 0755 ${WORKDIR}/systemd-conf-guard ${D}${sbindir}/
    # Mount points for the empty read-only mounts; must exist on the read-only rootfs.
    install -d ${D}${sysconfdir}/systemd/system.conf.d \
        ${D}${sysconfdir}/systemd/system.control \
        ${D}${sysconfdir}/systemd/system-generators
    install -d ${D}${systemd_unitdir}/system-generators
    install -m 0755 ${WORKDIR}/ci4rail-watchdog-generator ${D}${systemd_unitdir}/system-generators/
    install -d ${D}${datadir}/ci4rail/watchdog
    install -m 0644 ${WORKDIR}/50-ci4rail-critical-service.conf ${WORKDIR}/ci4rail-watchdog-sysctl.conf \
        ${D}${datadir}/ci4rail/watchdog/
    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/ci4rail-watchdog-sysctl.service ${D}${systemd_system_unitdir}/
}

FILES:${PN} += "\
    ${systemd_unitdir}/system.conf.d \
    ${systemd_unitdir}/system-generators \
    ${systemd_system_unitdir} \
    ${datadir}/ci4rail/watchdog \
    ${sysconfdir}/systemd/system.conf.d \
    ${sysconfdir}/systemd/system.control \
    ${sysconfdir}/systemd/system-generators \
"

# The generator reads the Critical services from the Health monitor (health_probes.py) and protects its unit
# and the Reset reason unit.
RDEPENDS:${PN} = "systemd python3-core ci4rail-health-monitor ci4rail-reset-reason"
