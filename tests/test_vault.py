"""Exercise the Apple credential loader on hosted macOS with disposable inputs."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class VaultTests(unittest.TestCase):
    def test_pinned_scripts(self):
        import re
        workflow = Path(".github/workflows/windows.yml").read_text()
        apple = workflow.split("\n  apple:\n")[1].split("\n  publish:\n")[0]
        pin = re.search(r"ref: ([0-9a-f]{40})\n", apple)[1]
        windows = workflow.split("\n  sign:\n")[1].split("\n  apple:\n")[0]
        self.assertIn("ref: " + pin, windows)
        for name in ["signing_url.py", "signing-url/action.yml", "native.ps1", "policy.ps1", "apple.sh", "keychain.sh", "apple.py", "native.py", "candidate.py", "macos.py", "release.py"]:
            pinned = subprocess.check_output(["git", "show", f"{pin}:{name}"])
            self.assertEqual(pinned, Path(name).read_bytes().replace(b"\r\n", b"\n"), name)

    def test_sources(self):
        script = Path("apple.sh").read_text()
        self.assertIn("developer-id-$role", script)
        for key in ["role-password", "role-p12", "secret team-id", "secret notary-key-id",
                    "secret notary-issuer-id"]:
            self.assertNotIn(key, script)

    @unittest.skipUnless(shutil.which("bash") and os.name == "posix", "needs bash")
    def test_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            def stub(name, body):
                file = Path(tmp) / name
                file.write_text("#!/bin/bash\nset -eu\n" + body)
                file.chmod(0o700)

            stub("az", """echo "$*" >> "$RUNNER_TEMP/lookups"
printf 'ZHVtbXk='""")
            stub("base64", "cat")
            stub("security", """case "$1" in
  list-keychains)
    if [[ $# == 3 ]]; then
      echo '    "/tmp/Login Keychain"'
    else
      printf '%s\\n' "$5" >> "$RUNNER_TEMP/search"
    fi ;;
  import) [[ "$*" == *"-P  -T"* ]] ;;
  find-identity) printf 'Developer ID Application: ITERHOM LTD (AB12345678)\\nDeveloper ID Installer: ITERHOM LTD (AB12345678)\\n' ;;
esac""")
            stub("xcrun", '[[ "$*" == "notarytool history "* ]]')
            env = dict(os.environ, PATH=tmp + ":" + os.environ["PATH"], RUNNER_TEMP=tmp,
                       APPLE_VAULT="demo-vault", APPLE_TEAM="AB12345678", KEY_ID="ABCDEFGHIJ",
                       ISSUER="12345678-1234-1234-1234-123456789abc")
            subprocess.run(["bash", "apple.sh", "preflight"], env=env, check=True)
            calls = (Path(tmp) / "lookups").read_text().splitlines()
            self.assertEqual([c.split("--name ")[1].split()[0] for c in calls],
                             ["apple-developer-id-application", "apple-developer-id-installer",
                              "apple-notary-p8"])
            self.assertFalse(list(Path(tmp).glob("apple.*")))
            active, restored = (Path(tmp) / "search").read_text().splitlines()
            self.assertTrue(active.endswith("/signing.keychain-db"))
            self.assertEqual(restored, "/tmp/Login Keychain")
            stub("xcrun", "exit 8")
            self.assertEqual(subprocess.run(["bash", "apple.sh", "preflight"], env=env).returncode, 8)
            self.assertEqual((Path(tmp) / "search").read_text().splitlines()[-1], restored)
            self.assertFalse(list(Path(tmp).glob("apple.*")))
            calls = (Path(tmp) / "lookups").read_text().splitlines()
            env["KEY_ID"] = ""
            result = subprocess.run(["bash", "apple.sh", "preflight"], env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((Path(tmp) / "lookups").read_text().splitlines(), calls)
