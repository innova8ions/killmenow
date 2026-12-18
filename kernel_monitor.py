#!/usr/bin/python3 -I
"""Read-only image inspection. Only the report and delivery receipt are written."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

BOOT = Path("/boot")
REPORT = Path("/var/lib/killmenow-monitor/report")
MARKER = "usr/local/lib/killmenow/boot.armed"


def inspect_image(image):
    if not image.is_file():
        return "image missing"
    reference = image.with_name(image.name + ".killmenow-armed")
    try:
        listing = subprocess.run(
            ["/usr/bin/lsinitrd", image], stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=120, check=True,
            text=True, errors="replace", env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
                                              "LC_ALL": "C"}).stdout
        if not any(line.split() and line.split()[-1].removeprefix("./").lstrip("/") == MARKER
                   for line in listing.splitlines()):
            return "not armed (marker missing)"
        if not reference.is_file():
            return "unverified (staged copy missing)"
        with image.open("rb") as current, reference.open("rb") as staged:
            if hashlib.file_digest(current, "sha256").digest() != hashlib.file_digest(staged, "sha256").digest():
                return "unverified (image differs from staged copy)"
    except (OSError, subprocess.SubprocessError):
        return "inspection failed"
    return "armed"


def checks(updated=None):
    targets = {}
    if updated:
        if not re.fullmatch(r"[A-Za-z0-9._+-]+", updated):
            raise ValueError("Invalid kernel release")
        targets["Updated"] = BOOT / ("initrd.img-" + updated)
    targets["Running"] = BOOT / ("initrd.img-" + os.uname().release)
    targets["Default"] = BOOT / "initrd.img"
    grouped = {}
    for role, path in targets.items():
        try:
            image = path.resolve()
        except (OSError, RuntimeError):
            yield role + ": cannot resolve image", False
            continue
        grouped.setdefault(image, []).append(role)
    for image, roles in grouped.items():
        result = inspect_image(image)
        yield f"{'/'.join(roles)} {image.name}: {result}", result == "armed"


def refresh(updated=None):
    try:
        warnings = [line for line, ok in checks(updated) if not ok]
    except Exception as error:
        warnings = ["Kernel check failed: " + type(error).__name__]
    with tempfile.NamedTemporaryFile(mode="w", dir=REPORT.parent, delete=False) as tmp:
        tmp.write("\n".join(warnings))
        os.fchmod(tmp.fileno(), 0o644)
    os.replace(tmp.name, REPORT)
    print("\n".join(warnings) or "All checked images match their staged copies.")


def notify(runtime):
    receipt = runtime / "killmenow-monitor.receipt"
    try:
        with REPORT.open() as report:
            stamp = str(os.fstat(report.fileno()).st_mtime_ns)
            body = report.read()
    except OSError:
        stamp, body = "missing", "Kernel check report unavailable."
    if not body or (receipt.exists() and receipt.read_text() == stamp):
        return
    subprocess.run(["/usr/bin/notify-send", "--urgency=critical", "--app-name=Kernel monitor",
                    "Preboot protection needs review", body], check=True, timeout=15)
    receipt.write_text(stamp)


if __name__ == "__main__":
    if sys.argv[1:] == ["notify"]:
        notify(Path(os.environ["XDG_RUNTIME_DIR"]))
    elif sys.argv[1:2] == ["refresh"]:
        refresh(*sys.argv[2:])
    else:
        sys.exit("Expected refresh [kernel-release] or notify")
