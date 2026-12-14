#!/usr/bin/env bash
# shellcheck disable=SC2034

iso_name="zephra"
iso_label="ZEPHRA_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="ZephraOS contributors"
iso_application="ZephraOS Live/Rescue ISO"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="arch"
## GRUB
bootmodes=('bios.syslinux' 'uefi.grub')
## systemd-boot
#bootmodes=('bios.syslinux' 'uefi.systemd-boot')
arch="x86_64"
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'zstd' '-b' '1M')
file_permissions=(
  ["/etc/edition-tag"]="0:0:644"
  ["/etc/motd"]="0:0:644"
  ["/etc/shadow"]="0:0:400"
  ["/etc/gshadow"]="0:0:400"
  ["/etc/version-tag"]="0:0:644"
  ["/root"]="0:0:750"
  ["/etc/polkit-1/rules.d"]="0:0:750"
  ["/etc/sudoers.d"]="0:0:750"
  ["/etc/sudoers.d/g_wheel"]="0:0:440"
  ["/root/.automated_script.sh"]="0:0:755"
  ["/root/.gnupg"]="0:0:700"
  ["/usr/local/bin/remove-nvidia"]="0:0:755"
  ["/usr/local/bin/zephra-center"]="0:0:755"
  ["/usr/local/bin/zephra-installer"]="0:0:755"
  ["/usr/lib/zephra-center/privileged"]="0:0:755"
)
