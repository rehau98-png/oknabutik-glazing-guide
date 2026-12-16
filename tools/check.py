"""Проверки без сети. Из корня справочника запустите python3 tools/check.py."""
from datetime import date
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ("house", "balcony", "loggia")


def unique_pairs(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Повтор ключа JSON")
    return obj


def read(file):
    return (ROOT / file).read_text(encoding="utf-8")


def run(script, *args, text=""):
    return subprocess.run([sys.executable, "-B", str(ROOT / "tools" / script), *args],
                          input=text, capture_output=True, encoding="utf-8", timeout=10)


class ProjectChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads(read("data/catalog.json"), object_pairs_hook=unique_pairs)
        cls.topics = cls.catalog["topics"]

    def local(self, parent, link):
        self.assertFalse(link.startswith(("/", "#", "~")))
        self.assertNotIn("?", link)
        self.assertNotIn("#", link)
        target = (parent / link).resolve()
        self.assertIn(ROOT, target.parents, link)
        self.assertTrue(target.is_file(), link)
        self.assertIn(target.relative_to(ROOT).as_posix(), self.files())
        return target

    @staticmethod
    def files():
        return {x.relative_to(ROOT).as_posix() for x in ROOT.rglob("*")
                if x.is_file() and ".git" not in x.parts and "__pycache__" not in x.parts}

    def remote(self, link):
        u = urlsplit(link)
        self.assertEqual((u.scheme, u.netloc), ("https", "oknabutik.ru"))
        self.assertFalse(u.query or u.fragment or ".." in u.path)
        self.assertRegex(u.path, "^/[a-z0-9/-]*$")

    def test_public_contents(self):
        for rel in self.files():
            with self.subTest(file=rel):
                self.assertRegex(rel, r"^(?:README\.md|\.gitignore|(?:examples|templates|guides)/[a-z-]+\.md|tools/(?:brief|check|find)\.py|data/(?:catalog\.json|README\.md))$")
                self.assertFalse((ROOT / rel).is_symlink())
                data = read(rel)
                self.assertTrue(data.strip())
                self.assertNotIn("\x00", data)
                if rel.endswith((".md", ".json")):
                    self.assertNotRegex(data, r"(?i)utm_|file://|\.xlsx|\.har\b|/Users/|/private/|[?&](?:token|key)=|[\w.-]+@[\w.-]+\.[a-z]{2,}|\+7[ (\d]|<script|<!--")

    def test_links(self):
        seen = {"README.md"}
        queue = ["README.md"]
        while queue:
            rel = queue.pop()
            doc = read(rel)
            self.assertEqual(len(re.findall("^# ", doc, re.M)), 1, rel)
            urls = re.findall(r"\]\(([^)]+)\)", doc)
            self.assertEqual(len(urls), doc.count("]("), rel)
            for link in urls:
                if link.startswith("https://"):
                    self.remote(link)
                else:
                    target = self.local((ROOT / rel).parent, link)
                    name = target.relative_to(ROOT).as_posix()
                    if name not in seen and name.endswith(".md"):
                        seen.add(name)
                        queue.append(name)
        self.assertEqual(seen, {f for f in self.files() if f.endswith(".md")})

    def test_publisher_and_region(self):
        c = self.catalog
        self.assertEqual(c["version"], 2)
        date.fromisoformat(c["as_of"])
        self.assertEqual(c["scope"], ["Санкт-Петербург", "Ленинградская область"])
        for k, value in c["publisher"].items():
            if value.startswith("https://"):
                self.remote(value)
            self.assertIn(value, read("README.md"), k)

    def test_topics(self):
        ids = {t["id"] for t in self.topics}
        self.assertTrue(set(SCENARIOS) <= ids)
        self.assertEqual(len(ids), len(self.topics))
        self.assertEqual({t["guide"] for t in self.topics},
                         {f for f in self.files() if f.startswith("guides/")})
        for t in self.topics:
            with self.subTest(topic=t["id"]):
                self.assertRegex(t["id"], "^[a-z-]+$")
                self.assertEqual(t["checked_on"], self.catalog["as_of"])
                self.assertEqual(t["guide"], "guides/" + t["id"] + ".md")
                self.assertTrue(t["related"] and set(t["related"]) <= ids - {t["id"]})
                self.assertEqual(len(t["related"]), len(set(t["related"])))
                for k in ("guide", "template"):
                    self.local(ROOT, t[k])
                g = read(t["guide"])
                for k in ("title", "question", "summary", "template"):
                    self.assertIn(t[k], g, k)
                self.assertTrue(t["sources"])
                for src in t["sources"]:
                    self.assertTrue(src["title"])
                    self.remote(src["url"])
                    self.assertIn(src["url"], g)
                self.assertEqual({s["url"] for s in t["sources"]},
                                 set(re.findall(r"\]\((https://[^)]+)\)", g)))
        for t in self.catalog["additional_guides"]:
            self.local(ROOT, t["file"])
            if t.get("url"):
                self.remote(t["url"])

    def test_examples(self):
        examples = {}
        for t in self.topics:
            cases = ([t["example"]] if t["example"] else []) + t["other_examples"]
            for item in cases:
                self.assertEqual(examples.setdefault(item["file"], item), item)
                self.remote(item["url"])
                self.local(ROOT, item["file"])
                self.assertIn(item["file"], read(t["guide"]))
                self.assertEqual(item["checked_on"], t["checked_on"])
                for k in ("title", "summary", "url"):
                    self.assertIn(item[k], read(item["file"]), item["file"])
        self.assertEqual(set(examples), {f for f in self.files() if f.startswith("examples/")})
        self.assertEqual(len({e["url"] for e in examples.values()}), len(examples))

    def test_blank_templates(self):
        for key in SCENARIOS:
            blank = run("brief.py", key, "--blank")
            self.assertEqual(blank.returncode, 0)
            self.assertEqual(blank.stdout, read(f"templates/{key}.md"))

    def test_interactive(self):
        for key in SCENARIOS:
            for count in (0, 1, 6):
                values = [f"Пример {n}" for n in range(count)] + ["  "] * (6 - count)
                result = run("brief.py", key, text="\n".join(values) + "\n")
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout.count("уточнить при замере"), 6 - count)
                for value in values[:count]:
                    self.assertIn(value, result.stdout)
            self.assertNotEqual(run("brief.py", key, text="Один ответ\n").returncode, 0)
        self.assertNotEqual(run("brief.py", "error").returncode, 0)

    def test_specific_sources(self):
        for text, slug in (("сравнить сметы", "kak-sravnit-smety-okon"),
                           ("окна из лиственницы", "derevyannye-okna-iz-listvennicy"),
                           ("замена стеклопакетов", "uslugi/zamena-steklopaketov")):
            result = run("find.py", text, "--limit", "1", "--json")
            self.assertEqual(result.returncode, 0)
            self.assertTrue(json.loads(result.stdout)[0]["sources"][0]["url"].endswith(slug))
        self.assertEqual(run("find.py", "окна", "--limit", "0").returncode, 2)

    def test_search(self):
        for q, key in (("house", "house"), ("кабинет на лоджии", "office"),
                       ("SL160", "portal"), ("холодного остекления", "loggia"),
                       ("Порог", "portal"), ("лиственница", "windows"), ("ыщцфыщцф", None)):
            r = run("find.py", q, "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            results = json.loads(r.stdout)
            self.assertTrue(any(a["id"] == key for a in results) if key else not results, q)


if __name__ == "__main__":
    unittest.main(verbosity=2)
