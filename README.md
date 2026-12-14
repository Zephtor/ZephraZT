# ZephraOS

ZephraOS is an Arch Linux-based community distribution. This repository is derived from the [CachyOS Live ISO](https://github.com/CachyOS/CachyOS-Live-ISO); generated images use the official Arch Linux repositories and are not an official CachyOS release. See [LICENSE](LICENSE) and the licenses of the included upstream components.

## Build

Install the required Arch Linux packages:

```bash
sudo pacman -S archiso mkinitcpio-archiso git squashfs-tools grub devtools pacman-contrib
```

Build the desktop ISO from this checkout:

```bash
./buildiso.sh -p desktop -v -w
```

Run the script as your regular user; it authenticates with `sudo` at the start and keeps that authorization active during the build. It builds Calamares from a checksum-pinned upstream release in a clean chroot using official Arch repositories, then adds it to a temporary local package repository. This avoids linking the installer against CachyOS-specific or stale host libraries.

The build reuses and updates its clean Calamares chroot between runs. SquashFS uses Zstandard compression to reduce build time; this can increase the ISO size.

Calamares offers KDE Plasma, GNOME, Xfce, Cinnamon, MATE, and LXQt with a desktop preview for each, followed by optional software and an icon-enhanced device-purpose step for Server, Gaming, or Business. Profiles are independently selectable; choosing one preselects its app checkboxes, which can still be changed individually. Optional Flatpak support installs Bazaar as its graphical app store. Server options include OpenSSH, NGINX, Docker, and Tailscale; selected services are enabled on first boot, but firewall rules, website content, and containers are not configured. Gaming apps include Steam (using multilib), Lutris, Discord, MangoHud, and GameMode. Business apps include LibreOffice, Thunderbird, and KeePassXC. Selected packages are installed from the official Arch repositories, so the target system needs an internet connection during installation.

The live and installed Plasma sessions use the Zephra red-and-charcoal color scheme and a custom Zephra wallpaper. SDDM and Calamares use matching Zephra styling, with an animated installation slideshow.

Fastfetch uses the compact Zephra ASCII logo in red and charcoal, alongside color-matched system information.

Plymouth provides a Zephra-branded boot splash on the normal boot entries. Recovery entries retain visible boot messages and do not require graphics.

The ISO and its package list are written to `out/desktop/`.

## Zephra Center

The desktop image includes Zephra Center, available from the application menu. It provides
system updates, conservative package-cache cleanup, power profiles, hardware diagnostics,
KDE settings shortcuts, and graphics-driver status. System-wide actions require a
Polkit authentication prompt; driver support is detected before offering Intel or AMD
Vulkan runtime packages, while NVIDIA driver changes are left manual to avoid installing
a kernel-incompatible module.
