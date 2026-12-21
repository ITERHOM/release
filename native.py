"""ENG-05 stable CLI profile. Use the same inputs for native resources and checks."""
from datetime import datetime
import json
from pathlib import Path
import plistlib
import re
import struct
import sys

PREFIX = "com.iterhom."
SITE = "https://iterhom.com"


def metadata(project, version, revision, built, disclose=False):
    if not (re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9-]*", project)
            and re.fullmatch("[0-9a-f]{40}", revision)
            and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)
            and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", built)):
        raise ValueError("Invalid native identity")
    datetime.fromisoformat(built.replace("Z", "+00:00"))
    parts = list(map(int, version.split(".")))
    if max(parts) > 65535:
        raise ValueError("Windows version component out of range")
    numbers = dict(zip(("Major", "Minor", "Patch", "Build"), parts + [0]))
    fixed = dict(FileVersion=numbers, ProductVersion=numbers, FileFlagsMask="3f",
                 FileFlags="00", FileOS="040004", FileType="01", FileSubType="00")
    url = f"https://github.com/ITERHOM/{project}" if disclose else SITE
    title = f"ITERHOM {project}"
    copyright_text = f"© {built[:4]} ITERHOM LTD"
    strings = dict(CompanyName="ITERHOM LTD", ProductName=project, FileDescription=title,
                   FileVersion=version + ".0", ProductVersion=version, InternalName=project,
                   OriginalFilename=project + ".exe", LegalCopyright=copyright_text,
                   Comments=f"{url} | v{version} | {revision} | {built} | release")
    windows = dict(FixedFileInfo=fixed, StringFileInfo=strings,
                   VarFileInfo=dict(Translation=dict(LangID="0409", CharsetID="04B0")))
    apple = dict(CFBundleIdentifier=PREFIX + project, CFBundleExecutable=project,
                 CFBundleName=project, CFBundleDisplayName=title,
                 CFBundleShortVersionString=version, CFBundleVersion=version,
                 NSHumanReadableCopyright=copyright_text)
    apple.update({PREFIX + "sourceURL": url, PREFIX + "sourceRevision": revision,
                  PREFIX + "buildDate": built, PREFIX + "releaseChannel": "release",
                  PREFIX + "sourceTag": "v" + version})
    return windows, apple


def read_plist(data):
    # Thin little-endian 64-bit Mach-O. Only accept one __TEXT,__info_plist.
    if len(data) < 32 or data[:4] != b"\xcf\xfa\xed\xfe":
        raise ValueError("Invalid Mach-O")
    count, size = struct.unpack_from("<II", data, 16)
    end = 32 + size
    offset = 32
    result = None
    for _ in range(count):
        if offset + 8 > end or end > len(data):
            raise ValueError("Truncated load commands")
        cmd, length = struct.unpack_from("<II", data, offset)
        if length < 8 or offset + length > end:
            raise ValueError("Invalid command size")
        if cmd == 25 and data[offset+8:offset+24].rstrip(b"\0") == b"__TEXT":
            if length < 72 or length != 72 + 80 * struct.unpack_from("<I", data, offset+64)[0]:
                raise ValueError("Invalid text segment")
            for pos in range(offset+72, offset+length, 80):
                section, segment, n, start = struct.unpack_from("<16s16s8xQI", data, pos)
                if section.rstrip(b"\0") == b"__info_plist":
                    if (segment.rstrip(b"\0") != b"__TEXT" or result is not None
                            or start < end or n > 16384 or start+n > len(data)):
                        raise ValueError("Unexpected plist section")
                    raw = data[start:start+n].rstrip(b"\0")
                    result = plistlib.loads(raw)
                    if plistlib.dumps(result) != raw:
                        raise ValueError("Duplicate or noncanonical plist fields")
        offset += length
    if offset != end or not isinstance(result, dict):
        raise ValueError("Missing native plist")
    return result


def verify_apple(data, project, version, revision, disclose=False, built=None):
    actual = read_plist(data)
    _, expected = metadata(project, version, revision, built or actual[PREFIX+"buildDate"], disclose)
    if actual != expected:
        raise ValueError("Apple identity mismatch")
    return actual


if __name__ == "__main__":
    project, version, revision, built, disclosure, dest = sys.argv[1:]
    if disclosure not in ("company", "repository"):
        raise ValueError("Select a disclosure policy")
    win, mac = metadata(project, version, revision, built, disclosure == "repository")
    root = Path(dest)
    root.mkdir(parents=True, exist_ok=True)
    (root / "versioninfo.json").write_text(json.dumps(win), encoding="utf-8")
    (root / "Info.plist").write_bytes(plistlib.dumps(mac))
