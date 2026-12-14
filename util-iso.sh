#!/bin/bash
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; version 2 of the License.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.

error_function() {
    if [[ -p $logpipe ]]; then
        rm "$logpipe"
    fi
    # first exit all subshells, then print the error
    if (( ! BASH_SUBSHELL )); then
        error "A failure occurred in %s()." "$1"
        plain "Aborting..."
    fi
    umount_fs
    umount_img
    exit 2
}

write_generated_file() {
    local destination="$1"
    local temporary
    temporary=$(mktemp "${destination}.XXXXXX") || return 1

    if ! cat > "${temporary}" || ! chmod 0644 "${temporary}"; then
        rm -f -- "${temporary}"
        return 1
    fi

    if ! mv -f -- "${temporary}" "${destination}"; then
        rm -f -- "${temporary}"
        return 1
    fi
}

build_calamares_package() {
    if (( EUID == 0 )); then
        error "Run buildiso.sh as your normal user; it uses sudo for privileged chroot and ISO operations."
        return 1
    fi

    if ! command -v makechrootpkg >/dev/null ||
        ! command -v mkarchroot >/dev/null ||
        ! command -v arch-nspawn >/dev/null ||
        ! command -v repo-add >/dev/null; then
        error "Install devtools and pacman-contrib before building (sudo pacman -S --needed devtools pacman-contrib)."
        return 1
    fi

    local cache_dir="${src_dir}/.build-cache"
    local package_dir="${cache_dir}/calamares"
    local chroot_dir="${cache_dir}/calamares-chroot"
    local chroot_root="${chroot_dir}/root"
    local build_pacman_conf="${src_dir}/packaging/calamares/pacman.conf"
    calamares_repo_dir="${cache_dir}/repo"
    mkdir -p "${package_dir}" "${calamares_repo_dir}" "${chroot_dir}"
    if [[ ! -f "${package_dir}/PKGBUILD" ]] ||
        ! cmp -s "${src_dir}/packaging/calamares/PKGBUILD" "${package_dir}/PKGBUILD"; then
        cp "${src_dir}/packaging/calamares/PKGBUILD" "${package_dir}/PKGBUILD"
    fi

    if [[ ! -x "${chroot_root}/usr/bin/pacman" ]]; then
        if ! mkarchroot -C "${build_pacman_conf}" "${chroot_root}" base-devel; then
            error "Failed to initialize the official Arch build chroot at %s." "${chroot_root}"
            return 1
        fi
    fi

    local package_file
    (
        cd "${package_dir}"
        makechrootpkg -u -r "${chroot_dir}" -- --syncdeps --noconfirm --cleanbuild --force
    ) || return 1
    package_file=$(find "${package_dir}" -maxdepth 1 -type f \
        -name 'calamares-*.pkg.tar.zst' -newer "${package_dir}/PKGBUILD" -print -quit)
    if [[ -z "${package_file}" ]]; then
        error "No current Calamares package was found after building."
        return 1
    fi

    find "${calamares_repo_dir}" -maxdepth 1 -type f \
        \( -name 'calamares-*.pkg.tar.zst' -o -name 'zephra.db*' \) -delete
    cp "${package_file}" "${calamares_repo_dir}/"
    repo-add "${calamares_repo_dir}/zephra.db.tar.gz" "${calamares_repo_dir}/"calamares-*.pkg.tar.zst
}

run_safe() {
    local restoretrap func="$1"
    set -e
    set -E
    restoretrap=$(trap -p ERR)
    trap 'error_function $func' ERR

    if ${verbose}; then
        run_log "$func"
    else
        "$func"
    fi

    eval $restoretrap
    set +E
    set +e
}

trap_exit() {
    local sig=$1; shift
    error "$@"
    umount_fs
    umount_img
    if [[ "$sig" == "ERR" ]]; then
        exit 2
    fi
    trap - "$sig"
    kill -s "$sig" "$$"
}

