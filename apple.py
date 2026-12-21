"""Sign both architectures, notarize the two packages, then rebuild the release."""
import json
import os
from pathlib import Path
import subprocess
import sys

from native import verify_apple
from candidate import PROJECT, archives, contents, manifest
from macos import accepted, check_identity, check_macho, packages, repack, unpack


def run(*args):
    try:
        return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT).stdout
    except subprocess.CalledProcessError as error:
        # Only report known diagnostics. Never print argv or raw subprocess output.
        hints = ("errSecInternalComponent", "unable to build chain", "User interaction is not allowed",
                 "no identity found", "timestamp service", "CSSMERR_TP_NOT_TRUSTED",
                 "resource fork", "not signed at all", "rejected")
        reason = next((hint for hint in hints if hint.lower() in (error.stdout or "").lower()),
                      "unclassified signing or validation error")
        raise RuntimeError(f"{args[0]} exited {error.returncode} ({reason})") from None


def build_pkg(name, raw, chain, team, version):
    arch = name.removesuffix(".pkg").rsplit("_", 1)[1]
    files = unpack(raw)
    check_macho(files[PROJECT], arch)
    args = (PROJECT, version, os.environ["GITHUB_SHA"], os.environ["DISCLOSE_REPOSITORY"] == "true",
            os.environ["NATIVE_DATE"])
    original = verify_apple(files[PROJECT], *args)
    root = Path(arch)
    root.mkdir(mode=0o755)
    root.chmod(0o755)
    exe = root / PROJECT
    exe.write_bytes(files[PROJECT])
    exe.chmod(0o755)
    identity = f"ITERHOM LTD ({team})"
    run("codesign", "--force", "--options", "runtime", "--timestamp", "--keychain", chain,
        "--identifier", f"com.iterhom.{PROJECT}", "--sign", "Developer ID Application: " + identity, exe)
    run("codesign", "--verify", "--strict", exe)
    details = run("codesign", "-dv", "--verbose=4", exe)
    check_identity(details, team)
    if f"Identifier=com.iterhom.{PROJECT}" not in details.splitlines():
        raise ValueError("Unexpected code identifier")
    signed = exe.read_bytes()
    check_macho(signed, arch)
    if verify_apple(signed, *args) != original:
        raise ValueError("Signing changed application metadata")
    installer = "Developer ID Installer: " + identity
    run("pkgbuild", "--root", root, "--install-location", "/usr/local/bin", "--ownership", "recommended",
        "--identifier", f"com.iterhom.{PROJECT}", "--version", version, "--keychain", chain,
        "--sign", installer, "--timestamp", name)
    if installer not in run("pkgutil", "--check-signature", name):
        raise ValueError("Unexpected installer identity")
    return repack(files, signed)


def main(chain, key):
    tag = os.environ["TAG"]
    files = contents(Path("windows.zip").read_bytes())
    sums = files.pop("checksums.txt")
    if set(files) != set(archives(tag)) or sums != manifest(files):
        raise ValueError("Invalid Windows stage")
    for name in packages(tag):
        archive = name.removesuffix(".pkg") + ".tar.gz"
        files[archive] = build_pkg(name, files[archive], chain, os.environ["APPLE_TEAM"], tag[1:])
    for name in packages(tag):
        auth = ["--key", key, "--key-id", os.environ["KEY_ID"], "--issuer",
                os.environ["ISSUER"], "--output-format", "json"]
        response = subprocess.check_output(["xcrun", "notarytool", "submit", name, *auth])
        submission = json.loads(response)["id"]
        print(name, "submitted", submission, flush=True)
        result = subprocess.check_output(["xcrun", "notarytool", "wait", submission,
                                          "--timeout", "30m", *auth])
        if accepted(json.loads(result)) != submission:
            raise ValueError("Mismatched Apple submission")
        print(name, "accepted", submission, flush=True)
        run("xcrun", "stapler", "staple", name)
        run("xcrun", "stapler", "validate", name)
        run("pkgutil", "--check-signature", name)
        run("spctl", "--assess", "--type", "install", name)
        files[name] = Path(name).read_bytes()
    files["checksums.txt"] = manifest(files)
    out = Path("out")
    out.mkdir()
    for name, data in files.items():
        (out / name).write_bytes(data)


if __name__ == "__main__":
    main(*sys.argv[1:])
