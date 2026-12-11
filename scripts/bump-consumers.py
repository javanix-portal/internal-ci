#!/usr/bin/env python3
"""After a release of a shared component, opens a pull request in every repository that uses it (config/consumers.json).

  bump-consumers.py <component> <version> [-n] [--config F]

Components: identity, web, testkit (Gradle version catalog), portal-lib (a Helm chart dependency, `helm dependency update` rewrites
Chart.lock), widgets (the npm package, `npm install --package-lock-only` rewrites package-lock.json). A pull request `deps/<component>-<version>`
changes only what the bump needs; the consumer's own CI checks it and the owner merges. A repository that is on this version or a newer one,
or that has the branch already, is skipped (running it twice is harmless). A failure in one repository opens an issue there and does not
stop the others; the exit code is 1 when any failed. A prerelease version is ignored; a component without consumers is not an error.
Environment: GH_TOKEN (the token of the release GitHub App, it can write to every repository), NODE_AUTH_TOKEN (widgets only: the
GITHUB_TOKEN of the ui-widgets workflow, which may read its own package). Needs git, gh, helm and npm in the job. -n prints the plan only.
Unit tests: scripts/ci/bump_consumers_test.py. The list of consumers is kept up to date by scripts/consumers-audit.py.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "..", "config", "consumers.json")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def parse(v):
    return tuple(int(x) for x in v.split("."))


def edit_catalog(text, key, version):
    """A Gradle version catalog line `key = "x.y.z"`. Returns (new text, old version) or (text, None)."""
    m = re.search(rf'(?m)^({re.escape(key)}\s*=\s*")([^"]+)(")', text)
    if not m:
        return text, None
    return text[:m.start(2)] + version + text[m.end(2):], m.group(2)


def edit_chart(text, chart, version):
    """The `version:` line right after `- name: <chart>` in a Chart.yaml dependency."""
    m = re.search(rf'(?m)^(\s*-\s*name:\s*{re.escape(chart)}\s*\n\s*version:\s*)([^\s#]+)', text)
    if not m:
        return text, None
    return text[:m.start(2)] + version + text[m.end(2):], m.group(2)


def edit_package_json(text, package, version):
    m = re.search(rf'("{re.escape(package)}"\s*:\s*")([^"]+)(")', text)
    if not m:
        return text, None
    return text[:m.start(2)] + version + text[m.end(2):], m.group(2)


def is_newer(new, old):
    """True when `new` should replace `old` (old can be a range like ^1.2.3: the plain number is compared)."""
    old = old.lstrip("^~>=v ")
    return not SEMVER.match(old) or parse(new) > parse(old)


def plan(cfg, component, version):
    comp = cfg["components"].get(component)
    if comp is None or not comp["consumers"]:
        return []
    return [(c["repo"], c.get("file") or c.get("dir")) for c in comp["consumers"]]


def run(cmd, cwd=None, env=None):
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])}: {(p.stderr or p.stdout).strip()[-600:]}")
    return p.stdout


def bump_one(org, comp, component, version, consumer, workdir):
    repo = consumer["repo"]
    branch = f"deps/{component}-{version}"
    path = os.path.join(workdir, repo)
    run(["gh", "repo", "clone", f"{org}/{repo}", path, "--", "--depth", "1", "--quiet"])
    if run(["git", "ls-remote", "--heads", "origin", branch], cwd=path).strip():
        return f"{repo}: the branch {branch} exists already"
    kind = comp["kind"]
    if kind == "catalog":
        target = os.path.join(path, consumer["file"])
        new, old = edit_catalog(open(target).read(), comp["key"], version)
    elif kind == "helm":
        target = os.path.join(path, consumer["dir"], "Chart.yaml")
        new, old = edit_chart(open(target).read(), comp["chart"], version)
    else:
        target = os.path.join(path, consumer["dir"], "package.json")
        new, old = edit_package_json(open(target).read(), comp["package"], version)
    if old is None:
        raise RuntimeError(f"{target} has no entry for {component}: fix config/consumers.json")
    if not is_newer(version, old):
        return f"{repo}: on {old} already"
    open(target, "w").write(new)
    if kind == "helm":
        run(["helm", "dependency", "update", os.path.join(path, consumer["dir"])])
    elif kind == "npm":
        run(["npm", "install", "--package-lock-only", "--save-exact", "--ignore-scripts", "--no-audit", "--no-fund", f"{comp['package']}@{version}"],
            cwd=os.path.join(path, consumer["dir"]))
    run(["git", "config", "user.name", "github-actions[bot]"], cwd=path)
    run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], cwd=path)
    run(["git", "checkout", "-q", "-b", branch], cwd=path)
    run(["git", "add", "-A"], cwd=path)
    title = f"build(deps): {component} {version}"
    run(["git", "commit", "-q", "-m", title], cwd=path)
    run(["git", "push", "-q", "origin", branch], cwd=path)
    body = (f"Bumps `{component}` from {old} to {version}: the release of `{comp['producer']}` opened this pull request "
            f"(internal-ci/docs/dependencies.md). Review the changelog of the release, let the checks run, merge.")
    run(["gh", "pr", "create", "--repo", f"{org}/{repo}", "--base", "main", "--head", branch, "--title", title, "--body", body])
    return f"{repo}: pull request opened ({old} -> {version})"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("component")
    p.add_argument("version")
    p.add_argument("-n", "--dry-run", action="store_true")
    p.add_argument("--config", default=DEFAULT_CONFIG)
    a = p.parse_args()
    if not SEMVER.match(a.version):
        print(f"{a.version} is not X.Y.Z (a prerelease): nothing to do")
        return
    cfg = json.load(open(a.config))
    targets = plan(cfg, a.component, a.version)
    if not targets:
        print(f"{a.component}: no consumers in the config: nothing to do")
        return
    if a.dry_run:
        for repo, where in targets:
            print(f"would bump {a.component} to {a.version} in {repo} ({where})")
        return
    comp, org, failed = cfg["components"][a.component], cfg["org"], 0
    run(["gh", "auth", "setup-git"])
    with tempfile.TemporaryDirectory() as workdir:
        for consumer in comp["consumers"]:
            try:
                print(bump_one(org, comp, a.component, a.version, consumer, workdir))
            except Exception as e:  # one repository must not stop the others
                failed += 1
                print(f"{consumer['repo']}: FAILED: {e}", file=sys.stderr)
                try:
                    run(["gh", "issue", "create", "--repo", f"{org}/{consumer['repo']}",
                         "--title", f"Bump {a.component} to {a.version} failed",
                         "--body", f"The release workflow of `{comp['producer']}` could not open the pull request:\n\n```\n{e}\n```\n\nBump it by hand and check `internal-ci/config/consumers.json`."])
                except Exception as e2:
                    print(f"{consumer['repo']}: could not open an issue either: {e2}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
