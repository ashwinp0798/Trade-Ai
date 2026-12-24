"""Plugin structure and portability tests. No network. Run: python3 -m unittest discover -s tests -v

These check the files in this repository against the documented Claude Code plugin layout. They do NOT replace
`claude plugin validate .`, which is the authoritative check and is run separately (see README, Testing).
"""
import glob
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPECTED = ["india-scanner", "india-news", "india-options", "india-plan", "india-timemachine"]
RESERVED_PREFIXES = ("claude-", "anthropic-", "anthropics-", "cc-plugin-")
RESERVED_MARKETPLACES = {"claude-code-marketplace", "claude-code-plugins", "claude-plugins-official",
                         "anthropic-marketplace", "anthropic-plugins", "agent-skills", "anthropic-agent-skills"}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def jread(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return json.load(f)


def frontmatter(path):
    text = read(path)
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, "no frontmatter in %s" % path
    try:
        import yaml
        return yaml.safe_load(m.group(1)), text
    except ImportError:                      # PyYAML is optional: fall back to a tiny parser
        d = {}
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            d[k.strip()] = v.strip().strip('"')
        return d, text


class Manifests(unittest.TestCase):
    def test_plugin_json(self):
        p = jread(".claude-plugin", "plugin.json")
        self.assertEqual(p["name"], "india-trader-ai")
        self.assertRegex(p["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertFalse(p["name"].startswith(RESERVED_PREFIXES))
        self.assertTrue(p.get("version"))
        self.assertTrue(p.get("description"))
        self.assertTrue(p["author"]["name"])
        self.assertEqual(p["license"], "MIT")
        if "icon" in p:
            self.assertTrue(p["icon"].startswith("./"))
            self.assertTrue(os.path.isfile(os.path.join(ROOT, p["icon"])))

    def test_manifest_only_contains_plugin_json_and_marketplace(self):
        self.assertEqual(sorted(os.listdir(os.path.join(ROOT, ".claude-plugin"))),
                         ["marketplace.json", "plugin.json"])

    def test_marketplace_json(self):
        m = jread(".claude-plugin", "marketplace.json")
        self.assertEqual(m["name"], "india-trader-marketplace")
        self.assertRegex(m["name"], r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
        self.assertNotIn(m["name"], RESERVED_MARKETPLACES)
        self.assertTrue(m["owner"]["name"])
        names = [e["name"] for e in m["plugins"]]
        self.assertEqual(len(names), len(set(names)), "duplicate plugin names")
        p = jread(".claude-plugin", "plugin.json")
        for e in m["plugins"]:
            target = jread(e["source"], ".claude-plugin", "plugin.json")
            self.assertEqual(e["name"], target["name"])
            self.assertEqual(target["version"], p["version"])
            self.assertTrue(e["source"].startswith("./") or e["source"] == ".")
            self.assertNotIn("..", e["source"])
            self.assertTrue(os.path.isdir(os.path.normpath(os.path.join(ROOT, e["source"]))))
            self.assertNotIn("version", e, "version belongs in plugin.json only (plugin.json wins anyway)")

    def test_install_commands_in_readme(self):
        r = read(os.path.join(ROOT, "README.md"))
        self.assertIn("/plugin marketplace add ashwinp0798/Trade-Ai", r)
        self.assertIn("/plugin install india-trader-ai@india-trader-marketplace", r)


class Skills(unittest.TestCase):
    def test_exactly_the_five_skills(self):
        self.assertEqual(sorted(os.listdir(os.path.join(ROOT, "skills"))), sorted(EXPECTED))

    def test_each_skill_is_a_valid_skill(self):
        for n in EXPECTED:
            path = os.path.join(ROOT, "skills", n, "SKILL.md")
            self.assertTrue(os.path.isfile(path), path)
            fm, text = frontmatter(path)
            self.assertEqual(fm["name"], n)
            self.assertRegex(fm["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertTrue(fm["description"])
            self.assertLessEqual(len(fm["description"]), 1024)
            self.assertLess(text.count("\n"), 500)
            self.assertIn("Use ", fm["description"])

    def test_no_duplicate_skill_names(self):
        names = [frontmatter(f)[0]["name"] for f in glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md"))]
        self.assertEqual(len(names), len(set(names)))

    def test_referenced_scripts_exist(self):
        pat = re.compile(r"\$\{SKILL_DIR\}/(scripts/[A-Za-z0-9_./-]+\.py)")
        seen = 0
        for f in glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md")):
            for rel in pat.findall(read(f)):
                seen += 1
                self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(f), rel)), "%s references missing %s" % (f, rel))
        self.assertGreater(seen, 15)

    def test_no_claude_specific_path_variable(self):
        # Chat installs may not expose any Claude-specific path variable.
        for f in glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md")):
            self.assertNotIn("CLAUDE_SKILL_DIR", read(f))
            self.assertNotIn("CLAUDE_PLUGIN_ROOT", read(f))

    def test_documented_flags_exist_in_scripts(self):
        flag = re.compile(r"(?<![\w-])--[a-z][a-z-]+")
        for n in EXPECTED:
            text = read(os.path.join(ROOT, "skills", n, "SKILL.md"))
            script_dir = os.path.join(ROOT, "scripts", n)
            src = "".join(read(p) for p in glob.glob(os.path.join(script_dir, "*.py")))
            for block in re.findall(r"```bash\n(.*?)```", text, re.S):
                for fl in set(flag.findall(block)):
                    self.assertIn('"%s"' % fl, src, "%s documents %s which the script does not define" % (n, fl))

    def test_every_skill_carries_the_safety_text(self):
        for n in EXPECTED:
            t = read(os.path.join(ROOT, "skills", n, "SKILL.md"))
            for needle in ("Never invent a live price", "THEORETICAL", "Never claim to be a SEBI-registered",
                           "never places an order", "does NOT run by itself", "Risk disclosure"):
                self.assertIn(needle, t, "%s missing %r" % (n, needle))


class Portability(unittest.TestCase):
    """Static checks only: nothing here executes on Windows."""

    def pyfiles(self):
        return glob.glob(os.path.join(ROOT, "scripts", "**", "*.py"), recursive=True)

    def test_ascii_only_source(self):
        for f in self.pyfiles():
            with open(f, "rb") as fh:
                fh.read().decode("ascii")             # raises if any non-ASCII byte: safe for cp1252/cp437 consoles

    def test_text_open_has_encoding(self):
        for f in self.pyfiles():
            for i, line in enumerate(read(f).splitlines(), 1):
                if re.search(r"(?<![.\w])open\(", line) and "encoding=" not in line and '"rb"' not in line \
                        and '"wb"' not in line:
                    self.fail("%s:%d open() without encoding" % (f, i))

    def test_no_posix_only_apis(self):
        bad = ("fcntl", "os.fork", "os.getuid", "os.symlink", "signal.SIGALRM", "/tmp/", "os.chmod", "pwd.")
        for f in self.pyfiles():
            src = read(f)
            for b in bad:
                self.assertNotIn(b, src, "%s uses %s" % (f, b))

    def test_no_shell_invocation_and_no_third_party_imports(self):
        std_ok = {"argparse", "csv", "gzip", "io", "json", "math", "os", "random", "re", "sys", "time", "http",
                  "urllib", "datetime", "email", "xml", "inlib", "options", "scan", "plan", "timemachine", "news", "dataio", "option_replay", "pathlib"}
        for f in self.pyfiles():
            src = read(f)
            self.assertNotIn("subprocess", src)
            self.assertNotIn("os.system", src)
            for m in re.findall(r"^(?:from|import)\s+([A-Za-z_][\w]*)", src, re.M):
                self.assertIn(m, std_ok, "%s imports non-stdlib %s" % (f, m))

    def test_no_zoneinfo_dependency(self):
        # IST is a fixed +05:30 offset, so Windows needs no tzdata package
        for f in self.pyfiles():
            self.assertNotIn("zoneinfo", read(f))

    def test_paths_use_os_path_join_not_hardcoded_separators(self):
        for f in self.pyfiles():
            for i, line in enumerate(read(f).splitlines(), 1):
                if re.search(r'["\'][A-Za-z_.]+\\\\[A-Za-z_.]+["\']', line):
                    self.fail("%s:%d hard-coded backslash path" % (f, i))


if __name__ == "__main__":
    unittest.main()
