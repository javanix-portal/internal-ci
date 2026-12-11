#!/usr/bin/env python3
"""The release of a portal repository: one definition of "what a release changes" (stdlib only).

  release.py prepare --component C (--bump patch|minor|major | --version X.Y.Z) [--config F] [--date YYYY-MM-DD]
      Edits the working tree for the next release of component C: the changelog heading `## [Unreleased]` becomes
      `## [X.Y.Z] (date)` (a fresh empty Unreleased is put above it), the version is written into the `version-files`
      and into the `readme-examples`. Prints the new version. An empty or missing Unreleased still releases: the entry then
      says "No changes were recorded for this release." (a warning goes to stderr).
  release.py pending [--config F]
      Prints `component version tag` for every component whose newest changelog version is newer than its latest tag
      (the release commit has been merged and the tag is not made yet). Used by the workflow that makes the tags.
  release.py current --component C [--config F]
      Prints the current version of C (the highest of its latest tag and the first version file).

The config (default .github/release.json):
  {"components": {"web": {"tag-prefix": "web-v", "changelog": "web/CHANGELOG.md",
                          "version-files": [{"file": "charts/x/Chart.yaml", "prefix": "version: "}],
                          "readme-examples": [{"file": "README.md", "prefix": "com.javanix.portal:web:"}]}}}
`prefix` is the literal text before the version on the line. A prefix that is not in its file is an error. Without a tag and
without a version file the current version is 0.0.0.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys

SEMVER = r"[0-9]+\.[0-9]+\.[0-9]+"


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def parse(v):
    return tuple(int(x) for x in v.split("."))


def load(path, component=None):
    try:
        cfg = json.load(open(path))["components"]
    except (OSError, ValueError, KeyError) as e:
        die(f"cannot read {path}: {e}")
    if component is None:
        return cfg
    if component not in cfg:
        die(f"unknown component '{component}' (known: {', '.join(cfg)})")
    return cfg[component]


def latest_tag_version(prefix):
    out = subprocess.run(["git", "tag", "-l", f"{prefix}*"], capture_output=True, text=True, check=True).stdout
    found = [m.group(1) for t in out.split() if (m := re.fullmatch(re.escape(prefix) + f"({SEMVER})", t))]
    return max(found, key=parse) if found else None


def file_version(entry):
    try:
        text = open(entry["file"]).read()
    except OSError as e:
        die(f"cannot read {entry['file']}: {e}")
    m = re.search(re.escape(entry["prefix"]) + f"({SEMVER})", text)
    if not m:
        die(f"'{entry['prefix']}' does not occur in {entry['file']}")
    return m.group(1)


def current(comp):
    versions = []
    tag = latest_tag_version(comp["tag-prefix"])
    if tag:
        versions.append(tag)
    if comp.get("version-files"):
        versions.append(file_version(comp["version-files"][0]))
    return max(versions, key=parse) if versions else "0.0.0"


def bump(version, kind):
    ma, mi, pa = parse(version)
    return {"major": f"{ma + 1}.0.0", "minor": f"{ma}.{mi + 1}.0", "patch": f"{ma}.{mi}.{pa + 1}"}[kind]


def write_version(entry, version):
    text = open(entry["file"]).read()
    new, n = re.subn("(" + re.escape(entry["prefix"]) + ")" + SEMVER, lambda m: m.group(1) + version, text)
    if n == 0:
        die(f"'{entry['prefix']}' does not occur in {entry['file']}")
    open(entry["file"], "w").write(new)


EMPTY_NOTE = "- No changes were recorded for this release."


def release_changelog(path, version, date):
    """`## [Unreleased]` becomes the entry of the version; an empty or missing section still releases, with a note saying so."""
    try:
        lines = open(path).read().split("\n")
    except OSError as e:
        die(f"cannot read {path}: {e}")
    start = next((i for i, l in enumerate(lines) if re.match(r"^##\s+\[?Unreleased\]?\s*$", l, re.I)), None)
    if start is None:
        # no Unreleased heading: the entry goes above the newest version (or at the end of a changelog without entries)
        start = next((i for i, l in enumerate(lines) if l.startswith("## ")), len(lines))
        lines[start:start] = ["## [Unreleased]", ""]
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    body = [l for l in lines[start + 1:end] if l.strip() and not l.startswith("#")]
    heading = ["## [Unreleased]", "", f"## [{version}] ({date})"]
    if not body:
        heading += ["", EMPTY_NOTE]
        print(f"warning: no notes under Unreleased in {path}: the entry says so", file=sys.stderr)
    lines[start:start + 1] = heading
    text = "\n".join(lines)
    if not text.endswith("\n"):
        text += "\n"
    open(path, "w").write(text)


def top_changelog_version(path):
    try:
        for l in open(path):
            m = re.match(rf"^##\s+\[?({SEMVER})\]?(\s|$)", l)
            if m:
                return m.group(1)
    except OSError:
        pass
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["prepare", "pending", "current"])
    p.add_argument("--config", default=".github/release.json")
    p.add_argument("--component")
    p.add_argument("--bump", choices=["patch", "minor", "major"])
    p.add_argument("--version")
    p.add_argument("--date", default=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"))
    a = p.parse_args()

    if a.cmd == "pending":
        for name, comp in load(a.config).items():
            top = top_changelog_version(comp["changelog"])
            if top is None:
                continue
            if parse(top) > parse(current(comp)):
                print(name, top, comp["tag-prefix"] + top)
        return

    if not a.component:
        die("--component is required")
    comp = load(a.config, a.component)
    cur = current(comp)
    if a.cmd == "current":
        print(cur)
        return

    if bool(a.bump) == bool(a.version):
        die("give exactly one of --bump and --version")
    nxt = a.version or bump(cur, a.bump)
    if not re.fullmatch(SEMVER, nxt):
        die(f"'{nxt}' is not X.Y.Z")
    if parse(nxt) <= parse(cur):
        die(f"{nxt} is not newer than the current version {cur}")
    release_changelog(comp["changelog"], nxt, a.date)
    for entry in comp.get("version-files", []) + comp.get("readme-examples", []):
        write_version(entry, nxt)
    print(nxt)


if __name__ == "__main__":
    main()
