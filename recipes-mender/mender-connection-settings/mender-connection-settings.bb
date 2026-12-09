SUMMARY = "Mender connection settings from the os-customization"
DESCRIPTION = "Writes /data/mender/mender.conf at boot from /etc/ci4rail/mender/connection.json \
and starts the Mender server daemons only when an os-customization provides valid settings."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

inherit allarch systemd

SRC_URI = "\
    file://mender-connection-settings \
    file://mender-connection-settings.service \
    file://10-ci4rail-connection-settings.conf \
"
S = "${WORKDIR}"

MENDER_CONNECTION_DAEMONS = "mender-authd mender-updated mender-connect"

SYSTEMD_SERVICE:${PN} = "mender-connection-settings.service"

do_install() {
    install -d ${D}${libexecdir}/ci4rail
    install -m 0755 ${WORKDIR}/mender-connection-settings ${D}${libexecdir}/ci4rail/
    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${WORKDIR}/mender-connection-settings.service ${D}${systemd_system_unitdir}/
    for daemon in ${MENDER_CONNECTION_DAEMONS}; do
        install -d ${D}${systemd_system_unitdir}/${daemon}.service.d
        install -m 0644 ${WORKDIR}/10-ci4rail-connection-settings.conf \
            ${D}${systemd_system_unitdir}/${daemon}.service.d/
    done
}

FILES:${PN} += "${systemd_system_unitdir}"

RDEPENDS:${PN} = "python3-core python3-io python3-json"
