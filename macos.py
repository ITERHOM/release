"""Validate CLI archives without extracting arbitrary paths or executing candidates."""
import io
import re
import struct
import tarfile

from candidate import LIMIT, PROJECT


def check_identity(details, team):
    lines = details.splitlines()
    if not (re.fullmatch("[A-Z0-9]{10}", team)
            and f"Authority=Developer ID Application: ITERHOM LTD ({team})" in lines
            and f"TeamIdentifier={team}" in lines
            and any(re.match(r"Timestamp=.+", line) for line in lines)
            and any(line.startswith("CodeDirectory ") and "(runtime)" in line for line in lines)):
        raise ValueError("Developer ID, team, secure timestamp or hardened runtime missing")


def accepted(result):
    if result.get("status") != "Accepted" or not result.get("id"):
        raise ValueError("Apple has not accepted this submission")
    return result["id"]


def check_macho(data, arch):
    cpu = {"amd64": 0x01000007, "arm64": 0x0100000C}[arch]
    if len(data) < 32 or struct.unpack_from("<II4xI", data) != (0xFEEDFACF, cpu, 2):
        raise ValueError(f"Expected a thin {arch} Mach-O executable")


def unpack(raw):
    files = {}
    remaining = LIMIT
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r|gz") as tar:
        for entry in tar:
            name = entry.name
            if (not entry.isfile() or entry.issparse() or not 0 <= entry.size <= remaining
                    or name in files or len(files) >= 64
                    or not re.fullmatch(rf"{PROJECT}|README\.md|docs/[a-zA-Z0-9_.-]+\.md", name)):
                raise ValueError("Unexpected macOS archive entry")
            remaining -= entry.size
            files[name] = tar.extractfile(entry).read()
    if PROJECT not in files:
        raise ValueError("Missing executable")
    return files
