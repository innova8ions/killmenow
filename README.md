# killmenow

Owner-installed duress credentials for a Linux system with GNOME/GDM and a LUKS2-encrypted root. A matching duress credential erases all keyslots for the enrolled root partition, overwrites its addressable sectors with zeros while it is offline, and requests power-off. The installer enables both triggers after an explicit confirmation. Use it only on a machine you own or administer with the owner's consent.

## Supported configuration

- Debian/Ubuntu-style PAM and GRUB layout, GNOME with GDM password authentication, systemd, and a systemd-based dracut initramfs.
- A separately mounted ext4 `/boot` and a default initramfs at `/boot/initrd.img-<kernel>`.
- A root partition with a PARTUUID and one password-only LUKS2 entry in `/etc/crypttab`, in the form `name UUID=<luks-uuid> none luks`. The active mapping must back mounted root. Root on LVM inside that mapping is supported.
- A standard `common-auth` stack with `pam_unix.so nullok`, optional `pam_sss.so use_first_pass`, and the usual `pam_deny` / `pam_permit` fallback. Optional `pam_cap` is supported.
- Python 3.11 or newer, a C compiler, GNU Make, OpenSSL development headers and runtime, libcrypt, cryptsetup, util-linux, jq, coreutils with byte-counting `dd`, Bash, and Dash.

The installer rejects unfamiliar PAM and root layouts. LUKS1, systemd-less initramfs images, UKIs, TPM or keyfile unlock, detached headers, and other display managers are outside this implementation. The code selects the root volume by its installed UUID and active mapping. It has no SSD vendor, controller, serial, or partition-number requirement. Distribution compatibility depends on the configuration above and has not been established across distributions.

## Build and install

On a compatible Debian/Ubuntu system where GDM, dracut and the encrypted boot setup are already in use, install the build tools if needed:

```sh
sudo apt install build-essential libssl-dev python3 jq
make
make check
```

Keep a working administrator terminal and bootable recovery media available. Read the recovery section before installation.

```sh
sudo ./manage install "$USER"
```

Run this from the checkout in your own terminal. Verify the displayed root device, type `ARM LUKS KEY ERASE`, and choose two duress credentials at the hidden prompts. Use your current LUKS passphrase when asked for the local collision check. The GNOME/GDM credential may be a PIN or password. The preboot password may contain any terminal-enterable characters supported by the local keymap and input path. Enrollment requires a nonempty value that fits the authentication input buffer, up to 511 UTF-8 bytes. There is no digit-only, letter-only, or fixed-length policy. Choose credentials distinct from the regular login and root passphrase.

After installation, the GNOME/GDM password path is armed immediately for the enrolled user. The preboot path is armed when you boot the same kernel normally. Both paths try ordinary authentication first. The installed configuration has no simulation mode.

## Verify without triggering

```sh
sudo ./manage status
```

This checks the live PAM rule and lock flag, then checks the on-disk image for the running kernel and the default /boot/initrd.img link against their respective staged copies. It does not establish which image was loaded into memory on a previous boot. Verify ordinary login and ordinary LUKS unlock with their respective credentials. **Entering either enrolled duress credential is a destructive test**, so use a disposable installation if you intend to test actual erasure.

## Optional kernel update notifications

On Ubuntu with dracut, GNOME, systemd user sessions and libnotify-bin, run these
commands from the checkout in your desktop terminal. Run only the setup command
with sudo. The monitor is independent of enrollment and does not change PAM,
boot images or credentials.

```sh
sudo ./monitor/setup install
systemctl --user daemon-reload
systemctl --user enable --now killmenow-monitor.timer
```

Setup checks the current images immediately. After kernel installation, a late
/etc/kernel/postinst.d hook checks the updated kernel, the running kernel and
/boot/initrd.img. The latter is the distribution default link. Custom GRUB
selections can differ. A missing marker, missing image, failed inspection or
absent or mismatched staged copy produces a warning. Duplicate paths are checked once.

