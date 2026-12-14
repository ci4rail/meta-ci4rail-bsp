FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# Keep this board policy out of other Toradex machines using this layer.
SRC_URI:append:moducop-cpu01 = " \
    file://0001-moducop-boot-sd-recovery-before-environment.patch \
    file://0002-mmc-retry-recovery-sd-cmd8.patch \
    file://watchdog.cfg \
"
SRC_URI:append:moducop-cpu01plus = " \
    file://0001-moducop-boot-sd-recovery-before-environment.patch \
    file://0002-mmc-retry-recovery-sd-cmd8.patch \
    file://watchdog.cfg \
"

# The watchdog chain is a safety property (ADR 0002): fail the build if Kconfig
# dropped or changed any value of watchdog.cfg.
inherit ci4rail_kconfig_check
KCONFIG_CHECK_FRAGMENTS:moducop-cpu01 = "watchdog.cfg"
KCONFIG_CHECK_FRAGMENTS:moducop-cpu01plus = "watchdog.cfg"
KCONFIG_CHECK_CONFIGS = "${@' '.join(c + '/.config' for c in (d.getVar('UBOOT_MACHINE') or '').split())}"
