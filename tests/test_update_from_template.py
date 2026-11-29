"""Tests for the update path (scripts/update_from_template.py).

Run with `make test`. Each test builds a throwaway template repository with
two tags and a project created from the first one, then updates the project.
No network.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "update_from_template.py"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, capture_output=True, text=True, check=True).stdout


def write(root, files):
    for name, text in files.items():
        path = Path(root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


LINES = "".join(f"line {n}\n" for n in range(1, 11))


class UpdateFromTemplateTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.template = Path(self.dir, "template")
        self.project = Path(self.dir, "project")
        self.template.mkdir()
        git(self.template, "init", "-q", "-b", "main")
        write(self.template, {
            "AGENTS.md": "rules v1\n",
            "README.md": "template readme\n",
            "merged.txt": LINES,
            "conflict.txt": "same line\n",
            "gone.txt": "old\n",
            "kept-gone.txt": "old\n",
            "docs/architecture/ARCHITECTURE.md": "template architecture\n",
            ".template-version": 'source = "x"\nversion = "v0"\n',
        })
        git(self.template, "add", "-A")
        git(self.template, "commit", "-q", "-m", "v1")
        git(self.template, "tag", "v1")

        # The project: a copy of v1 with its own history, then its own changes
        shutil.copytree(self.template, self.project, ignore=shutil.ignore_patterns(".git"))
        git(self.project, "init", "-q", "-b", "main")
        write(self.project, {
            ".template-version": f'# Which template this project came from\nsource = "{self.template}"\nversion = "v1"\nproject_owned = ["custom/*"]\n',
            "README.md": "project readme\n",
            "merged.txt": LINES.replace("line 1\n", "line 1 (project)\n"),
            "conflict.txt": "project line\n",
            "kept-gone.txt": "changed by the project\n",
        })
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "project")
        git(self.project, "tag", "v1")  # the project's own tag with the same name

        # The template moves on
        write(self.template, {
            "AGENTS.md": "rules v2\n",
            "README.md": "template readme v2\n",
            "merged.txt": LINES.replace("line 10\n", "line 10 (template)\n"),
            "conflict.txt": "template line\n",
            "new.txt": "new file\n",
            "docs/architecture/ARCHITECTURE.md": "template architecture v2\n",
        })
        os.remove(self.template / "gone.txt")
        os.remove(self.template / "kept-gone.txt")
        git(self.template, "add", "-A")
        git(self.template, "commit", "-q", "-m", "v2")
        git(self.template, "tag", "v2")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def run_update(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.project, env=ENV,
                              capture_output=True, text=True, timeout=60)

    def read(self, name):
        return Path(self.project, name).read_text()

    def test_applies_template_changes_and_keeps_project_changes(self):
        result = self.run_update("--to", "v2")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)  # one conflict, one skip
        self.assertEqual(self.read("AGENTS.md"), "rules v2\n")
        self.assertIn("line 1 (project)", self.read("merged.txt"))
        self.assertIn("line 10 (template)", self.read("merged.txt"))
        self.assertEqual(self.read("new.txt"), "new file\n")
        self.assertFalse(Path(self.project, "gone.txt").exists())
        self.assertIn("<<<<<<<", self.read("conflict.txt"))
        self.assertIn("conflict.txt", result.stdout)

    def test_never_changes_files_the_project_owns(self):
        result = self.run_update("--to", "v2")
        self.assertEqual(self.read("README.md"), "project readme\n")
        self.assertEqual(self.read("docs/architecture/ARCHITECTURE.md"), "template architecture\n")
        self.assertIn("README.md", result.stdout)
        self.assertIn("Yours, not changed", result.stdout)

    def test_a_file_the_project_changed_is_not_deleted(self):
        result = self.run_update("--to", "v2")
        self.assertEqual(self.read("kept-gone.txt"), "changed by the project\n")
        self.assertIn("kept-gone.txt (the template deleted it, but the project changed it)", result.stdout)

    def test_records_the_new_version_and_commits_nothing(self):
        self.run_update("--to", "v2")
        version = self.read(".template-version")
        self.assertIn('version = "v2"', version)
        self.assertIn("# Which template this project came from", version)
        self.assertIn('project_owned = ["custom/*"]', version)
        self.assertEqual(git(self.project, "rev-list", "--count", "HEAD").strip(), "1")

    def test_template_tags_dont_touch_the_project_tags(self):
        project_v1 = git(self.project, "rev-parse", "v1").strip()
        self.run_update("--to", "v2")
        self.assertEqual(git(self.project, "rev-parse", "v1").strip(), project_v1)
        self.assertEqual(git(self.project, "tag").split(), ["v1"])

    def test_dry_run_changes_nothing(self):
        result = self.run_update("--to", "v2", "--dry-run")
        self.assertEqual(git(self.project, "status", "--porcelain"), "")
        self.assertIn("AGENTS.md", result.stdout)
        self.assertIn("new.txt", result.stdout)

    def test_refuses_a_dirty_working_tree(self):
        write(self.project, {"AGENTS.md": "uncommitted\n"})
        result = self.run_update("--to", "v2")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("uncommitted changes", result.stderr)
        self.assertEqual(self.read("AGENTS.md"), "uncommitted\n")

    def test_a_branch_is_recorded_as_its_commit(self):
        self.run_update("--to", "main")
        sha = git(self.template, "rev-parse", "main").strip()
        self.assertIn(f'version = "{sha}"', self.read(".template-version"))

    def test_unknown_version_fails(self):
        result = self.run_update("--to", "v9")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("v9 is not a tag, branch or commit", result.stderr)


if __name__ == "__main__":
    unittest.main()
