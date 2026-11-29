"""Checks the guided-setup decisions file (docs/setup/decisions.toml).

Run with `make test`. The setup skill and the later setup script both read
this file, so its shape must stay what they expect.
"""

import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECISIONS = ROOT / "docs" / "setup" / "decisions.toml"
MODES = {"light", "full"}


class SetupDecisionsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = tomllib.loads(DECISIONS.read_text(encoding="utf-8"))

    def test_schema_version(self):
        self.assertEqual(self.data.get("schema"), 1)

    def test_ids_are_unique(self):
        ids = [entry["id"] for kind in ("question", "setting") for entry in self.data[kind]]
        self.assertEqual(len(ids), len(set(ids)), ids)

    def test_questions_have_text_and_an_empty_answer(self):
        for question in self.data["question"]:
            self.assertTrue(question.get("ask"), question)
            self.assertTrue(question.get("used_for"), question)
            self.assertIn("answer", question)

    def test_settings_are_complete(self):
        for setting in self.data["setting"]:
            with self.subTest(setting=setting["id"]):
                for key in ("ask", "default", "modes", "applies", "answer"):
                    self.assertIn(key, setting)
                self.assertTrue(set(setting["modes"]) <= MODES, setting["modes"])
                self.assertIn("full", setting["modes"], "full mode asks every setting")

    def test_defaults_are_among_the_options(self):
        for setting in self.data["setting"]:
            options = setting.get("options")
            if not options:
                continue
            with self.subTest(setting=setting["id"]):
                default = setting["default"]
                chosen = default if setting.get("multiple") else [default]
                self.assertIsInstance(chosen, list)
                self.assertTrue(set(chosen) <= set(options), (chosen, options))

    def test_answers_are_all_empty_or_all_given(self):
        # Empty in the template; all filled once the setup PR has recorded them
        # (the skill writes the default for every setting the mode skipped).
        answers = [entry["answer"] for kind in ("question", "setting") for entry in self.data[kind]]
        empty = [answer in ("", []) for answer in answers]
        self.assertTrue(all(empty) or not any(empty), "some answers are missing: re-run the setup for them")

    def test_files_named_in_applies_exist(self):
        if any(entry["answer"] not in ("", []) for entry in self.data["setting"]):
            self.skipTest("after setup some of these files are removed on purpose")
        for setting in self.data["setting"]:
            for word in setting["applies"].replace("(", " ").replace(")", " ").replace(",", " ").split():
                word = word.rstrip(".;:")
                if "/" in word and not word.startswith("http") and "." in word.split("/")[-1]:
                    with self.subTest(setting=setting["id"], path=word):
                        self.assertTrue((ROOT / word.split("§")[0]).exists(), word)


if __name__ == "__main__":
    unittest.main()
