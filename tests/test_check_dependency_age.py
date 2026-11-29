"""Tests for the 72-hour rule check (scripts/check_dependency_age.py).

Run with `make test`. No network: registry answers are faked.
"""

import importlib.util
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_dependency_age.py"
spec = importlib.util.spec_from_file_location("check_dependency_age", SCRIPT)
age = importlib.util.module_from_spec(spec)
spec.loader.exec_module(age)

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def npm_lock(**packages):
    entries = {"": {"name": "app", "version": "1.0.0"}}
    for path, value in packages.items():
        entries[path.replace("__", "/")] = value
    return json.dumps({"lockfileVersion": 3, "packages": entries})


def registry(path, version):
    return {"version": version, "resolved": f"https://registry.npmjs.org/{path}/-/x-{version}.tgz"}


class DependencyAgeTest(unittest.TestCase):
    def test_finds_added_and_changed_npm_versions_only(self):
        old = npm_lock(node_modules__left=registry("left", "1.0.0"),
                       node_modules__kept=registry("kept", "2.0.0"))
        new = npm_lock(node_modules__left=registry("left", "1.1.0"),
                       node_modules__kept=registry("kept", "2.0.0"),
                       node_modules__new=registry("new", "0.1.0"))
        self.assertEqual(age.added(old, new, "package-lock.json"),
                         {("npm", "left", "1.1.0"), ("npm", "new", "0.1.0")})

    def test_skips_workspaces_git_and_local_packages(self):
        new = npm_lock(
            packages__web={"name": "web", "version": "1.0.0"},
            node_modules__web={"resolved": "packages/web", "link": True},
            node_modules__fromgit={"version": "1.0.0", "resolved": "git+https://github.com/a/b.git#abc"},
            node_modules__scoped={"version": "3.0.0", "resolved": "https://registry.npmjs.org/@s/x/-/x-3.0.0.tgz",
                                  "name": "@s/x"},
        )
        self.assertEqual(age.added("", new, "package-lock.json"),
                         {("npm", "@s/x", "3.0.0")})

    def test_nested_npm_paths_use_the_package_name(self):
        new = npm_lock(**{"node_modules__a__node_modules__@s__b": registry("@s/b", "1.0.0")})
        self.assertEqual(age.added("", new, "package-lock.json"), {("npm", "@s/b", "1.0.0")})

    def test_uv_lock_pypi_packages_only(self):
        old = '[[package]]\nname = "requests"\nversion = "2.32.0"\nsource = { registry = "https://pypi.org/simple" }\n'
        new = (old.replace("2.32.0", "2.33.0")
               + '\n[[package]]\nname = "app"\nversion = "0.1.0"\nsource = { editable = "." }\n')
        self.assertEqual(age.added(old, new, "uv.lock"), {("pypi", "requests", "2.33.0")})

    def fake_registry(self, hours_old):
        published = (NOW - timedelta(hours=hours_old)).isoformat().replace("+00:00", "Z")

        def fetch(url):
            if url.startswith("https://registry.npmjs.org/"):
                return {"time": {"1.0.0": published}}
            return {"urls": [{"upload_time_iso_8601": published}]}
        return fetch

    def test_old_enough_versions_pass(self):
        packages = {("npm", "left", "1.0.0"), ("pypi", "requests", "1.0.0")}
        self.assertEqual(age.check(packages, 72, NOW, self.fake_registry(73)), [])

    def test_too_new_versions_fail_with_their_age(self):
        [problem] = age.check({("npm", "left", "1.0.0")}, 72, NOW, self.fake_registry(5))
        self.assertIn("left@1.0.0", problem)
        self.assertIn("published 5 hours ago", problem)

    def test_a_version_that_cant_be_dated_fails(self):
        def broken(url):
            raise OSError("no network")
        [problem] = age.check({("npm", "left", "1.0.0")}, 72, NOW, broken)
        self.assertIn("publish time not found", problem)

    def test_scoped_npm_names_are_escaped(self):
        urls = []

        def fetch(url):
            urls.append(url)
            return {"time": {"1.0.0": "2020-01-01T00:00:00Z"}}
        age.check({("npm", "@s/x", "1.0.0")}, 72, NOW, fetch)
        self.assertEqual(urls, ["https://registry.npmjs.org/@s%2Fx"])


if __name__ == "__main__":
    unittest.main()
