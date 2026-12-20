"""Build-only smoke check. Never run with signing or publication permissions."""
import io
import os
from pathlib import Path
import re
import struct
import subprocess
import tarfile
import tempfile

from candidate import PROJECT, archives, contents, manifest
from macos import check_macho, unpack


def check_binary(data, system, arch):
    if len(data) < 64:
        raise ValueError("Truncated executable")
    arm = arch == "arm64"
    if system == "darwin":
        check_macho(data, arch)
    elif system == "linux":
        kind, machine = struct.unpack_from("<HH", data, 16)
        if data[:7] != b"\x7fELF\x02\x01\x01" or kind not in (2, 3) or machine != (183 if arm else 62):
            raise ValueError("Unexpected ELF target")
    elif system == "windows":
        offset = struct.unpack_from("<I", data, 60)[0]
        expected = b"PE\0\0" + struct.pack("<H", 0xaa64 if arm else 0x8664)
        if data[:2] != b"MZ" or data[offset:offset+6] != expected:
            raise ValueError("Unexpected PE target")
    else:
        raise ValueError("Unsupported platform")


def payload(data, system):
    if system == "windows":
        files = contents(data)
        if any(not re.fullmatch(rf"{re.escape(PROJECT)}\.exe|README\.md|docs/[\w.-]+\.md", n)
               for n in files):
            raise ValueError("Unexpected ZIP entry")
        exe = PROJECT + ".exe"
    else:
        files = unpack(data)
        exe = PROJECT
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            if not tar.getmember(exe).mode & 0o111:
                raise ValueError("Missing execute permission")
    if not files.get("README.md") or not files.get(exe):
        raise ValueError("Missing binary or README")
    return files[exe]


def verify(dist, tag, sha):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Invalid source revision")
    names = archives(tag)
    files = {name: (dist / name).read_bytes() for name in names}
    if sorted(manifest(files).splitlines()) != sorted((dist / "checksums.txt").read_bytes().splitlines()):
        raise ValueError("Invalid manifest")
    for name, data in files.items():
        system, arch = name.removesuffix(".tar.gz").removesuffix(".zip").rsplit("_", 2)[-2:]
        binary = payload(data, system)
        check_binary(binary, system, arch)
        if system == "linux" and arch == "amd64":
            with tempfile.TemporaryDirectory() as d:
                path = Path(d).resolve() / PROJECT
                path.write_bytes(binary)
                path.chmod(0o700)

                def run(*args):
                    return subprocess.check_output([path, *args], cwd=d, env={"PATH": os.defpath},
                                                   timeout=15, text=True).strip()

                if run("--version") != tag[1:] or sha not in run("version", "--full"):
                    raise ValueError("Wrong packaged version or revision")
        print(f"Checked {name}")


if __name__ == "__main__":
    verify(Path("dist"), os.environ["TAG"], os.environ["GITHUB_SHA"])
