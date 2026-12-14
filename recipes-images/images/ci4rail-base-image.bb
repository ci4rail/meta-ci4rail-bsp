SUMMARY ?= "Ci4Rail Embedded Linux Base Image"
DESCRIPTION ?= "Image for the Ci4Rail Hardware CPU01 and CPU01Plus"

LICENSE ?= "MIT"

inherit core-image
inherit mender-artifact-bootfit-rootfs

#Prefix to the resulting deployable tarball name
BASENAME ?= "Base-Image"
export IMAGE_BASENAME = "${BASENAME}"
MACHINE_NAME ?= "${MACHINE}"
GIT_VERSION := "${@d.getVar('BB_ORIGENV',False).getVar('IMAGE_GIT_VERSION', False) or 'NoVersion'}"
NAME_SUFFIX := "${@d.getVar('BB_ORIGENV',False).getVar('IMAGE_NAME_SUFFIX', False) or ''}"
IMAGE_NAME = "${MACHINE_NAME}_${IMAGE_BASENAME}_${GIT_VERSION}${NAME_SUFFIX}"

# At the moment, we don't use overlays, so the toradex_mender_update_devicetree_overlays() would fail
ROOTFS_POSTPROCESS_COMMAND:remove = " toradex_mender_update_devicetree_overlays;"

# Copy Licenses to image /usr/share/common-license
COPY_LIC_MANIFEST ?= "1"
COPY_LIC_DIRS ?= "1"

require classes/ci4rail_add_rootfs_version.inc
require classes/ci4rail_systemd_conf_guard.inc

IMAGE_LINGUAS = "en-us"

IMAGE_FEATURES += "\
                   read-only-rootfs \
                   "
#package-management
ROOTFS_RO_UNNEEDED ?= "update-rc.d base-passwd"



IMAGE_INSTALL += "\
                  packagegroup-boot \
                  packagegroup-basic \
                  os-customization \
                  os-customization-mender \
                  can-utils \
                  dosfstools \
                  e2fsprogs-mke2fs \
                  exfat-utils \
                  iproute2 \
                  iptables \
                  nftables-config \
                  libgomp \
                  libgpiod-tools \
                  mtd-utils \
                  set-hostname \
                  u-boot-fw-utils \
                  udev-toradex-rules \
                  uhubctl \
                  util-linux-fstrim \
                  libusbgx \
                  libusbgx-config \
                  libusbgx-examples \
                  tdx-info \
                  udev-extraconf \
                  avahi-autoipd \
                  curl \
                  linuxptp \
                  nfs-utils-client \
                  ppp \
                  ptpd \
                  tcpdump \         
                  hostapd \
                  access-point \
                  antenna-config \
                  wireless-regdb-static \
                  linux-firmware-ath10k    \
                  linux-firmware-nxp8987-sdio \
                  linux-firmware-nxp8997-sdio \
                  linux-firmware-nxpiw416-sdio \
                  linux-firmware-sd8686    \
                  linux-firmware-sd8688    \
                  linux-firmware-sd8787    \
                  linux-firmware-sd8797    \
                  linux-firmware-sd8887    \
                  linux-firmware-sd8997    \
                  linux-firmware-ralink    \
                  linux-firmware-rtl8192cu \
                  linux-firmware-rtl8188   \         
                  ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'timestamp-service systemd-analyze', '', d)} \
                  bzip2 \
                  e2fsprogs \
                  e2fsprogs-resize2fs \
                  e2fsprogs-tune2fs \
                  ethtool \
                  chrony \
                  chronyc \
                  gpsd \
                  grep \
                  lsof \
                  minicom \
                  mmc-utils-cos \
                  pciutils \
                  procps \
                  libusbgx \
                  rng-tools \
                  util-linux \
                  networkmanager \
                  modemmanager \
                  kea \
                  nano \
                  coreutils \
                  tar \
                  iperf3 \
                  wireguard-tools \
                  alsa-utils \
                  wget \
                  io4edge-cli \
                  ttynvt \
                  ttynvt-runner \
                  socketcan-io4edge \
                  socketcan-io4edge-runner \
                  tailscale \
                  ignition-watcher \
                  scheduled-reboot \
                  mender-docker-compose \
                  mender-bootfit-rootfs \
                  mender-connection-settings \
                  ci4rail-reset-reason \
                  ci4rail-health-monitor \
                  ee-inv \
                  python3-modules \
                  python3-venv \
                  python3-pip \
                  dbus \
                  headless-factory-reset \
                  net-snmp \
                  net-snmp-server \
                  net-snmp-dev \
                  moducop-core-api-server \
                  moducop-user \
                  ci4rail-user \
                "

# CPU01Plus: the 88W8997 has Bluetooth on UART, so mwifiex_sdio needs
# mrvl/sdiouart8997_combo_v4.bin. linux-firmware-nxp8997-sdio is empty; NXP's
# package ships the firmware and conflicts with it. CPU01 (Bluetooth over SDIO)
# uses mrvl/sdsd8997_combo_v4.bin from linux-firmware-sd8997.
IMAGE_INSTALL:remove:moducop-cpu01plus = "linux-firmware-nxp8997-sdio"
IMAGE_INSTALL:append:moducop-cpu01plus = " firmware-nxp-wifi-nxp8997-sdio"
