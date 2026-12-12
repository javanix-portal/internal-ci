#!/usr/bin/env python3
"""Applies the organization's repository settings (config/repo-settings.json) to existing repositories; idempotent. Needs `gh`
logged in as an owner of the organization (repository admin rights; `gh auth status`).

  repo-settings.py --all [-n]                 every repository of the organization (not archived)
  repo-settings.py <repo> [<repo>...] [-n]    the named repositories (profile from the config, else the default profile)
  repo-settings.py <repo> --profile app       the profile for this run (a new repository)
  repo-settings.py --org [-n]                 the organization-level settings that the API can change
  -n / --dry-run                              print what would be done, change nothing

What is applied to a repository: merge settings (squash only, the title of the pull request as the commit message, no body, delete
branch on merge, auto-merge, update branch), private vulnerability reporting, Dependabot alerts and security updates, secret scanning and
push protection, a read-only default token of Actions, the ruleset "main protection" on the default branch (pull request with a code
owner review, required checks of the profile, linear history, no force push or deletion; the organization owner bypasses) and the
ruleset "tag protection" on the release tags (only the owner and the release GitHub App, `release-app-id` of the config, may create, move or delete them).
Everything else is removed: rulesets of the repository that are not "main protection" / "tag protection" (a "tag protection" of a repository whose
config switches it off too) and the classic branch protections, which would be a second, conflicting set of rules (--keep-unmanaged skips this).
Organization-level rulesets are never touched. A dry run reads from GitHub (GET) and prints what it would change or delete.
A failure of one call is reported and does not stop the others; the exit code is 1 when any call failed.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "..", "config", "repo-settings.json")


class GhError(Exception):
    pass


def gh(method, path, body=None):
    cmd = ["gh", "api", "-X", method, path]
    if body is not None:
        cmd += ["--input", "-"]
    p = subprocess.run(cmd, input=json.dumps(body) if body is not None else None, capture_output=True, text=True)
    if p.returncode != 0:
        raise GhError(f"{method} {path}: {(p.stderr or p.stdout).strip()[:300]}")
    return json.loads(p.stdout) if p.stdout.strip() else None


def main_ruleset(cfg, checks):
    mp = cfg["main-protection"]
    return {
        "name": "main protection",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "bypass_actors": [{"actor_id": 1, "actor_type": "OrganizationAdmin", "bypass_mode": mp["bypass_mode"]}],
        "rules": [
            {"type": "deletion"},
            {"type": "non_fast_forward"},
            {"type": "required_linear_history"},
            {"type": "pull_request", "parameters": {
                "required_approving_review_count": mp["required_approving_review_count"],
                "dismiss_stale_reviews_on_push": mp["dismiss_stale_reviews_on_push"],
                "require_code_owner_review": mp["require_code_owner_review"],
                "require_last_push_approval": False,
                "required_review_thread_resolution": mp["required_review_thread_resolution"],
                "allowed_merge_methods": ["squash"],
            }},
            {"type": "required_status_checks", "parameters": {
                "strict_required_status_checks_policy": False,
                "required_status_checks": [{"context": c} for c in checks],
            }},
        ],
    }


def tag_ruleset(cfg, app_id):
    bypass = [{"actor_id": 1, "actor_type": "OrganizationAdmin", "bypass_mode": "always"},
              {"actor_id": int(app_id), "actor_type": "Integration", "bypass_mode": "always"}]
    return {
        "name": "tag protection",
        "target": "tag",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": cfg["tag-protection"]["patterns"], "exclude": []}},
        "bypass_actors": bypass,
        "rules": [{"type": "creation"}, {"type": "update"}, {"type": "deletion"}],
    }


def profile_of(cfg, repo, override=None):
    name = override or cfg["repos"].get(repo, {}).get("profile") or cfg["default-profile"]
    if name not in cfg["profiles"]:
        raise SystemExit(f"error: unknown profile '{name}' (known: {', '.join(cfg['profiles'])})")
    return name, cfg["profiles"][name]


class Run:
    def __init__(self, dry):
        self.dry = dry
        self.failed = 0

    def call(self, what, method, path, body=None):
        if self.dry:
            print(f"    would: {what}")
            return None
        try:
            r = gh(method, path, body)
            print(f"    done:  {what}")
            return r
        except GhError as e:
            self.failed += 1
            print(f"    FAILED: {what}: {e}", file=sys.stderr)
            return None


def upsert_ruleset(run, org, repo, body):
    existing = None
    try:
        for r in gh("GET", f"repos/{org}/{repo}/rulesets?includes_parents=false") or []:
            if r["name"] == body["name"]:
                existing = r["id"]
    except GhError as e:
        run.failed += 1
        print(f"    FAILED: list rulesets: {e}", file=sys.stderr)
        return
    if existing:
        run.call(f"update ruleset '{body['name']}'", "PUT", f"repos/{org}/{repo}/rulesets/{existing}", body)
    else:
        run.call(f"create ruleset '{body['name']}'", "POST", f"repos/{org}/{repo}/rulesets", body)


def prune(run, org, repo, keep_names, protected_too=True):
    """Deletes the repository's own rulesets that are not in keep_names and the classic branch protections (reads also in a dry run)."""
    base = f"repos/{org}/{repo}"
    try:
        rulesets = gh("GET", f"{base}/rulesets?includes_parents=false") or []
        branches = (gh("GET", f"{base}/branches?protected=true&per_page=100") or []) if protected_too else []
    except GhError as e:
        run.failed += 1
        print(f"    FAILED: list rulesets and protected branches: {e}", file=sys.stderr)
        return
    for r in rulesets:
        if r.get("source_type", "Repository") == "Repository" and r["name"] not in keep_names:
            run.call(f"DELETE ruleset '{r['name']}' (not managed)", "DELETE", f"{base}/rulesets/{r['id']}")
    for b in branches:
        # a branch is "protected" also because of a ruleset: delete only a classic protection that really exists
        try:
            gh("GET", f"{base}/branches/{b['name']}/protection")
        except GhError as e:
            if "not protected" in str(e).lower() or "404" in str(e):
                continue
            run.failed += 1
            print(f"    FAILED: read the classic protection of '{b['name']}': {e}", file=sys.stderr)
            continue
        run.call(f"DELETE classic branch protection of '{b['name']}'", "DELETE", f"{base}/branches/{b['name']}/protection")


