import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

from macos import unpack, check_macho, check_identity, accepted


def archive(extra=None):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        for name in ["sample", "docs/setup.md", "README.md"]:
            item = tarfile.TarInfo(name)
            item.mode = 0o755 if name == "sample" else 0o644
            item.size = 4
            tar.addfile(item, io.BytesIO(b"data"))
        if extra:
            tar.addfile(extra)
    return raw.getvalue()


class MacTests(unittest.TestCase):
    def test_production_identity(self):
        team = "AB12345678"
        details = ("Authority=Developer ID Application: ITERHOM LTD (AB12345678)\n"
                   "TeamIdentifier=AB12345678\nTimestamp=20 Dec 2026\n"
                   "CodeDirectory v=20500 size=512 flags=0x10000(runtime) hashes=1")
        check_identity(details, team)
        for marker in ["Developer ID Application", "TeamIdentifier", "Timestamp=", "(runtime)", "ITERHOM LTD"]:
            with self.assertRaises(ValueError):
                check_identity(details.replace(marker, ""), team)

    def test_notarization_required(self):
        self.assertEqual(accepted({"status": "Accepted", "id": "submission"}), "submission")
        for result in [{}, {"status": "Accepted"}, {"status": "In Progress", "id": "123"},
                       {"status": "Invalid", "id": "123"}]:
            with self.assertRaises(ValueError):
                accepted(result)

    @unittest.skipUnless(sys.platform == "darwin", "requires the macOS SDK and codesign")
    def test_native_signing_rehearsal(self):
        with tempfile.TemporaryDirectory() as temp:
            for arch, target in [("amd64", "x86_64"), ("arm64", "arm64")]:
                path = Path(temp) / arch
                subprocess.run(["xcrun", "clang", "-arch", target, "-x", "c", "-", "-o", path],
                               input=b"int main(void) {return 0;}", check=True)
                check_macho(path.read_bytes(), arch)
                subprocess.run(["codesign", "--force", "--sign", "-", "--options", "runtime",
                                "--timestamp=none", path], check=True)
                subprocess.run(["codesign", "--verify", "--strict", path], check=True)
                check_macho(path.read_bytes(), arch)

    def test_layout(self):
        self.assertEqual(unpack(archive())["sample"], b"data")
        link = tarfile.TarInfo("docs/link.md")
        link.type = tarfile.SYMTYPE
        link.linkname = "sample"
        for extra in [link, tarfile.TarInfo("../escape"), tarfile.TarInfo("sample"),
                      tarfile.TarInfo("extra")]:
            with self.assertRaises(ValueError):
                unpack(archive(extra))

    def test_architecture(self):
        header = bytes.fromhex("cffaedfe 0c000001 00000000 02000000") + bytes(16)
        check_macho(header, "arm64")
        for data, arch in [(header, "amd64"), (header[:16], "arm64"),
                           (header[:12] + bytes(20), "arm64")]:
            with self.assertRaises(ValueError):
                check_macho(data, arch)
