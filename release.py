"""Release gate and draft publication. Run only from the pinned workflow."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from candidate import PROJECT, archives, contents, digest, manifest, package, read_candidate
from macos import packages

# SHA-256 of repository ID, merger ID and bot ID separated by colons.
POLICY = {"3f83ff67ade3773a2fb2de512b3076d5969f84cdb79939b30e9dd42f188db2cc"}


def authorize(pr, sha, tag, repo_id, actor_id, policy):
    key = digest(f"{repo_id}:{actor_id}:{pr['user']['id']}".encode())
    if not (key in policy and pr["merged"] and pr["merged_by"]["id"] == actor_id
            and pr["merge_commit_sha"] == sha and pr["title"] == f"chore: release {tag}"
            and pr["head"]["repo"]["id"] == pr["base"]["repo"]["id"] == repo_id
            and pr["base"]["ref"] == "main" and pr["head"]["ref"] == "release-please--branches--main"):
        raise ValueError("Unauthorized release PR")


def validate_assets(assets, expected):
    actual = {a["name"]: a["digest"] for a in assets if a["state"] == "uploaded"}
    if len(assets) != len(expected) or actual != {n: "sha256:" + h for n, h in expected.items()}:
        raise ValueError("Remote assets differ from verified files")


def gh(*args):
    return subprocess.check_output(["gh", *args])


def api(path, *args):
    return json.loads(gh("api", "repos/" + os.environ["GITHUB_REPOSITORY"] + "/" + path, *args))


def gate(tag, sha):
    prs = [p for p in api(f"commits/{sha}/pulls") if p["merge_commit_sha"] == sha]
    if len(prs) != 1:
        raise ValueError("Expected exactly one merged PR")
    authorize(api(f"pulls/{prs[0]['number']}"), sha, tag, int(os.environ["GITHUB_REPOSITORY_ID"]),
              int(os.environ["GITHUB_ACTOR_ID"]), POLICY)
    if api("git/ref/tags/" + tag)["object"]["sha"] != sha:
        raise ValueError("Tag moved")


def artifact():
    aid = os.environ["ARTIFACT_ID"]
    if not re.fullmatch("[0-9]+", aid):
        raise ValueError("Missing artifact ID")
    path = f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{aid}/zip"
    raw = gh("api", path)
    expected = os.environ["ARTIFACT_DIGEST"].removeprefix("sha256:")
    if digest(raw) != expected:
        raise ValueError("Artifact digest mismatch")
    return raw


def check_draft(path, tag, sha, expected):
    release = api(path)
    if not (release["draft"] and not release["prerelease"] and release["tag_name"] == tag
            and release["target_commitish"] == sha):
        raise ValueError("Wrong draft or commit")
    validate_assets(release["assets"], expected)


def main(mode):
    tag, sha, draft = (os.environ[k] for k in ("TAG", "GITHUB_SHA", "DRAFT_ID"))
    names = archives(tag)
    if not re.fullmatch("[1-9][0-9]*", draft):
        raise ValueError("Invalid draft ID")
    path = f"releases/{draft}"
    if mode in ("gate", "publish"):
        gate(tag, sha)
        if mode == "gate":
            return
        files = contents(artifact())
        checksums = files.pop("checksums.txt")
        if set(files) != set(names + packages(tag)) or manifest(files) != checksums:
            raise ValueError("Invalid signed set")
        files["checksums.txt"] = checksums
        check_draft(path, tag, sha, {})
        for name, data in files.items():
            Path(name).write_bytes(data)
        gh("release", "upload", tag, *files, "--repo", os.environ["GITHUB_REPOSITORY"])
        expected = {n: digest(data) for n, data in files.items()}
        gate(tag, sha)
        check_draft(path, tag, sha, expected)
        result = api(path, "-X", "PATCH", "-F", "draft=false")
        validate_assets(result["assets"], expected)
        if result["draft"]:
            raise ValueError("Release still in draft")
        print(result["html_url"])
        return
    if mode == "prepare":
        Path("candidate.zip").write_bytes(artifact())
    raw = Path("candidate.zip").read_bytes()
    received, files = read_candidate(raw, tag, os.environ["ARTIFACT_DIGEST"].removeprefix("sha256:"))
    if str(received) != draft:
        raise ValueError("Wrong draft")
    payload = Path("payload")
    arches = ("amd64", "arm64")
    if mode == "prepare":
        payload.mkdir()
        for arch in arches:
            data = contents(files[f"{PROJECT}_{tag[1:]}_windows_{arch}.zip"])[f"{PROJECT}.exe"]
            (payload / f"{arch}.exe").write_bytes(data)
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                print(f"{arch}={digest(data)}", file=output)
    elif mode == "package":
        out = Path("out")
        out.mkdir()
        final = package(tag, files, {a: (payload / f"{a}.exe").read_bytes() for a in arches})
        for name, data in final.items():
            (out / name).write_bytes(data)
    else:
        raise ValueError("Unknown operation")


if __name__ == "__main__":
    main(sys.argv[1])
