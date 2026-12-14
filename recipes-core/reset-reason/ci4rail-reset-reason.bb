SUMMARY = "Reset reason of each boot"
DESCRIPTION = "Classifies why the device restarted (power-on, reboot, critical-service, kernel-panic, \
watchdog) from the PMIC, the watchdog, pstore and breadcrumbs on /data, logs it and publishes it as \
the Mender inventory attribute reset_reason."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

inherit allarch systemd

SRC_URI = "\
    file://ci4rail-reset-reason \
    file://ci4rail-reset-reason.service \
    file://mender-inventory-reset-reason \
"
S = "${WORKDIR}"

SYSTEMD_SERVICE:${PN} = "ci4rail-reset-reason.service"

do_install() {
    install -d ${D}${libexecdir}/ci4rail
    install -m 0755 ${WORKDIR}/ci4rail-reset-reason ${D}${libexecdir}/ci4rail/
    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/ci4rail-reset-reason.service ${D}${systemd_system_unitdir}/
    # Mender 5.1 only runs inventory scripts named mender-inventory-*
    install -d ${D}${datadir}/mender/inventory
    install -m 0755 ${WORKDIR}/mender-inventory-reset-reason ${D}${datadir}/mender/inventory/
}

FILES:${PN} += "${systemd_system_unitdir} ${datadir}/mender/inventory"

RDEPENDS:${PN} = "python3-core python3-ctypes python3-fcntl"
