"""ENG-05 offline CLI smoke test. Use a disposable, unprivileged build runner."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import tempfile

import jsonschema
import yaml

SCHEMA = json.loads(Path(__file__).with_name("version-v1.schema.json").read_bytes())
jsonschema.Draft202012Validator.check_schema(SCHEMA)


def validate(report, expected):
    if not jsonschema.Draft202012Validator(SCHEMA).is_valid(report):
        raise ValueError("Invalid ENG-05 v1 report")
    client = report["client"]
    for key, value in expected.items():
        if value and client[key] != value:
            raise ValueError(f"Unexpected {key}")
    for key in ("versionDate", "buildDate"):
        if client[key] == "unknown" and client["channel"] == "development":
            continue
        if datetime.fromisoformat(client[key]).tzinfo is None:
            raise ValueError(f"Missing offset in {key}")
    tagged = client["channel"] in ("release", "prerelease")
    if client["gitTag"] != ("v" + client["version"] if tagged else "unknown"):
        raise ValueError("Incorrect tag")
    if tagged and client["gitTreeState"] != "clean":
        raise ValueError("Tagged source must be clean")
    for key in ("version", "toolchain", "platform", "distribution", "gitCommit"):
        if client[key] == "unknown":
            raise ValueError(f"Missing {key}")


def validate_full(lines, client):
    fields = {}
    for line in lines:
        label, sep, value = line.partition(":")
        key = label.strip().lower().replace("os/arch", "platform")
        if not sep or key in fields:
            raise ValueError("Invalid or duplicate field")
        fields[key] = value.strip()
    for key, value in client.items():
        if fields.get(key.lower()) != value:
            raise ValueError(f"Incorrect full field: {key}")


def check(binary, expected, directory, client_only):
    def run(*args):
        result = subprocess.run([binary, *args], env={"PATH": os.defpath}, cwd=directory,
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
        if result.returncode:
            raise ValueError(f"Version command failed: {args}")
        return result.stdout.decode().removesuffix("\n")

    base = ["--client"] if client_only else []
    report = json.loads(run("version", "--client", "-o", "json"))
    validate(report, expected)
    if yaml.safe_load(run("v", *base, "--output", "yaml")) != report:
        raise ValueError("JSON and YAML disagree")
    client = report["client"]
    for args in (["--version"], ["version", *base, "--short"], ["v", "--client", "--short"]):
        if run(*args) != client["version"]:
            raise ValueError(f"Incorrect version: {args}")
    validate_full(run("version", *base, "--full").splitlines(), client)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("name")
    parser.add_argument("channel", choices=SCHEMA["properties"]["client"]["properties"]["channel"]["enum"])
    parser.add_argument("commit")
    parser.add_argument("--version")
    parser.add_argument("--client-only", action="store_true")
    args = parser.parse_args()
    if args.channel != "snapshot" and not args.version:
        parser.error("supply the expected version")
    with tempfile.TemporaryDirectory() as directory:
        check(args.binary.resolve(strict=True), dict(name=args.name, channel=args.channel,
              gitCommit=args.commit, version=args.version), directory, args.client_only)
