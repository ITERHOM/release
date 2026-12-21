import plistlib
import struct
import unittest

from native import metadata, read_plist, verify_apple


class NativeTests(unittest.TestCase):
    def test_metadata(self):
        args = ("sample", "1.2.3", "a"*40, "2026-12-20T10:00:00Z")
        win, mac = metadata(*args)
        self.assertEqual(win["StringFileInfo"]["FileVersion"], "1.2.3.0")
        self.assertEqual(mac["CFBundleVersion"], "1.2.3")
        self.assertNotIn("github.com", str((win, mac)))
        for version in ("1.2", "1.2.3rc", "65536.0.0"):
            with self.assertRaises(ValueError):
                metadata("sample", version, *args[2:])

    def test_plist(self):
        args = ("sample", "1.2.3", "a"*40, "2026-12-20T10:00:00Z")
        _, mac = metadata(*args)
        raw = plistlib.dumps(mac)
        header = struct.pack("<I12xII8x", 0xfeedfacf, 1, 152)
        segment = struct.pack("<II16s40xI4x", 25, 152, b"__TEXT", 1)
        section = struct.pack("<16s16s8xQI28x", b"__info_plist", b"__TEXT", len(raw), 184)
        data = header + segment + section + raw
        self.assertEqual(read_plist(data), mac)
        verify_apple(data, *args[:3])
        duplicate = raw.replace(b"<dict>", b"<dict><key>CFBundleIdentifier</key><string>wrong</string>")
        bad_section = struct.pack("<16s16s8xQI28x", b"__info_plist", b"__TEXT", len(duplicate), 184)
        with self.assertRaises(ValueError):
            verify_apple(header + segment + bad_section + duplicate, *args[:3])
        for bad in (data[:-20], data.replace(b"1.2.3", b"1.2.4"), data.replace(b"__TEXT", b"__DATA")):
            with self.assertRaises(ValueError):
                verify_apple(bad, *args[:3])
