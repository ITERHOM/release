import unittest
from release import authorize, validate_assets


class GateTests(unittest.TestCase):
    def test_merge(self):
        pr = dict(merged=True, merge_commit_sha="sha", title="chore: release v1.2.3",
                  head=dict(ref="release-please--branches--main", repo=dict(id=12)),
                  base=dict(ref="main", repo=dict(id=12)), merged_by=dict(id=23), user=dict(id=34))
        from candidate import digest
        policy = {digest(b"12:23:34")}
        def check(**changes):
            authorize(pr | changes, "sha", "v1.2.3", 12, 23, policy)
        check()
        for change in [dict(merged=False), dict(merged_by=dict(id=44)), dict(user=dict(id=55)),
                       dict(merge_commit_sha="other"), dict(title="chore: release v1.2.4"),
                       dict(head=pr["head"] | {"repo": {"id": 88}})]:
            with self.assertRaises(ValueError):
                check(**change)

    def test_remote_digests(self):
        asset = dict(name="a", state="uploaded", digest="sha256:abcd")
        validate_assets([asset], {"a": "abcd"})
        for bad in [[], [asset, asset], [asset | {"digest": None}], [asset | {"state": "new"}]]:
            with self.assertRaises(ValueError):
                validate_assets(bad, {"a": "abcd"})
