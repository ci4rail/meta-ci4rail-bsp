# Fail the build if Kconfig dropped or changed a value of a configuration fragment,
# e.g. because of an unmet dependency. Used for safety properties such as the
# watchdog chain (ADR 0002).
#
# KCONFIG_CHECK_FRAGMENTS: fragment file names in WORKDIR (from SRC_URI).
# KCONFIG_CHECK_CONFIGS:   the resulting .config files, relative to B.
KCONFIG_CHECK_FRAGMENTS ?= ""
KCONFIG_CHECK_CONFIGS ?= ".config"

do_configure[postfuncs] += "ci4rail_kconfig_check"
python ci4rail_kconfig_check() {
    from pathlib import Path
    for name in (d.getVar('KCONFIG_CHECK_FRAGMENTS') or '').split():
        required = [line for line in (Path(d.getVar('WORKDIR')) / name).read_text().splitlines()
                    if line.startswith(('CONFIG_', '# CONFIG_'))]
        for config in (d.getVar('KCONFIG_CHECK_CONFIGS') or '').split():
            values = (Path(d.getVar('B')) / config).read_text().splitlines()
            for line in required:
                if line not in values:
                    bb.fatal('%s: configuration of %s lost in %s: %s' % (d.getVar('PN'), name, config, line))
}
