import json
from pathlib import Path
import tempfile
import unittest

import engineering


class Checks(unittest.TestCase):
    def test_titles(self):
        for title in ["feat(core)!: remove v1", "chore: release v0.0.2", "ci: check"]:
            engineering.subject(title)
        for title in ["oops", "build:", "feat:  ", "feat: ok\nfix: bad", "unknown: test"]:
            with self.assertRaises(ValueError):
                engineering.subject(title)

    def test_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                engineering.project(root)
            for name in ["AGENTS.md", "README.md"]:
                (root / name).write_text("test")
            (root / ".github/workflows").mkdir(parents=True)
            workflow = root / ".github/workflows/check.yml"
            workflow.write_text("  - uses: actions/checkout@v4\n")
            with self.assertRaisesRegex(ValueError, "pin"):
                engineering.project(root)
            workflow.write_text("  - uses: actions/checkout@" + "a"*40 + " # pinned\n")
            engineering.project(root)

    def test_stack_commands(self):
        import os
        import subprocess
        import textwrap
        if os.name != "posix":
            self.skipTest("requires hosted shell")
        path = Path(__file__).resolve().parents[1] / "check-stack/action.yml"
        script = textwrap.dedent(path.read_text().split("run: |\n")[1])
        for stack, tool in [("rust", "cargo"), ("node", "npm"), ("dotnet", "dotnet"), ("go", "go")]:
            stub = tool + '() { echo "$@"; }\n'
            env = dict(os.environ, STACK=stack, DIRECTORY=".", RUNNER_OS="macOS")
            result = subprocess.check_output(["bash", "-c", stub + script], env=env, text=True)
            self.assertIn("test", result)
            self.assertIn("build", result)
            result = subprocess.run(["bash", "-c", tool + "() { return 3; }\n" + script], env=env)
            self.assertEqual(result.returncode, 3)

    def test_rules(self):
        for target in ("branch", "tag"):
            path = Path(__file__).resolve().parents[1] / "rules" / (target + ".json")
            rules = json.loads(path.read_text())
            self.assertEqual(rules["target"], target)
            self.assertEqual(rules["enforcement"], "disabled")
            self.assertFalse(rules["bypass_actors"])
            types = {rule["type"]: rule.get("parameters") for rule in rules["rules"]}
            self.assertTrue({"deletion", "non_fast_forward"} <= types.keys())
            if target == "branch":
                self.assertIn("pull_request", types)
                self.assertEqual(types["required_status_checks"]["required_status_checks"],
                                 [{"context": "Engineering"}])
            else:
                self.assertIn("update", types)