generate_motd() {
    write_generated_file "${src_dir}/archiso/airootfs/etc/motd" << 'EOF'
ZephraOS is a community-built Arch Linux distribution.

Calamares is used as GUI installer:
https://github.com/calamares/calamares

Live environment will start now and let you install [38;2;255;16;16mZephraOS[0m to disk.

Welcome to [38;2;255;16;16mZephraOS[0m!

[41m [41m [41m [40m [44m [40m [41m [46m [45m [41m [46m [43m [41m [44m [45m [40m [44m [40m [41m [44m [41m [41m [46m [42m [41m [44m [43m [41m [45m [40m [40m [44m [40m [41m [44m [42m [41m [46m [44m [41m [46m [47m [0m
EOF
}

change_grub_version() {
    local _version="$1"
    sed -i "s/ZEPHRAOS_VERSION=\".*\"/ZEPHRAOS_VERSION=\"${_version}\"/" ${src_dir}/archiso/grub/grub.cfg
}

generate_version_tag() {
    local _profile="$1"
    local _version="$2"
    if [ "$_profile" == "desktop" ]; then
        printf '%s\n' "${_version}" | write_generated_file "${src_dir}/archiso/airootfs/etc/version-tag"
    fi
}

generate_edition_tag() {
    local _edition="$1"
    printf '%s\n' "${_edition}" | write_generated_file "${src_dir}/archiso/airootfs/etc/edition-tag"
}

prepare_profile(){
    profile=$1

    info "Profile: [%s]" "${profile}"

    local _iso_version="$(date +%y%m%d)"
    change_grub_version "${_iso_version}"

    generate_motd

    rm -f ${src_dir}/archiso/airootfs/etc/systemd/system/display-manager.service
    if [ "$profile" == "desktop" ]; then
        write_generated_file "${src_dir}/archiso/packages.x86_64" < "${src_dir}/archiso/packages_desktop.x86_64"
        ln -sf /usr/lib/systemd/system/sddm.service ${src_dir}/archiso/airootfs/etc/systemd/system/display-manager.service
    else
        die "Unknown profile: [%s]" "${profile}"
    fi

    # Write out version to be able to check ISO version
    generate_version_tag "${profile}" "${_iso_version}"

    # Write out edition to be able to check ISO edition
    generate_edition_tag "${profile}"

    iso_file=$(gen_iso_fn).iso
}

run_build() {
    prepare_profile "$1"
    local _profile="$1"

    msg "Prepare [work: ${work_dir}, out: ${outFolder}]"

    if $clean_first; then
        msg2 "Deleting the build folder if one exists - takes some time"
        umount_fs
        [ -d ${work_dir} ] && sudo rm -rf ${work_dir}
    fi

    msg2 "Copying the Archiso folder to build work"
    mkdir -p ${work_dir}
    cp -r archiso ${work_dir}/archiso
    printf '\n[zephra]\nSigLevel = Optional TrustAll\nServer = file://%s\n' \
        "${calamares_repo_dir}" >> "${work_dir}/archiso/pacman.conf"

    msg "Start [Build ISO]"

    [ -d "$outFolder/$_profile" ] || mkdir -p "$outFolder/$_profile"
    cd ${work_dir}/archiso/
    sudo mkarchiso -v -w ${work_dir} -o "$outFolder/$_profile" ${work_dir}/archiso/
    sudo chown $USER $outFolder

    cp ${work_dir}/iso/arch/pkglist.x86_64.txt "$outFolder/$_profile/$(gen_iso_fn).pkgs.txt"
    mv "$outFolder/$_profile/zephra-$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)-x86_64.iso" "$outFolder/$_profile/${iso_file}"

    msg "Done [Build ISO] ${iso_file}"
    msg "Finished building [%s]" "${_profile}"

    cd "$outFolder/$_profile"
    for f in $(find . -maxdepth 1 -name '*.iso' | cut -d'/' -f2); do
        if [[ ! -e $f.sha256 ]]; then
            create_chksums $f
        elif [[ $f -nt $f.sha256 ]]; then
            create_chksums $f
        else
            info "checksums for [$f] already created"
        fi
        if [[ ! -e $f.sig ]]; then
            sign_with_key $f
        elif [[ $f -nt $f.sig ]]; then
            rm $f.sig
            sign_with_key $f
        else
            info "signature file for [$f] already created"
        fi
    done
    show_elapsed_time "${FUNCNAME}" "${timer_start}"
    if [[ "$build_in_ram" == "true" && "$remove_build_dir" == "false" ]]; then
        msg "!!! Remember to remove $work_dir !!!"
        msg2 "sudo rm -rf $work_dir"
    fi
    if [[ "$remove_build_dir" == "true" ]]; then
        msg "Automatically removing build directory ($work_dir)..."
        umount_fs
        [ -d ${work_dir} ] && sudo rm -rf ${work_dir}
        msg2 "Removed"
    fi
}

gen_iso_fn(){
    local vars=() name
    vars+=("zephra")
    [[ -n ${profile} ]] && vars+=("${profile}")

    vars+=("linux")
    vars+=("$(date +%y%m%d)")

    for n in ${vars[@]}; do
        name=${name:-}${name:+-}${n}
    done

    echo $name
}
