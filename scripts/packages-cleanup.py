#!/usr/bin/env python3
"""One-time (or occasional) clean-up of the organization's container packages on GHCR: keeps the release versions, deletes the rest.

  packages-cleanup.py [package ...] [--delete]        no names: every container package of the organization

Kept: every version with a release tag (X.Y.Z, X.Y, X.Y.Z-rc.1, a prerelease) and every manifest that such a version refers to (the
attestations or platform images of an index: deleting those breaks the release image). Deleted: the other versions (`sha-<7>`, `edge`,
untagged leftovers). Without --delete it only prints the plan. A package without any release version is skipped (a mistake in the
patterns would otherwise delete everything). Needs `gh` with the scopes read:packages and delete:packages
(`gh auth refresh -s read:packages,delete:packages`).
Nothing is pushed any more from main or pull requests (app-ci.yml); this is for what was pushed before.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse

ORG = "javanix-portal"
RELEASE_TAG = re.compile(r"^\d+\.\d+(\.\d+)?(-[0-9A-Za-z.]+)?$")
INDEX_TYPES = ("application/vnd.oci.image.index.v1+json", "application/vnd.docker.distribution.manifest.list.v2+json")
ACCEPT = ", ".join(INDEX_TYPES + ("application/vnd.oci.image.manifest.v1+json", "application/vnd.docker.distribution.manifest.v2+json"))


def gh(method, path):
    p = subprocess.run(["gh", "api", "-X", method, path], capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(f"error: {method} {path}: {(p.stderr or p.stdout).strip()[:300]}")
    return json.loads(p.stdout) if p.stdout.strip() else None


def paged(path):
    out, page = [], 1
    while True:
        chunk = gh("GET", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}") or []
        out += chunk
        if len(chunk) < 100:
            return out
        page += 1


def curl_json(url, headers=(), user=None):
    """GET url with the system curl (the certificates of the OS; python.org's Python on macOS has none until `Install Certificates`).
    Secrets go through stdin (`curl -K -`), never into the arguments."""
    cfg = [f'url = "{url}"', "silent", "show-error", "fail"] + [f'header = "{h}"' for h in headers]
    if user:
        cfg.append(f'user = "{user}"')
    p = subprocess.run(["curl", "-K", "-"], input="\n".join(cfg) + "\n", capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(f"error: GET {url}: {p.stderr.strip()[:300]}")
    return json.loads(p.stdout)


def registry_token(package):
    user = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True).stdout.strip()
    tok = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    if not user or not tok:
        raise SystemExit("error: gh is not logged in (gh auth login)")
    return curl_json(f"https://ghcr.io/token?service=ghcr.io&scope=repository:{ORG}/{package}:pull", user=f"{user}:{tok}")["token"]


def children(package, digest, token):
    """The digests an index refers to (empty for an image manifest)."""
    body = curl_json(f"https://ghcr.io/v2/{ORG}/{package}/manifests/{digest}",
                     headers=(f"Authorization: Bearer {token}", f"Accept: {ACCEPT}"))
    return [m["digest"] for m in body.get("manifests", [])]


def plan(versions, children_of):
    """versions: [{'id', 'name' (digest), 'tags'}]. Returns (keep, delete) lists of versions."""
    release = [v for v in versions if any(is_release_tag(t) for t in v["tags"])]
    referenced = set()
    for v in release:
        referenced.update(children_of(v["name"]))
    keep = [v for v in versions if v in release or v["name"] in referenced]
    return keep, [v for v in versions if v not in keep]


def is_release_tag(tag):
    return bool(RELEASE_TAG.match(tag))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("packages", nargs="*")
    p.add_argument("--delete", action="store_true", help="really delete (default: only print the plan)")
    a = p.parse_args()
    names = a.packages or [x["name"] for x in paged(f"orgs/{ORG}/packages?package_type=container")]
    failed = 0
    for name in names:
        enc = urllib.parse.quote(name, safe="")
        versions = [{"id": v["id"], "name": v["name"], "tags": v["metadata"]["container"]["tags"]}
                    for v in paged(f"orgs/{ORG}/packages/container/{enc}/versions")]
        if not any(is_release_tag(t) for v in versions for t in v["tags"]):
            print(f"{name}: {len(versions)} versions, none with a release tag: skipped")
            continue
        token = registry_token(name)
        keep, drop = plan(versions, lambda d: children(name, d, token))
        print(f"{name}: {len(versions)} versions: keep {len(keep)}, delete {len(drop)}")
        for v in drop:
            print(f"    delete {v['name'][:19]} tags={','.join(v['tags']) or '-'}")
            if a.delete:
                try:
                    gh("DELETE", f"orgs/{ORG}/packages/container/{enc}/versions/{v['id']}")
                except SystemExit as e:
                    failed += 1
                    print(f"    FAILED: {e}", file=sys.stderr)
    if not a.delete:
        print("(plan only: add --delete to delete)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
