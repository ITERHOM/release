import io
import tarfile
import unittest

from macos import unpack, check_macho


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
