"""Repository checks. Treat pull request data as text only."""
import json
import os
from pathlib import Path
import re
import subprocess


def subject(title):
    if not re.fullmatch(r"(?:feat|feature|fix|perf|refactor|style|deps|test|docs|revert|chore|ci|build)"
                        r"(?:\([\w./-]+\))?!?: \S[^\r\n]*", title):
        raise ValueError("Expected Conventional Commits syntax, e.g. fix(cli): report errors")


def project(root):
    for name in ["README.md", "AGENTS.md"]:
        path = root / name
        if path.is_symlink() or not path.is_file() or not path.read_text(encoding="utf-8").strip():
            raise ValueError(f"Missing project guidance in {name}")
    workflows = root / ".github/workflows"
    paths = list(workflows.glob("*.yml")) + list(workflows.glob("*.yaml"))
    if not paths:
        raise ValueError("Missing workflows")
    for path in paths + list((root / ".github/actions").rglob("action.y*ml")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = re.match(r"""^\s*(?:-\s*)?uses:\s*['"]?([^'"\s#]+)""", line)
            if not match:
                continue
            ref = match[1]
            if ref.startswith("./") or re.fullmatch(r".+@[a-f0-9]{40}", ref):
                continue
            if re.fullmatch(r"docker://.+@sha256:[a-f0-9]{64}", ref):
                continue
            raise ValueError(f"{path}:{number} pin the action by full digest")


def main():
    project(Path.cwd())
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
        pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())["pull_request"]
        subject(pr["title"])
        base, head = pr["base"]["sha"], pr["head"]["sha"]
        if not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (base, head)):
            raise ValueError("Invalid commit range")
        log = subprocess.check_output(["git", "log", "--no-merges", "--format=%H %s",
                                       f"{base}..{head}", "--"], encoding="utf-8")
        for line in log.splitlines():
            sha, _, title = line.partition(" ")
            try:
                subject(title)
            except ValueError as error:
                raise ValueError(f"Commit {sha[:12]} does not follow Conventional Commits") from error
    print("Project guidance and action pins checked. PR events also check title and commits.")


if __name__ == "__main__":
    main()
