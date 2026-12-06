#!/bin/sh
set -eu
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
base=/usr/local/lib/killmenow
surface=${1-}
case "$surface" in
    lock) [ -f "$base/lock.armed" ] || exit 0 ;;
    boot|resume) [ -f "$base/boot.armed" ] || exit 0 ;;
    *) exit 2 ;;
esac

uuid=$(cat "$base/uuid")
mapper=$(cat "$base/mapper")
partuuid=$(cat "$base/partuuid")
size=$(cat "$base/size")
boot_uuid=$(cat "$base/boot-uuid")
token=$(cat "$base/wipe-token")
device=$(readlink -f "/dev/disk/by-partuuid/$partuuid")
boot_device=$(readlink -f "/dev/disk/by-uuid/$boot_uuid")
[ -b "$device" ] && [ -b "$boot_device" ] && [ "$device" != "$boot_device" ] || exit 2
[ "$(blockdev --getsize64 "$device")" = "$size" ] || exit 2

boot_mount=/boot
if [ "$surface" != lock ]; then
    boot_mount=/run/killmenow-boot
    mkdir -p "$boot_mount"
    options=nosuid,nodev,noexec
    if [ "$surface" = resume ]; then options=$options,ro,noload; fi
    mount -t ext4 -o "$options" "$boot_device" "$boot_mount"
    trap 'umount "$boot_mount"' EXIT
else
    [ "$(readlink -f "$(findmnt -nro SOURCE --mountpoint /boot)")" = "$boot_device" ] || exit 2
fi
marker=$boot_mount/.killmenow-pending-$token

if [ "$surface" = resume ]; then
    [ -f "$marker" ] || exit 0
    [ "$(cat "$marker")" = "$partuuid" ] || exit 2
    umount "$boot_mount"
    mount -t ext4 -o nosuid,nodev,noexec "$boot_device" "$boot_mount"
fi

if [ "$surface" = lock ]; then
    mapped=$(readlink -f "/dev/mapper/$mapper")
    [ -b "$mapped" ] || exit 2
    set -- "/sys/class/block/${mapped##*/}/slaves/"*
    [ "$#" -eq 1 ] && [ -e "$1" ] && [ "/dev/${1##*/}" = "$device" ] || exit 2
else
    [ ! -e "/dev/mapper/$mapper" ] || exit 2
    set -- "/sys/class/block/${device##*/}/holders/"*
    [ ! -e "$1" ] || exit 2
fi

if [ "$surface" != resume ]; then
    [ "$(cryptsetup luksUUID "$device")" = "$uuid" ] || exit 2
    cryptsetup isLuks --type luks2 "$device"
    if [ "$surface" = lock ]; then
        trap 'systemctl --force --force poweroff' EXIT
    fi
    cryptsetup --batch-mode luksErase "$device"
    metadata=$(cryptsetup luksDump --dump-json-metadata "$device")
    printf '%s\n' "$metadata" | jq -e '.keyslots == {}' >/dev/null

    umask 077
    printf '%s\n' "$partuuid" > "$marker"
    sync -f "$boot_mount"
    if [ "$surface" = lock ]; then
        # The unlocked root cannot be overwritten from the desktop.
        systemctl --force --force reboot
        exit 2
    fi
else
    # A previous attempt can have erased the header before power was lost.
    signature=
    status=0
    signature=$(blkid -p -s TYPE -o value "$device") || status=$?
    if [ "$status" -eq 0 ] && [ "$signature" = crypto_LUKS ]; then
        [ "$(cryptsetup luksUUID "$device")" = "$uuid" ] || exit 2
        metadata=$(cryptsetup luksDump --dump-json-metadata "$device")
        printf '%s\n' "$metadata" | jq -e '.keyslots == {}' >/dev/null
    else
        [ "$status" -eq 2 ] || exit 2
    fi
fi

dd if=/dev/zero of="$device" bs=16M iflag=count_bytes count="$size" conv=fsync status=none
rm -- "$marker"
sync -f "$boot_mount"
umount "$boot_mount"
trap - EXIT
exec systemctl --force --force poweroff
