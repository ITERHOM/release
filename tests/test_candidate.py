import io
import unittest
import zipfile

from candidate import digest
from candidate import archives, read_candidate, package


def compact(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.tag = "v1.2.3"
        self.files = {n: compact({"sample.exe": n.encode(), "README.md": b"guide"})
                      if n.endswith(".zip") else b"portable" for n in archives(self.tag)}
        self.files["checksums.txt"] = "".join(
            f"{digest(data)}  {n}\n" for n, data in self.files.items()).encode()
        self.files["draft-id.txt"] = b"123\n"
        self.raw = compact(self.files)

    def test_approval(self):
        for bad in ["", "0"*64, "*"]:
            with self.assertRaises(ValueError):
                read_candidate(self.raw, self.tag, bad)
        for change in [{"../evil": b"x"}, {"draft-id.txt": b"-1"}, {"checksums.txt": b""},
                       {"sample_1.2.3_linux_arm64.tar.gz": b"edited"}]:
            data = compact(self.files | change)
            with self.assertRaises(ValueError):
                read_candidate(data, self.tag, digest(data))

    def test_packaging(self):
        draft, original = read_candidate(self.raw, self.tag, digest(self.raw))
        self.assertEqual(draft, 123)
        signed = {"amd64": b"signed amd", "arm64": b"signed arm"}
        final = package(self.tag, original, signed)
        self.assertEqual(set(final), set(archives(self.tag)) | {"checksums.txt"})
        for name in archives(self.tag):
            if name.endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(final[name])) as z:
                    self.assertEqual(z.read("README.md"), b"guide")
                    self.assertEqual(z.read("sample.exe"), signed[name[-9:-4]])
            else:
                self.assertEqual(final[name], self.files[name])
            self.assertIn(f"{digest(final[name])}  {name}\n".encode(), final["checksums.txt"])
        with self.assertRaises(ValueError):
            package(self.tag, original, {"amd64": b"signed amd"})
