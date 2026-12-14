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
do_configure[postfuncs] += "moducop_check_watchdog_config"
python moducop_check_watchdog_config() {
    from pathlib import Path
    if 'watchdog.cfg' not in (d.getVar('SRC_URI') or ''):
        return
    fragment = Path(d.getVar('WORKDIR')) / 'watchdog.cfg'
    required = [line for line in fragment.read_text().splitlines()
                if line.startswith(('CONFIG_', '# CONFIG_'))]
    for config in (d.getVar('UBOOT_MACHINE') or '').split():
        values = (Path(d.getVar('B')) / config / '.config').read_text().splitlines()
        for line in required:
            if line not in values:
                bb.fatal('U-Boot watchdog configuration lost (%s): %s' % (config, line))
}
