"""Run: python3 -m unittest scripts/ci/bump_consumers_test.py   (from the root of internal-ci)"""
import importlib.util
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("bump_consumers", os.path.join(HERE, "..", "bump-consumers.py"))
bc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bc)
CFG = json.load(open(os.path.join(HERE, "..", "..", "config", "consumers.json")))

CATALOG = '[versions]\nportal-identity = "0.2.1"\nportal-web = "0.1.2"\nportal-testkit = "0.1.2"\n'
CHART = "dependencies:\n  - name: portal-lib\n    version: 0.3.1\n    # public OCI chart\n    repository: oci://ghcr.io/javanix-portal/charts\n"
PKG = '{\n  "dependencies": {\n    "@javanix-portal/widgets": "0.3.6",\n    "react": "19.0.0"\n  }\n}\n'


class Bump(unittest.TestCase):
    def test_catalog_edits_only_its_key(self):
        new, old = bc.edit_catalog(CATALOG, "portal-web", "0.1.5")
        self.assertEqual(old, "0.1.2")
        self.assertIn('portal-web = "0.1.5"', new)
        self.assertIn('portal-testkit = "0.1.2"', new)
        self.assertEqual(bc.edit_catalog(CATALOG, "nope", "1.0.0")[1], None)

    def test_chart_edits_the_version_of_the_dependency_only(self):
        new, old = bc.edit_chart("version: 0.0.0\n" + CHART, "portal-lib", "0.3.2")
        self.assertEqual(old, "0.3.1")
        self.assertIn("version: 0.0.0", new)
        self.assertIn("    version: 0.3.2\n    # public OCI chart", new)

    def test_package_json(self):
        new, old = bc.edit_package_json(PKG, "@javanix-portal/widgets", "0.4.0")
        self.assertEqual(old, "0.3.6")
        self.assertIn('"@javanix-portal/widgets": "0.4.0"', new)
        self.assertIn('"react": "19.0.0"', new)

    def test_newer(self):
        self.assertTrue(bc.is_newer("0.1.5", "0.1.2"))
        self.assertFalse(bc.is_newer("0.1.5", "0.1.5"))
        self.assertFalse(bc.is_newer("0.1.5", "0.2.0"))
        self.assertTrue(bc.is_newer("1.0.0", "^0.9.0"))

    def test_plan(self):
        self.assertEqual({r for r, _ in bc.plan(CFG, "portal-lib", "0.3.2")}, {"service-idp", "service-skills", "service-pinmap", "service-rwx", "service-blog"})
        self.assertEqual({r for r, _ in bc.plan(CFG, "web", "0.1.5")}, {"service-skills", "service-pinmap", "service-rwx", "service-blog"})
        self.assertEqual(bc.plan(CFG, "unknown-chart", "1.0.0"), [])

    def test_every_component_has_a_known_kind_and_consumers(self):
        for name, c in CFG["components"].items():
            self.assertIn(c["kind"], ("catalog", "helm", "npm"), name)
            self.assertTrue(c["consumers"], name)


if __name__ == "__main__":
    unittest.main()