The hook saves the latest warnings in /var/lib/killmenow-monitor/report, readable
by local users. An empty report means the checked images matched at check time.
The user timer checks the report about once a minute during a graphical session,
including after login. It retries if notify-send fails and suppresses duplicates
for the same report during the lifetime of the user runtime directory.
A newer check replaces the previous report. Desktop settings can hide banners.
The hook cannot report updates that bypass it, and standalone image rebuilds
may bypass it. Use the following to check the timer and refresh the report manually.

```sh
systemctl --user status killmenow-monitor.timer
sudo /usr/local/lib/killmenow-monitor/check refresh
```

Repeat setup after updating the monitor source. To uninstall the monitor separately,
including when retiring the main installation, run:

```sh
systemctl --user disable --now killmenow-monitor.timer
sudo ./monitor/setup remove
systemctl --user daemon-reload
```

## Remove or recover before triggering

```sh
sudo ./manage remove
```

Removal clears the live flag, restores the regular PAM include, and restores the saved stock initramfs if the default image still contains killmenow. Reboot afterward if you had booted the armed image. If an armed boot fails, edit the GRUB entry with `e`, append `.killmenow-stock` to the original filename on the `initrd` line, preserve any other arguments, and boot with Ctrl+X or F10. Once booted, run the removal command.

For offline recovery, boot live media, unlock and mount the root volume and mount its separate `/boot`. Restore `@include common-auth` in `etc/pam.d/gdm-password` in place of `auth substack killmenow-auth`. Restore the matching `.killmenow-stock` image to the original filename under the mounted boot filesystem. The saved stock image can recover a boot configuration only. It cannot restore erased LUKS keyslots.

Kernel or PAM package updates can change the relevant configuration. Check status after updates. To deploy to a new kernel, remove the old setup, boot the new kernel and reinstall on it.

## Erasure scope and limitations

The trigger first erases and checks the root LUKS2 keyslots. A preboot match can then overwrite the partition directly. A GNOME/GDM match records a pending operation on the separate `/boot` filesystem and forces a reboot. The default killmenow initramfs checks the marker before asking for a password and starts the overwrite with the root mapping closed. Shutdown is requested after the write has completed and flushed. The boot firmware and GRUB may be visible during the handoff. Display blanking across the reboot is not guaranteed.

The installer records the root partition's PARTUUID and byte size and the separate boot filesystem UUID. The offline wipe checks these before writing and refuses a mounted root mapping or a recognizable unexpected filesystem. If power is lost during the overwrite, the marker remains and booting the same killmenow initramfs again attempts to resume. Booting a stock image or a different kernel bypasses the resume service. Power loss between erasing the keyslots and committing the marker can prevent automatic overwrite, while the ordinary unlock path remains gone.

The root partition will have no LUKS header or readable filesystem after a successful full overwrite. It remains an allocated partition in the disk partition table. EFI, `/boot`, other partitions, and external copies stay outside the action. The overwrite covers logical sectors exposed by the device. It cannot establish that remapped or retired flash pages were erased. A retained volume key, captured plaintext, or copies from before the wipe may remain relevant.

Enrollment stores salted verifiers, and the boot verifier is present inside the unencrypted initramfs. A party with access to the image can try guesses offline. Credentials should remain private. Biometric and other PAM services are outside the trigger's scope. Display behavior can differ after a destructive match due to power-off and subsequent boot failure.

## Source layout

| File | Purpose |
| --- | --- |
| `manage` | Installation, credential enrollment, status and removal |
| `helper.c` | Credential verifier |
| `pam-check` | GDM password failure hook |
| `boot-unlock` | Preboot prompt and authentication ordering |
| `trigger` | Root target checks, LUKS keyslot erase, offline overwrite and power-off |
| `module-setup.sh` | dracut integration |
| `tests/check.py` | Local checks for credential parsing, the verifier and supported PAM rules |

The repository includes source and documentation only. Keep verifiers, initramfs files, header backups, compiled binaries, and private credentials out of commits. Development and agent workflows are documented in [AGENTS.md](AGENTS.md). Licensed under the [MIT License](LICENSE).
