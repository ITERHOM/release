import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import apple
from candidate import archives, manifest
from macos import packages


class DeliveryTests(unittest.TestCase):
    def test_require_both_tickets(self):
        tag = "v1.2.3"
        files = {name: b"original" for name in archives(tag)}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, TAG=tag, APPLE_TEAM="team",
                                                             KEY_ID="key", ISSUER="issuer"):
            cwd = Path.cwd()
            try:
                os.chdir(tmp)
                with zipfile.ZipFile("windows.zip", "w") as archive:
                    for name, data in files.items():
                        archive.writestr(name, data)
                    archive.writestr("checksums.txt", manifest(files))
                for name in packages(tag):
                    Path(name).write_bytes(b"package")
                ok = json.dumps({"id": "test", "status": "Accepted"})
                with patch.object(apple, "build_pkg", return_value=b"signed"), patch.object(apple, "run"), \
                        patch("subprocess.check_output", side_effect=[ok, "{}", ok, ok]):
                    with self.assertRaises(ValueError):
                        apple.main("test", "test")
                    self.assertFalse(Path("out").exists())
                    apple.main("test", "test")
                final = {p.name: p.read_bytes() for p in Path("out").iterdir()}
                checksums = final.pop("checksums.txt")
                self.assertEqual(set(final), set(archives(tag) + packages(tag)))
                self.assertEqual(checksums, manifest(final))
                for name in files:
                    self.assertEqual(final[name], b"signed" if "_darwin_" in name else b"original")
            finally:
                os.chdir(cwd)
