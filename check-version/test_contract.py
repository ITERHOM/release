import copy
import unittest

from contract import validate, validate_full


class Reports(unittest.TestCase):
    def test_contract(self):
        client = dict(name="example", version="1.0.0", gitTag="v1.0.0", gitCommit="a"*40,
                      versionDate="2026-01-01T00:00:00Z", buildDate="2026-01-01T00:01:00Z",
                      channel="release", gitTreeState="clean", platform="linux/amd64",
                      toolchain="rustc 1", distribution="archive", publisher="Example",
                      repository="https://example.org/example")
        report = dict(schemaVersion=1, client=client)
        expected = dict(name="example", channel="release", version="1.0.0", gitCommit="a"*40)
        validate(report, expected)
        for key, value in dict(gitCommit="b"*40, version="2", gitTreeState="modified",
                               versionDate="20260101T000000Z", buildDate="unknown", toolchain="", gitTag="v0.0.1",
                               channel="snapshot", extra="unexpected").items():
            bad = copy.deepcopy(report)
            bad["client"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(bad, expected)

    def test_full_labels(self):
        client = dict(versionDate="a", buildDate="b", platform="linux/amd64")
        lines = ["VersionDate: a", "BuildDate: b", "OS/Arch: linux/amd64"]
        validate_full(lines, client)
        for bad in (lines + lines, lines[:2], ["VersionDate: b", "BuildDate: a", lines[2]]):
            with self.assertRaises(ValueError):
                validate_full(bad, client)
