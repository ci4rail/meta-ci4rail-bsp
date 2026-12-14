# Put systemd-conf-guard between os-customization-preinit and systemd:
# /sbin/init -> os-customization-preinit -> /sbin/init.real -> systemd-conf-guard -> systemd.
# Runs after all package postinsts, so os-customization has already moved the
# original init to /sbin/init.real. Fails the build if that chain is not as expected,
# since the watchdog policy would otherwise silently become overridable.
ci4rail_install_systemd_conf_guard () {
    sbin=${IMAGE_ROOTFS}${base_sbindir}
    [ -x ${IMAGE_ROOTFS}${sbindir}/systemd-conf-guard ] || \
        bbfatal "systemd-conf-guard missing: install systemd-watchdog-policy"
    [ "$(readlink $sbin/init)" = "os-customization-preinit" ] || \
        bbfatal "/sbin/init is not os-customization-preinit: $(readlink $sbin/init)"
    # The guard execs /usr/lib/systemd/systemd (usrmerge).
    [ -x ${IMAGE_ROOTFS}/usr/lib/systemd/systemd ] || bbfatal "/usr/lib/systemd/systemd missing"
    case "$(readlink $sbin/init.real)" in
        ../lib/systemd/systemd|/usr/lib/systemd/systemd) ;;
        *) bbfatal "/sbin/init.real does not point to systemd: $(readlink $sbin/init.real)" ;;
    esac
    ln -snf ${sbindir}/systemd-conf-guard $sbin/init.real
}

IMAGE_INSTALL += "systemd-watchdog-policy"
ROOTFS_POSTPROCESS_COMMAND:append = " ci4rail_install_systemd_conf_guard;"
