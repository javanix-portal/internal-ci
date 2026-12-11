"""Run: python3 -m unittest scripts/ci/repo_settings_test.py   (from the root of internal-ci)"""
import importlib.util
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("repo_settings", os.path.join(HERE, "..", "repo-settings.py"))
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
CFG = json.load(open(os.path.join(HERE, "..", "..", "config", "repo-settings.json")))


class Settings(unittest.TestCase):
    def test_main_ruleset(self):
        r = rs.main_ruleset(CFG, ["a", "b"])
        types = [x["type"] for x in r["rules"]]
        self.assertEqual(types, ["deletion", "non_fast_forward", "required_linear_history", "pull_request", "required_status_checks"])
        pr = r["rules"][3]["parameters"]
        self.assertEqual(pr["allowed_merge_methods"], ["squash"])
        self.assertTrue(pr["require_code_owner_review"])
        self.assertEqual(pr["required_approving_review_count"], 1)
        self.assertEqual([c["context"] for c in r["rules"][4]["parameters"]["required_status_checks"]], ["a", "b"])
        self.assertEqual(r["bypass_actors"][0]["actor_type"], "OrganizationAdmin")
        self.assertEqual(r["conditions"]["ref_name"]["include"], ["~DEFAULT_BRANCH"])

    def test_tag_ruleset_has_the_app_as_bypass(self):
        r = rs.tag_ruleset(CFG, "12345")
        self.assertIn({"actor_id": 12345, "actor_type": "Integration", "bypass_mode": "always"}, r["bypass_actors"])
        self.assertEqual([x["type"] for x in r["rules"]], ["creation", "update", "deletion"])

    def test_profiles(self):
        self.assertEqual(rs.profile_of(CFG, "service-rwx")[0], "app")
        self.assertEqual(rs.profile_of(CFG, "a-new-repo")[0], "baseline")
        self.assertEqual(rs.profile_of(CFG, "a-new-repo", "app")[0], "app")
        with self.assertRaises(SystemExit):
            rs.profile_of(CFG, "x", "nope")

    def test_the_release_app_id_is_in_the_config(self):
        self.assertEqual(CFG["release-app-id"], 6163539)

    def test_every_configured_repo_has_a_known_profile(self):
        for repo, v in CFG["repos"].items():
            self.assertIn(v["profile"], CFG["profiles"], repo)

    def test_dry_run_only_reads(self):
        called = []
        rs.gh = lambda method, path, body=None: called.append((method, path)) or []
        run = rs.Run(True)
        rs.apply_repo(CFG, "service-rwx", run)
        self.assertTrue(called)
        self.assertEqual({m for m, _ in called}, {"GET"})
        self.assertEqual(run.failed, 0)

    def test_prune_deletes_only_unmanaged_own_rulesets_and_classic_protection(self):
        calls = []

        def fake(method, path, body=None):
            calls.append((method, path))
            if method == "GET" and "/rulesets" in path:
                return [{"id": 1, "name": "old", "source_type": "Repository"},
                        {"id": 2, "name": "main protection", "source_type": "Repository"},
                        {"id": 3, "name": "from-the-org", "source_type": "Organization"}]
            if method == "GET" and path.endswith("/branches/main/protection"):
                return {"url": "classic protection exists"}
            if method == "GET" and path.endswith("/branches/dev/protection"):
                raise rs.GhError("GET ...: gh: Branch not protected (HTTP 404)")
            if method == "GET" and "/branches" in path:
                return [{"name": "main"}, {"name": "dev"}]   # "dev" is protected by a ruleset only
            return None
        rs.gh = fake
        run = rs.Run(False)
        rs.prune(run, "o", "r", {"main protection"})
        deletes = [c for c in calls if c[0] == "DELETE"]
        self.assertEqual(deletes, [("DELETE", "repos/o/r/rulesets/1"), ("DELETE", "repos/o/r/branches/main/protection")])
        self.assertEqual(run.failed, 0)

    def test_branch_protected_only_by_a_ruleset_is_not_an_error(self):
        def fake(method, path, body=None):
            if method == "GET" and "/rulesets" in path:
                return []
            if method == "GET" and path.endswith("/protection"):
                raise rs.GhError("GET x: gh: Branch not protected (HTTP 404)")
            if method == "GET" and "/branches" in path:
                return [{"name": "main"}]
            raise AssertionError(f"unexpected call {method} {path}")
        rs.gh = fake
        run = rs.Run(False)
        rs.prune(run, "o", "r", set())
        self.assertEqual(run.failed, 0)

    def test_tag_protection_switched_off_is_pruned(self):
        calls = []

        def fake(method, path, body=None):
            calls.append((method, path))
            if method == "GET" and "/rulesets" in path:
                return [{"id": 5, "name": "tag protection", "source_type": "Repository"}]
            return []
        rs.gh = fake
        cfg = json.loads(json.dumps(CFG))
        cfg["repos"]["no-tags"] = {"profile": "baseline", "tag-protection": False}
        rs.apply_repo(cfg, "no-tags", rs.Run(False))
        self.assertIn(("DELETE", "repos/javanix-portal/no-tags/rulesets/5"), calls)


if __name__ == "__main__":
    unittest.main()