def apply_repo(cfg, repo, run, profile=None, keep_unmanaged=False):
    org = cfg["org"]
    pname, checks = profile_of(cfg, repo, profile)
    own = cfg["repos"].get(repo, {})
    print(f"{org}/{repo}  (profile {pname})")
    base = f"repos/{org}/{repo}"

    run.call("merge settings, branch deletion, wiki/projects", "PATCH", base, cfg["repository"])
    sec = cfg["security"]
    if sec.get("private_vulnerability_reporting"):
        run.call("private vulnerability reporting", "PUT", f"{base}/private-vulnerability-reporting")
    if sec.get("dependabot_alerts"):
        run.call("Dependabot alerts", "PUT", f"{base}/vulnerability-alerts")
    if sec.get("dependabot_security_updates"):
        run.call("Dependabot security updates", "PUT", f"{base}/automated-security-fixes")
    sa = {}
    if sec.get("secret_scanning"):
        sa["secret_scanning"] = {"status": "enabled"}
    if sec.get("secret_scanning_push_protection"):
        sa["secret_scanning_push_protection"] = {"status": "enabled"}
    if sa:
        run.call("secret scanning and push protection", "PATCH", base, {"security_and_analysis": sa})
    run.call("Actions: read-only default token", "PUT", f"{base}/actions/permissions/workflow", cfg["actions"])

    keep = {"main protection"}
    upsert_ruleset(run, org, repo, main_ruleset(cfg, checks))
    if own.get("tag-protection", True):
        app_id = str(os.environ.get("RELEASE_APP_ID") or cfg.get("release-app-id") or "")
        if app_id.isdigit():
            keep.add("tag protection")
            upsert_ruleset(run, org, repo, tag_ruleset(cfg, app_id))
        else:
            keep.add("tag protection")  # an existing one stays: it is not ours to delete without the App id
            print("    skipped: ruleset 'tag protection' (set release-app-id in the config: without the release App as a bypass actor the release tags could not be made)")
    else:
        print("    skipped: ruleset 'tag protection' (switched off for this repository in the config; an existing one is deleted)")
    if not keep_unmanaged:
        prune(run, org, repo, keep)


def list_repos(org):
    names, page = [], 1
    while True:
        chunk = gh("GET", f"orgs/{org}/repos?per_page=100&page={page}&type=all") or []
        names += [r["name"] for r in chunk if not r.get("archived")]
        if len(chunk) < 100:
            return sorted(names)
        page += 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repos", nargs="*")
    p.add_argument("--all", action="store_true")
    p.add_argument("--org", action="store_true", help="organization-level settings")
    p.add_argument("--profile")
    p.add_argument("--keep-unmanaged", action="store_true", help="do not delete other rulesets and classic branch protections")
    p.add_argument("-n", "--dry-run", action="store_true")
    p.add_argument("--config", default=DEFAULT_CONFIG)
    a = p.parse_args()
    cfg = json.load(open(a.config))
    if not (a.repos or a.all or a.org):
        p.error("name repositories, or --all, or --org")
    run = Run(a.dry_run)
    if a.org:
        print(f"organization {cfg['org']}")
        run.call("organization defaults", "PATCH", f"orgs/{cfg['org']}", cfg["organization"])
        print("    by hand: Require two-factor authentication (Organization settings > Authentication security)")
    repos = list_repos(cfg["org"]) if a.all else a.repos
    for r in repos:
        apply_repo(cfg, r, run, a.profile, a.keep_unmanaged)
    if run.failed:
        print(f"{run.failed} call(s) failed", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
