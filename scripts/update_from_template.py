#!/usr/bin/env python3
"""Bring template changes into a project created from this template
(docs/development/updating-from-template.md, ADR-0006).

Reads `.template-version` (which template, and which version the project is
at), fetches the template as the Git remote `template`, and applies every
change between that version and the one you name, file by file, with a
three-way merge: a file the project changed keeps its changes, and where both
sides changed the same lines Git leaves conflict markers. Files the project
owns are never changed; their template changes are listed for you to read.
Nothing is committed: review the result, then commit it on a branch and open
a PR.

Usage: python3 scripts/update_from_template.py --to v1.1 [--dry-run]
  --to       template tag, branch or commit to update to
  --dry-run  only list what would change
Exit code 1 if something needs your attention (conflicts, skipped files).
Needs a clean working tree. Only Git and the standard library are used.
"""

import argparse
import fnmatch
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

VERSION_FILE = ".template-version"
REMOTE = "template"
TAGS = "refs/template-tags"  # the template's tags, kept apart from the project's own
# Files the project always owns: written for the project, or about the
# template itself. Template changes to them are listed, never applied.
PROJECT_OWNED = [
    VERSION_FILE,
    "README.md",
    "docs/architecture/*",
    "docs/decisions/README.md",
]


def git(*args: str, check: bool = True, stdin: str | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run(["git", *args], input=stdin, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed:\n{result.stderr.strip()}")
    return result


def read_version(path: Path) -> dict:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    for key in ("source", "version"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise SystemExit(f"{VERSION_FILE} needs a `{key}` line")
    data.setdefault("project_owned", [])
    return data


def write_version(path: Path, version: str) -> None:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r'(?m)^version\s*=\s*"[^"]*"', f'version = "{version}"', text, count=1)
    path.write_text(text, encoding="utf-8")


def owned(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in PROJECT_OWNED + patterns)


def fetch(source: str) -> None:
    remotes = git("remote").stdout.split()
    if REMOTE not in remotes:
        git("remote", "add", REMOTE, source)
    elif git("remote", "get-url", REMOTE).stdout.strip() != source:
        raise SystemExit(f"the `{REMOTE}` remote doesn't point at {source}; fix it with git remote set-url")
    git("fetch", "--quiet", "--no-tags", REMOTE,
        f"+refs/heads/*:refs/remotes/{REMOTE}/*", f"+refs/tags/*:{TAGS}/*")


def resolve(rev: str) -> tuple[str, str]:
    """(Git revision to use, name to record). A tag keeps its name; a branch or commit becomes a commit SHA."""
    tag = f"{TAGS}/{rev}"
    if git("rev-parse", "--verify", "--quiet", f"{tag}^{{commit}}", check=False).returncode == 0:
        return tag, rev
    for candidate in (f"refs/remotes/{REMOTE}/{rev}", rev):
        result = git("rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}", check=False)
        if result.returncode == 0:
            sha = result.stdout.strip()
            return sha, sha
    raise SystemExit(f"{rev} is not a tag, branch or commit of the template")


def changes(old: str, new: str) -> list[tuple[str, str]]:
    """(status, path) for every file that differs; renames count as a delete and an add."""
    out = git("diff", "--no-renames", "--name-status", old, new).stdout
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if line]


def blob(rev: str, path: str) -> bytes:
    return subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, check=True).stdout


def update(old: str, new: str, patterns: list[str], dry_run: bool) -> dict[str, list[str]]:
    report: dict[str, list[str]] = {key: [] for key in ("applied", "added", "deleted", "conflict", "yours", "skipped")}
    for status, path in changes(old, new):
        here = Path(path)
        if path == VERSION_FILE:
            continue  # the template's own record; this project's is updated below
        if owned(path, patterns):
            report["yours"].append(path)
        elif status == "A":
            if here.exists():
                report["skipped"].append(f"{path} (the template added it, but the project already has one)")
            else:
                report["added"].append(path)
                if not dry_run:
                    here.parent.mkdir(parents=True, exist_ok=True)
                    here.write_bytes(blob(new, path))
                    git("add", "--", path)
        elif status == "D":
            if not here.exists():
                continue
            if here.read_bytes() == blob(old, path):
                report["deleted"].append(path)
                if not dry_run:
                    git("rm", "--quiet", "--", path)
            else:
                report["skipped"].append(f"{path} (the template deleted it, but the project changed it)")
        elif not here.exists():
            report["skipped"].append(f"{path} (the template changed it, but the project removed it)")
        elif dry_run:
            report["applied"].append(path)
        else:
            patch = subprocess.run(["git", "diff", "--binary", "--full-index", old, new, "--", path],
                                   capture_output=True, check=True).stdout
            result = subprocess.run(["git", "apply", "--3way", "--whitespace=nowarn"], input=patch, capture_output=True)
            if result.returncode == 0:
                report["applied"].append(path)
            else:
                report["conflict"].append(path)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--to", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = Path(git("rev-parse", "--show-toplevel").stdout.strip())
    version_path = root / VERSION_FILE
    if not version_path.exists():
        raise SystemExit(f"no {VERSION_FILE}: add one first (see docs/development/updating-from-template.md)")
    if git("status", "--porcelain").stdout.strip() and not args.dry_run:
        raise SystemExit("the working tree has uncommitted changes: commit or stash them first")
    config = read_version(version_path)

    os.chdir(root)
    fetch(config["source"])
    old, _ = resolve(config["version"])
    new, new_name = resolve(args.to)
    report = update(old, new, config["project_owned"], args.dry_run)

    labels = {
        "applied": "Updated (three-way merge)",
        "added": "Added",
        "deleted": "Deleted",
        "conflict": "Conflicts to resolve: look for <<<<<<< in these files",
        "yours": f"Yours, not changed: read the template's change with git diff {old} {new} -- FILE",
        "skipped": "Skipped, decide by hand",
    }
    for key, label in labels.items():
        if report[key]:
            print(f"{label}:")
            for path in report[key]:
                print(f"  {path}")
    if not args.dry_run:
        write_version(version_path, new_name)
        git("add", "--", VERSION_FILE)
        print(f"{VERSION_FILE} now says {new_name}. Review with git diff --cached, then commit on a branch and open a PR.")
    return 1 if report["conflict"] or report["skipped"] else 0


if __name__ == "__main__":
    sys.exit(main())
