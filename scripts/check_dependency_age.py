#!/usr/bin/env python3
"""Fail when a change adds a dependency version published less than 72 hours
ago: the supply-chain policy's 72-hour rule (docs/security/supply-chain.md).

It compares the lockfiles in the working tree with the same files on a base
Git revision, and looks up when each added or changed version was published:
npm's registry for package-lock.json, PyPI for uv.lock. Packages that don't
come from those registries (workspaces, Git, local paths) are skipped.

Usage: python3 scripts/check_dependency_age.py [--base REV] [--hours N]
  --base   Git revision to compare with (default: origin/main)
  --hours  minimum age in hours (default: 72)
Exit code 1 if a version is too new or its publish time can't be found.
Only the standard library is used, and nothing is installed.
"""

import argparse
import json
import subprocess
import sys
import tomllib
import urllib.parse
import urllib.request
from datetime import datetime, timezone

LOCKFILES = ("package-lock.json", "uv.lock")
NPM_REGISTRY = "https://registry.npmjs.org/"
PYPI_REGISTRY = "https://pypi.org/simple"
TIMEOUT = 30


def npm_packages(text: str) -> set[tuple[str, str, str]]:
    """(ecosystem, name, version) for every registry package in a package-lock.json (v2 or v3)."""
    if not text:
        return set()
    found = set()
    for path, entry in json.loads(text).get("packages", {}).items():
        if "node_modules/" not in path or entry.get("link") or "version" not in entry:
            continue  # the root project, workspaces and links to them
        resolved = entry.get("resolved", "")
        if resolved and not resolved.startswith(NPM_REGISTRY):
            continue  # Git, a tarball URL or a local path
        name = entry.get("name") or path.rsplit("node_modules/", 1)[-1]
        found.add(("npm", name, entry["version"]))
    return found


def uv_packages(text: str) -> set[tuple[str, str, str]]:
    """(ecosystem, name, version) for every PyPI package in a uv.lock."""
    if not text:
        return set()
    found = set()
    for package in tomllib.loads(text).get("package", []):
        source = package.get("source", {})
        if source.get("registry", "").rstrip("/") == PYPI_REGISTRY and "version" in package:
            found.add(("pypi", package["name"], package["version"]))
    return found


PARSERS = {"package-lock.json": npm_packages, "uv.lock": uv_packages}


def added(old: str, new: str, lockfile: str) -> set[tuple[str, str, str]]:
    """Versions in the new lockfile that the old one didn't have."""
    parse = PARSERS[lockfile]
    return parse(new) - parse(old)


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 - fixed https hosts
        return json.load(response)


def published(ecosystem: str, name: str, version: str, fetch=fetch_json) -> datetime:
    """When this version was published, from its registry."""
    if ecosystem == "npm":
        times = fetch(NPM_REGISTRY + urllib.parse.quote(name, safe="@")).get("time", {})
        return datetime.fromisoformat(times[version].replace("Z", "+00:00"))
    files = fetch(f"https://pypi.org/pypi/{urllib.parse.quote(name)}/{urllib.parse.quote(version)}/json").get("urls", [])
    return min(datetime.fromisoformat(f["upload_time_iso_8601"].replace("Z", "+00:00")) for f in files)


def check(packages, hours: float, now: datetime, fetch=fetch_json) -> list[str]:
    """One problem per version that is too new or can't be dated."""
    problems = []
    for ecosystem, name, version in sorted(packages):
        try:
            age = (now - published(ecosystem, name, version, fetch)).total_seconds() / 3600
        except Exception as error:  # noqa: BLE001 - any failure means "not shown to be old enough"
            problems.append(f"{ecosystem} {name}@{version}: publish time not found ({error.__class__.__name__})")
            continue
        if age < hours:
            problems.append(f"{ecosystem} {name}@{version}: published {age:.0f} hours ago (needs {hours:g})")
    return problems


def git_show(rev: str, path: str) -> str:
    result = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--hours", type=float, default=72)
    args = parser.parse_args()

    packages = set()
    for lockfile in LOCKFILES:
        try:
            with open(lockfile, encoding="utf-8") as current:
                new = current.read()
        except FileNotFoundError:
            continue
        packages |= added(git_show(args.base, lockfile), new, lockfile)

    problems = check(packages, args.hours, datetime.now(timezone.utc))
    for problem in problems:
        print(problem)
    print(f"Checked {len(packages)} added or changed versions: {len(problems)} problems.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
