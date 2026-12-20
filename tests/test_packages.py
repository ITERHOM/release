import io
import tarfile
import unittest
from unittest.mock import patch
import subprocess
import apple
import verify_cli


class Checks(unittest.TestCase):
    def test_bad_content(self):
        for system in ["linux", "darwin", "windows"]:
            with self.assertRaises(ValueError):
                verify_cli.check_binary(b"plain text", system, "amd64")

    def test_tar_mode(self):
        for mode in [0o644, 0o755]:
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as tar:
                for name in [verify_cli.PROJECT, "README.md"]:
                    entry = tarfile.TarInfo(name)
                    entry.size, entry.mode = 1, mode
                    tar.addfile(entry, io.BytesIO(b"x"))
            if mode == 0o644:
                with self.assertRaisesRegex(ValueError, "permission"):
                    verify_cli.payload(buf.getvalue(), "linux")
            else:
                self.assertEqual(verify_cli.payload(buf.getvalue(), "linux"), b"x")

    def test_linux(self):
        data = bytearray(64)
        data[:7] = b"\x7fELF\x02\x01\x01"
        data[16:20] = b"\x02\x00\x3e\x00"
        verify_cli.check_binary(data, "linux", "amd64")
        with self.assertRaises(ValueError):
            verify_cli.check_binary(data, "linux", "arm64")

    def test_diagnostics(self):
        error = subprocess.CalledProcessError(1, ["codesign"], output="errSecInternalComponent")
        with patch("subprocess.run", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "errSecInternalComponent") as exc:
                apple.run("codesign", "private-argument")
            self.assertNotIn("private-argument", str(exc.exception))
