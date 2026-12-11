#!/usr/bin/env python3
"""Checks that config/consumers.json lists every repository that uses a shared component, and nothing else.

  consumers-audit.py [--issue <owner/repo>]

Looks into every repository of the organization (not archived) for: a Gradle version catalog that uses com.javanix.portal:identity, :web or
:testkit, a Chart.yaml that depends on portal-lib, a package.json that depends on @javanix-portal/widgets. What it finds is compared with the
config: a user that is missing there would never get the pull requests of the release workflow (scripts/bump-consumers.py), an entry that
is not found any more is stale. Prints the differences; exit code 1 when there are any. With --issue it keeps one issue
"consumers.json is out of date" open in that repository while there are differences (updated on every run) and closes it when there are none.
Needs `gh` with read access to the repositories (the release GitHub App token in the workflow).
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "..", "config", "consumers.json")
SKIP_DIRS = ("node_modules/", "build/", "dist/", ".git/", "docs/", "target/")
ISSUE_TITLE = "consumers.json is out of date"


def gh(path, *args):
    p = subprocess.run(["gh", "api", path, *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"gh api {path}: {(p.stderr or p.stdout).strip()[:300]}")
    return p.stdout


def list_repos(org):
    out, page = [], 1
    while True:
        chunk = json.loads(gh(f"orgs/{org}/repos?per_page=100&page={page}&type=all"))
        out += [r["name"] for r in chunk if not r.get("archived")]
        if len(chunk) < 100:
            return sorted(out)
        page += 1


def candidate_files(paths):
    names = ("libs.versions.toml", "Chart.yaml", "package.json")
    return [p for p in paths if os.path.basename(p) in names and not any(p.startswith(d) or f"/{d}" in p for d in SKIP_DIRS)]


def detect(repo, files):
    """files: {path: text}. Returns a set of (component, repo, file or dir)."""
    found = set()
    for path, text in files.items():
        base, d = os.path.basename(path), os.path.dirname(path)
        if base == "libs.versions.toml":
            for comp in ("identity", "web", "testkit"):
                if re.search(rf"com\.javanix\.portal:{comp}\b", text):
                    found.add((comp, repo, path))
        elif base == "Chart.yaml":
            if re.search(r"(?m)^dependencies:", text) and re.search(r"(?m)^\s*-\s*name:\s*portal-lib\s*$", text):
                found.add(("portal-lib", repo, d))
        elif base == "package.json":
            try:
                pj = json.loads(text)
            except ValueError:
                continue
            deps = {**pj.get("dependencies", {}), **pj.get("devDependencies", {})}
            if "@javanix-portal/widgets" in deps and pj.get("name") != "@javanix-portal/widgets":
                found.add(("widgets", repo, d))
    return found


def expected(cfg):
    return {(name, c["repo"], x.get("file") or x.get("dir")) for name, comp in cfg["components"].items() for x in comp["consumers"] for c in [x]}


def compare(found, listed):
    return sorted(found - listed), sorted(listed - found)


def report(missing, stale):
    lines = []
    for comp, repo, where in missing:
        lines.append(f"- MISSING: `{repo}` uses `{comp}` ({where}) but is not in `config/consumers.json`: it would not get the update pull requests")
    for comp, repo, where in stale:
        lines.append(f"- STALE: `{repo}` is listed for `{comp}` ({where}) but does not use it (any more): remove it or fix the path")
    return "\n".join(lines)


def scan(org):
    found = set()
    for repo in list_repos(org):
        try:
            tree = json.loads(gh(f"repos/{org}/{repo}/git/trees/HEAD?recursive=1"))
        except RuntimeError:
            continue  # an empty repository
        files = {}
        for path in candidate_files([t["path"] for t in tree.get("tree", []) if t["type"] == "blob"]):
            blob = json.loads(gh(f"repos/{org}/{repo}/contents/{path}"))
            files[path] = base64.b64decode(blob["content"]).decode("utf-8", "replace")
        found |= detect(repo, files)
    return found


def update_issue(repo, text):
    existing = subprocess.run(["gh", "issue", "list", "--repo", repo, "--state", "open", "--search", f'"{ISSUE_TITLE}" in:title', "--json", "number", "--jq", ".[0].number // empty"],
                              capture_output=True, text=True).stdout.strip()
    if text and existing:
        subprocess.run(["gh", "issue", "edit", existing, "--repo", repo, "--body", text], check=True)
    elif text:
        subprocess.run(["gh", "issue", "create", "--repo", repo, "--title", ISSUE_TITLE, "--body", text], check=True)
    elif existing:
        subprocess.run(["gh", "issue", "close", existing, "--repo", repo, "--comment", "In sync again."], check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--issue")
    p.add_argument("--config", default=DEFAULT_CONFIG)
    a = p.parse_args()
    cfg = json.load(open(a.config))
    missing, stale = compare(scan(cfg["org"]), expected(cfg))
    text = report(missing, stale)
    if text:
        text = "The weekly audit found differences between the repositories and `config/consumers.json` (docs/dependencies.md):\n\n" + text
        print(text, file=sys.stderr)
    else:
        print("config/consumers.json matches the repositories")
    if a.issue:
        update_issue(a.issue, text)
    sys.exit(1 if text else 0)


if __name__ == "__main__":
    main()
