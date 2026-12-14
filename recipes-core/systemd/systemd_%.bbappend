# we don't need timesyncd, we have chrony
PACKAGECONFIG:remove = "timesyncd"

# Leave RebootWatchdogSec commented out in /etc/systemd/system.conf: the Core OS
# watchdog policy lives in systemd-watchdog-policy (/usr/lib/systemd/system.conf.d).
WATCHDOG_TIMEOUT = ""

PACKAGE_WRITE_DEPS:append = " ${@bb.utils.contains('DISTRO_FEATURES','systemd','systemd-systemctl-native','',d)}"
pkg_postinst:${PN}:append () {
	if ${@bb.utils.contains('DISTRO_FEATURES','systemd','true','false',d)}; then
		if [ -n "$D" ]; then
			OPTS="--root=$D"
		fi

		# Mask systemd-networkd-wait-online.service to avoid long boot times
		# when networking is unplugged
		systemctl $OPTS mask systemd-networkd-wait-online.service
	fi
}
