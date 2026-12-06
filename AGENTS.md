# Working on killmenow

Read [README.md](README.md) for the supported platform, installation and erasure scope. This repository implements an owner-installed duress action for an encrypted Linux root partition.

## Build and checks

1. Install the documented build dependencies in your development environment if needed.
2. Run `make check` from the repository root. This builds the OpenSSL-based verifier, checks shell syntax, and tests the supported PAM rules and credential handling.
3. If Make is unavailable and the compiler and OpenSSL development files are present, run the equivalent commands below.

```sh
cc -O2 -std=c17 -Wall -Wextra -Werror -fstack-protector-strong -o helper helper.c -lcrypto
bash -n module-setup.sh
for file in boot-unlock pam-check trigger; do dash -n "$file" || exit; done
python3 tests/check.py
```

These checks can run without root and do not install any hooks. Keep compiled binaries, enrolled verifiers, arming files, and machine-specific initramfs images out of commits. For integration tests, use an isolated VM or disposable file-backed LUKS volume and intercept reboot and power-off requests as appropriate.

## Preserve these behaviors

- A successful ordinary credential takes precedence at both authentication surfaces.
- The live GNOME hook erases keyslots and hands off to the offline image. Raw overwrite starts only with the enrolled root partition offline. The target is tied to its LUKS UUID where present, PARTUUID, size, and its separate boot filesystem.
- Leave EFI, the boot filesystem, the partition table, and other volumes outside the overwrite scope. Keep stock initramfs recovery available before triggering.
- Report which checks ran, and distinguish file-backed tests from privileged installation and destructive hardware validation. Read-only status checks do not prove that a hardware wipe has completed.

Installation and removal are privileged host changes. Enrollment and the installation confirmation use the owner's local terminal. Never request that credentials be pasted into chat, issues, commits, or command-line arguments. A real trigger erases data.
