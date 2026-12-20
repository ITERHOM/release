"""Package only reviewed candidates. Never extract arbitrary ZIP paths."""
import io
import re
import zipfile

import hashlib
import os

LIMIT = 128 * 1024 * 1024
PROJECT = os.environ.get("RELEASE_PROJECT", "sample")
if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", PROJECT):
    raise ValueError("Unsafe project name")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archives(tag):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Expected a stable version")
    return [f"{PROJECT}_{tag[1:]}_{platform}_{arch}.{ext}"
            for platform, ext in (("windows", "zip"), ("darwin", "tar.gz"), ("linux", "tar.gz"))
            for arch in ("amd64", "arm64")]


def contents(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if (len(set(z.namelist())) != len(z.namelist()) or len(z.namelist()) > 64
                or sum(e.file_size for e in z.infolist()) > LIMIT):
            raise ValueError("Duplicate or oversized archive")
        return {name: z.read(name) for name in z.namelist()}


def manifest(files):
    return "".join(f"{digest(data)}  {name}\n" for name, data in sorted(files.items())).encode()


def read_candidate(raw, tag, approved):
    if digest(raw) != approved:
        raise ValueError("Approval must match the exact downloaded candidate SHA-256")
    files = contents(raw)
    if set(files) != set(archives(tag)) | {"draft-id.txt", "checksums.txt"}:
        raise ValueError("Unexpected candidate layout")
    draft = files.pop("draft-id.txt").strip()
    checksums = files.pop("checksums.txt")
    if not re.fullmatch(rb"[1-9][0-9]*", draft) or sorted(checksums.splitlines()) != sorted(manifest(files).splitlines()):
        raise ValueError("Invalid draft ID or archive checksums")
    for name, data in files.items():
        if name.endswith(".zip"):
            docs = contents(data)
            if f"{PROJECT}.exe" not in docs or any(
                    not re.fullmatch(rf"{PROJECT}\.exe|README\.md|docs/[a-zA-Z0-9_.-]+\.md", n)
                    for n in docs):
                raise ValueError("Unexpected Windows ZIP contents")
    return int(draft), files


def package(tag, original, signed):
    if set(signed) != {"amd64", "arm64"} or set(original) != set(archives(tag)):
        raise ValueError("Incomplete release")
    final = original.copy()
    for arch, exe in signed.items():
        name = f"{PROJECT}_{tag[1:]}_windows_{arch}.zip"
        files = contents(original[name])
        if not exe or exe == files[f"{PROJECT}.exe"]:
            raise ValueError("Missing signed binary")
        files[f"{PROJECT}.exe"] = exe
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for path, data in files.items():
                z.writestr(path, data)
        final[name] = buf.getvalue()
    final["checksums.txt"] = manifest(final)
    return final
