"""Run: python3 -m unittest scripts/ci/release_test.py   (from the root of internal-ci)"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "release.py")

CHANGELOG = """# Changelog of web

## [Unreleased]

- Fixed a thing.

## 0.1.2 (2026-12-05)

- Old.
"""
CONFIG = {"components": {
    "web": {"tag-prefix": "web-v", "changelog": "web/CHANGELOG.md", "version-files": [],
            "readme-examples": [{"file": "README.md", "prefix": "com.javanix.portal:web:"}]},
    "chart": {"tag-prefix": "chart-v", "changelog": "chart/CHANGELOG.md",
              "version-files": [{"file": "chart/Chart.yaml", "prefix": "version: "}],
              "readme-examples": [{"file": "README.md", "prefix": "    version: "}]}}}


class Release(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        os.chdir(self.d.name)
        for cmd in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"],
                    ["config", "commit.gpgsign", "false"], ["config", "tag.gpgsign", "false"]):
            subprocess.run(["git"] + cmd, check=True)
        os.makedirs("web"); os.makedirs("chart"); os.makedirs(".github")
        json.dump(CONFIG, open(".github/release.json", "w"))
        open("web/CHANGELOG.md", "w").write(CHANGELOG)
        open("chart/CHANGELOG.md", "w").write(CHANGELOG)
        open("chart/Chart.yaml", "w").write("name: x\nversion: 0.3.1\nappVersion: 9.9.9\n")
        open("README.md", "w").write('implementation("com.javanix.portal:web:0.1.2")\n    version: 0.3.1  # pin\n')
        subprocess.run(["git", "add", "-A"], check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], check=True)
        subprocess.run(["git", "tag", "web-v0.1.2"], check=True)

    def run_release(self, *args, ok=True):
        r = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout.strip()

    def test_prepare_from_tag(self):
        self.assertEqual(self.run_release("prepare", "--component", "web", "--bump", "minor", "--date", "2026-12-10"), "0.2.0")
        cl = open("web/CHANGELOG.md").read()
        self.assertIn("## [Unreleased]\n\n## [0.2.0] (2026-12-10)\n\n- Fixed a thing.", cl)
        self.assertIn("com.javanix.portal:web:0.2.0", open("README.md").read())
        self.assertIn("    version: 0.3.1", open("README.md").read())

    def test_prepare_from_version_file_without_tag(self):
        self.assertEqual(self.run_release("prepare", "--component", "chart", "--bump", "patch"), "0.3.2")
        self.assertIn("version: 0.3.2\nappVersion: 9.9.9", open("chart/Chart.yaml").read())
        self.assertIn("    version: 0.3.2  # pin", open("README.md").read())

    def test_explicit_version_must_be_newer(self):
        self.run_release("prepare", "--component", "web", "--version", "0.1.2", ok=False)
        self.assertEqual(self.run_release("prepare", "--component", "web", "--version", "1.0.0"), "1.0.0")

    def test_empty_or_missing_unreleased_still_releases(self):
        open("web/CHANGELOG.md", "w").write("# C\n\n## [Unreleased]\n\n## 0.1.2 (x)\n\n- Old.\n")
        self.assertEqual(self.run_release("prepare", "--component", "web", "--bump", "patch", "--date", "2026-12-10"), "0.1.3")
        cl = open("web/CHANGELOG.md").read()
        self.assertIn("## [Unreleased]\n\n## [0.1.3] (2026-12-10)\n\n- No changes were recorded for this release.\n\n## 0.1.2 (x)", cl)
        open("chart/CHANGELOG.md", "w").write("# C\n\n## 0.1.2 (x)\n\n- Old.\n")
        self.assertEqual(self.run_release("prepare", "--component", "chart", "--bump", "patch", "--date", "2026-12-10"), "0.3.2")
        cl = open("chart/CHANGELOG.md").read()
        self.assertIn("## [Unreleased]\n\n## [0.3.2] (2026-12-10)\n\n- No changes were recorded for this release.\n\n## 0.1.2 (x)", cl)
        self.assertEqual(self.run_release("pending"), "web 0.1.3 web-v0.1.3")

    def test_missing_prefix_fails(self):
        open("README.md", "w").write("nothing here\n")
        self.run_release("prepare", "--component", "web", "--bump", "patch", ok=False)

    def test_pending(self):
        self.assertEqual(self.run_release("pending"), "")
        open("web/CHANGELOG.md", "w").write("# C\n\n## [Unreleased]\n\n## [0.1.3] (2026-12-10)\n\n- New.\n\n## 0.1.2 (x)\n")
        self.assertEqual(self.run_release("pending"), "web 0.1.3 web-v0.1.3")
        subprocess.run(["git", "tag", "web-v0.1.3"], check=True)
        self.assertEqual(self.run_release("pending"), "")


if __name__ == "__main__":
    unittest.main()
