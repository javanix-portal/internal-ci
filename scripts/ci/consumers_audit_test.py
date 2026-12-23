"""Run: python3 -m unittest scripts/ci/consumers_audit_test.py   (from the root of internal-ci)"""
import importlib.util
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("consumers_audit", os.path.join(HERE, "..", "consumers-audit.py"))
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)
CFG = json.load(open(os.path.join(HERE, "..", "..", "config", "consumers.json")))

TOML = ('portal-identity = { module = "com.javanix.portal:identity", version.ref = "portal-identity" }\n'
        'x = { module = "com.javanix.portal:web", version.ref = "w" }\n')
CHART = "apiVersion: v2\nname: skills\ndependencies:\n  - name: portal-lib\n    version: 0.3.1\n"
LIBCHART = "apiVersion: v2\nname: portal-lib\ntype: library\nversion: 0.3.2\n"


class Audit(unittest.TestCase):
    def test_detects_each_kind(self):
        found = ca.detect("app", {"backend/gradle/libs.versions.toml": TOML, "deploy/chart/Chart.yaml": CHART,
                                  "frontend/package.json": '{"name":"f","dependencies":{"@javanix-portal/widgets":"0.3.6"}}'})
        self.assertEqual(found, {("identity", "app", "backend/gradle/libs.versions.toml"),
                                 ("web", "app", "backend/gradle/libs.versions.toml"),
                                 ("portal-lib", "app", "deploy/chart"), ("widgets", "app", "frontend")})

    def test_the_producers_themselves_are_not_consumers(self):
        found = ca.detect("p", {"charts/portal-lib/Chart.yaml": LIBCHART,
                                "package.json": '{"name":"@javanix-portal/widgets","devDependencies":{"react":"1"}}'})
        self.assertEqual(found, set())

    def test_skips_build_output_and_docs(self):
        paths = ["a/package.json", "node_modules/x/package.json", "docs/y/Chart.yaml", "b/build/libs.versions.toml", "frontend/e2e/package.json"]
        self.assertEqual(ca.candidate_files(paths), ["a/package.json", "frontend/e2e/package.json"])

    def test_compare_and_report(self):
        listed = ca.expected(CFG)
        missing, stale = ca.compare(listed | {("web", "new-app", "backend/gradle/libs.versions.toml")}, listed)
        self.assertEqual(len(missing), 1)
        self.assertEqual(stale, [])
        self.assertIn("MISSING: `new-app`", ca.report(missing, stale))
        missing, stale = ca.compare(set(), listed)
        self.assertTrue(stale and not missing)
        self.assertIn("STALE", ca.report(missing, stale))
        self.assertEqual(ca.report(*ca.compare(listed, listed)), "")


if __name__ == "__main__":
    unittest.main()
