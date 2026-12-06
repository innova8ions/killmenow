"""Non-privileged verification of the source package."""
import hashlib
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
manager = runpy.run_path(str(ROOT / "manage"))


def check_pam_stack():
    def generate(lines):
        original = Path.read_text
        def read_text(path, *args, **kwargs):
            if path == Path("/etc/pam.d/common-auth"):
                return "\n".join(lines)
            return original(path, *args, **kwargs)
        from unittest.mock import patch
        with patch.object(Path, "read_text", read_text):
            return manager["pam_stack"]().splitlines()

    fallback = ["auth requisite pam_deny.so", "auth required pam_permit.so"]
    for with_sss in (False, True):
        primary = [f"auth [success={1 + with_sss} default=ignore] pam_unix.so nullok"]
        if with_sss:
            primary.append("auth [success=1 default=ignore] pam_sss.so use_first_pass")
        stack = generate(primary + fallback)
        assert f"success={2 + with_sss} " in stack[0]
        assert "pam_exec.so" in stack[len(primary)]
        assert stack[-2:] == fallback

    try:
        generate(["auth sufficient pam_fprintd.so"] + fallback)
    except ValueError:
        pass
    else:
        raise AssertionError("Unsupported PAM stack accepted")


def check_verifier():
    with tempfile.TemporaryDirectory() as directory:
        record = Path(directory) / "record"
        sample = "a phrase: #42 ü".encode()
        salt = bytes(range(32))
        record.write_bytes(salt + hashlib.pbkdf2_hmac("sha256", sample, salt, 600000))
        command = [ROOT / "helper", "verify", record]
        for value, expected in [(sample, 0), (b"wrong", 1), (b"", 2), (b"x" * 512, 2)]:
            result = subprocess.run(command, input=value, check=False)
            assert result.returncode == expected, (result.returncode, expected)
        record.write_bytes(b"invalid")
        assert subprocess.run(command, input=sample, check=False).returncode == 2


def check_enrollment_input():
    from unittest.mock import patch
    for value in ("0007", "a phrase that includes spaces ☃", "x"):
        with patch("getpass.getpass", side_effect=[value, value]):
            assert manager["confirmed"]("Fixture") == value.encode()
    for replies in ([""], ["abc", "def"], ["x" * 512]):
        with patch("getpass.getpass", side_effect=replies):
            try:
                manager["confirmed"]("Fixture")
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid confirmation accepted")


if __name__ == "__main__":
    check_pam_stack()
    check_verifier()
    check_enrollment_input()
    print("PAM stack, credential enrollment and verifier checks passed")
