"""Run: python3 -m unittest scripts/ci/packages_cleanup_test.py   (from the root of internal-ci)"""
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("packages_cleanup", os.path.join(HERE, "..", "packages-cleanup.py"))
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)


def v(i, name, *tags):
    return {"id": i, "name": name, "tags": list(tags)}


class Plan(unittest.TestCase):
    def test_keeps_releases_and_what_they_refer_to(self):
        versions = [
            v(1, "sha256:rel", "0.2.0", "0.2"),         # release index
            v(2, "sha256:att"),                         # its attestation (untagged, referenced)
            v(3, "sha256:old-main", "sha-abc1234"),     # a build of main
            v(4, "sha256:edge", "edge"),
            v(5, "sha256:orphan"),                      # untagged, referenced by nobody
            v(6, "sha256:rc", "0.3.0-rc.1"),            # a prerelease is a release
        ]
        refs = {"sha256:rel": ["sha256:att"]}
        keep, drop, why = pc.plan(versions, lambda d: refs.get(d, []))
        self.assertEqual([x["id"] for x in keep], [1, 2, 6])
        self.assertEqual([x["id"] for x in drop], [3, 4, 5])
        self.assertEqual(why[2], "part of the release 0.2.0,0.2")

    def test_release_tag_patterns(self):
        for t in ["1.2.3", "1.2", "0.0.1", "1.2.3-rc.1"]:
            self.assertTrue(pc.is_release_tag(t), t)
        for t in ["sha-abc1234", "edge", "latest", "pr-12", "v1.2.3", "smoke"]:
            self.assertFalse(pc.is_release_tag(t), t)


if __name__ == "__main__":
    unittest.main()
