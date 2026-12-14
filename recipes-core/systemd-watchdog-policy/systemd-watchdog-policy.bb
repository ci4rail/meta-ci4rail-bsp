SUMMARY = "Core OS systemd watchdog policy, protected from os-customizations"
DESCRIPTION = "systemd services the Hardware watchdog at runtime (30 s) and bounds \
the final reboot phase (2 min). systemd-conf-guard runs between os-customization-preinit \
and systemd and hides /etc/systemd/system.conf.d, so an os-customization cannot \
override these values (ADR 0002). The image wires the guard in as /sbin/init.real \
(classes/ci4rail_systemd_conf_guard.inc)."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

inherit allarch

SRC_URI = "\
    file://50-ci4rail-watchdog.conf \
    file://systemd-conf-guard \
"
S = "${WORKDIR}"

do_install() {
    install -d ${D}${systemd_unitdir}/system.conf.d
    install -m 0644 ${WORKDIR}/50-ci4rail-watchdog.conf ${D}${systemd_unitdir}/system.conf.d/
    install -d ${D}${sbindir}
    install -m 0755 ${WORKDIR}/systemd-conf-guard ${D}${sbindir}/
    # Mount point for the empty read-only mount; must exist on the read-only rootfs.
    install -d ${D}${sysconfdir}/systemd/system.conf.d
}

FILES:${PN} += "${systemd_unitdir}/system.conf.d ${sysconfdir}/systemd/system.conf.d"

RDEPENDS:${PN} = "systemd"
