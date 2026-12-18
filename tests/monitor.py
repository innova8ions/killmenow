"""Synthetic image listings and notification delivery, without root or D-Bus."""
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kernel_monitor as monitor

with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess, "run") as run:
    root = monitor.BOOT = Path(tmp)
    monitor.REPORT = root / "report"
    running = root / ("initrd.img-" + os.uname().release)
    default = root / "initrd.img"
    updated = root / "initrd.img-new"
    default.symlink_to(updated)
    running.write_bytes(b"original")
    staged = running.with_name(running.name + ".killmenow-armed")
    run.return_value.stdout = "-rw------- 0 " + monitor.MARKER + "\n"
    assert "copy missing" in monitor.inspect_image(running)
    staged.write_bytes(b"changed")
    assert "differs" in monitor.inspect_image(running)
    staged.write_bytes(running.read_bytes())
    assert monitor.inspect_image(running) == "armed"
    assert "image missing" in monitor.inspect_image(updated)
    updated.write_bytes(b"upgrade")
    run.return_value.stdout = monitor.MARKER + ".backup"
    assert "marker missing" in monitor.inspect_image(updated)
    run.side_effect = subprocess.CalledProcessError(1, "lsinitrd")
    assert monitor.inspect_image(updated) == "inspection failed"

    def listing(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, monitor.MARKER if cmd[1] == running else "")

    run.side_effect = listing
    run.reset_mock()
    monitor.refresh("new")
    assert run.call_count == 2
    assert monitor.REPORT.read_text() == "Updated/Default initrd.img-new: not armed (marker missing)"
    run.reset_mock()
    run.side_effect = subprocess.TimeoutExpired("notify-send", 15)
    try:
        monitor.notify(root)
    except subprocess.TimeoutExpired:
        pass
    else:
        raise AssertionError("Expected notification timeout")
    run.side_effect = None
    monitor.notify(root)
    monitor.notify(root)
    assert run.call_count == 2
    assert run.call_args.args[0][0] == "/usr/bin/notify-send"
    default.unlink()
    default.symlink_to(running)
    run.side_effect = listing
    monitor.refresh()
    assert not monitor.REPORT.read_text()
    run.reset_mock()
    monitor.notify(root)
    run.assert_not_called()
    default.unlink()
    assert any("Default" in line and not ok for line, ok in monitor.checks())
print("Kernel image and notification checks passed")
