"""Tests of the library validator: the real repository passes, broken copies fail."""
import importlib.util
import os
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("validate", os.path.join(ROOT, "scripts", "validate.py"))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class ValidateRepoTest(unittest.TestCase):
    def test_repository_passes(self):
        names, errors, _ = v.run(ROOT)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(names), 12)

    def test_frontmatter_is_real_yaml(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        for n in v.skill_dirs(os.path.join(ROOT, "skills")):
            with open(os.path.join(ROOT, "skills", n, "SKILL.md"), encoding="utf-8") as f:
                text = f.read()
            data = yaml.safe_load(text.split("---\n")[1])
            mine, _ = v.parse_frontmatter(text)
            self.assertEqual(data["name"], n)
            self.assertEqual(data["description"], mine["description"])
            self.assertLessEqual(len(data["description"]), 1024)


class ValidateBrokenCopyTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.root = os.path.join(self.dir, "repo")
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        self.skill = os.path.join(self.root, "skills", "llms-txt", "SKILL.md")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def edit(self, old, new, path=None):
        path = path or self.skill
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn(old, text)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new, 1))

    def errors(self):
        return v.run(self.root)[1]

    def test_name_must_match_folder(self):
        self.edit("name: llms-txt", "name: llms-file")
        self.assertTrue(any("must equal the folder name" in e for e in self.errors()))

    def test_bad_name_and_long_description(self):
        self.edit("name: llms-txt", "name: LLMS_txt")
        self.edit("description: Write", "description: " + "x" * 1100 + " Write")
        errs = " ".join(self.errors())
        self.assertIn("kebab-case", errs)
        self.assertIn("max 1024", errs)

    def test_missing_utm(self):
        self.edit("utm_campaign=llms-txt ;", "utm_campaign=other ;")
        self.assertTrue(any("UTM" in e for e in self.errors()))

    def test_secret_email_and_dash(self):
        key = "sk" + "_live_" + "A" * 20
        mail = "someone" + "@" + "shop.fr"
        self.edit("## Steps", f"## Steps\n\n{key} {mail} a — b\n")
        errs = " ".join(self.errors())
        self.assertIn("Stripe-style key", errs)
        self.assertIn("e-mail address", errs)
        self.assertIn("em dash", errs)

    def test_network_import_in_script(self):
        p = os.path.join(self.root, "skills", "llms-txt", "scripts", "check_llms_txt.py")
        with open(p, "a", encoding="utf-8") as f:
            f.write("\nimport urllib.request\n")
        self.assertTrue(any("must stay offline" in e for e in self.errors()))

    def test_unlisted_script_and_readme(self):
        with open(os.path.join(self.root, "skills", "llms-txt", "scripts", "extra.py"), "w") as f:
            f.write("print(1)\n")
        os.makedirs(os.path.join(self.root, "skills", "new-skill"))
        errs = " ".join(self.errors())
        self.assertIn("extra.py is not mentioned", errs)
        self.assertIn("new-skill: SKILL.md missing", errs)
        self.assertIn("'new-skill' is not listed", errs)

    def test_unknown_storapulse_path_and_hype(self):
        readme = os.path.join(self.root, "README.md")
        url = "https://" + "storapulse.com/pricing?utm_source=github"
        self.edit("## Install", f"Unlock {url}\n\n## Install", readme)
        errs = " ".join(self.errors())
        self.assertIn("unknown storapulse.com path /pricing", errs)
        self.assertIn("hype word 'unlock'", errs)

    def test_skill_count_in_manifest(self):
        path = os.path.join(self.root, ".claude-plugin", "marketplace.json")
        n = len(v.skill_dirs(os.path.join(self.root, "skills")))
        self.edit(f"{n} skills for", f"{n + 1} skills for", path)
        self.assertTrue(any(f"says {n + 1} skills, the library has {n}" in e for e in self.errors()))


if __name__ == "__main__":
    unittest.main()
