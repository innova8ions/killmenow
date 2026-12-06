#!/bin/bash
check() { return 255; }
depends() { echo systemd-cryptsetup; }
install() {
    local base=/usr/local/lib/killmenow unit file
    unit=$(<"$base/unit") || return 1
    inst_multiple /usr/bin/dash /usr/bin/cat /usr/bin/readlink /usr/bin/systemctl \
        /usr/bin/systemd-ask-password /usr/sbin/cryptsetup || return 1
    inst_multiple /usr/bin/mkdir /usr/bin/rm /usr/bin/sync /usr/bin/dd /usr/bin/jq \
        /usr/bin/mount /usr/bin/umount /usr/sbin/blkid /usr/sbin/blockdev || return 1
    instmods ext4
    inst_binary "$base/helper" || return 1
    for file in boot-unlock trigger boot.verifier uuid mapper partuuid size boot-uuid wipe-token; do
        inst_simple "$base/$file" || return 1
    done
    inst_simple "$base/boot.conf" "/etc/systemd/system/$unit.d/95-killmenow.conf" || return 1
    inst_simple "$base/boot.armed" || return 1
    inst_simple "$base/resume.service" /etc/systemd/system/killmenow-resume.service || return 1
    inst_dir /etc/systemd/system/initrd.target.wants || return 1
    ln -s ../killmenow-resume.service "$initdir/etc/systemd/system/initrd.target.wants/killmenow-resume.service" || return 1
}
