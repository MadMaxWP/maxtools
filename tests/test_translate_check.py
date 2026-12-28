import unittest
from unittest.mock import patch

import settings

settings.secret_key = "test"

from app import app
from core import wiki
from core.errors import Problem
from tools.translate_check import page, parser, prepare, tool, translation

meta = "https://meta.wikimedia.org"


def keys(text, **about):
    return [i.key for i in page.Checker(text, **about).run()]


def fixed(text, everything=True, **about):
    return page.fix(text, everything, **about)[0]


def body(text):
    return "<languages />\n<translate>\n" + text + "\n</translate>"


class TranslateTests(unittest.TestCase):
    def test_stops_saving(self):
        for text, key in {
            "<translate>a": "open", "a</translate>": "close", "<translate>a<translate>b</translate>": "nested",
            "<translate>\n<!--T:1-->\na\n<!--T:2-->\nb\n</translate>": "marker-many", "<translate><!--T:--> a</translate>": "marker-empty",
            "<translate><!--T:1-->a</translate>": "marker-place", "<translate>\n<!--T:1-->\n\na\n</translate>": "marker-alone",
        }.items():
            self.assertEqual(page.Checker(text).run()[0].level, "save", text)
            self.assertIn(key, keys(text), text)
        self.assertFalse(parser.Page("<nowiki><translate></nowiki>").errors)

    def test_good_page(self):
        text = """<languages />
<translate>
<!--T:1-->
A [[<tvar name=1>Special:MyLanguage/Help:Contents</tvar>|page]] in [[w:Finland|Finland]].

== Rules == <!--T:2-->

<!--T:3-->
* one
* two
</translate>
{{Note|1=<translate><!--T:4--> Text</translate>}}
[[Category:A{{#translation:}}]]"""
        self.assertEqual(keys(text, title="A", site=meta, old={u.id: u for u in parser.Page(text).units}), [])
        self.assertEqual(fixed(text), text)

    def test_fixes(self):
        for before, after in {
            "<languages />\n== <translate>A</translate> ==": "<languages />\n<translate>\n== A ==\n</translate>",
            "<languages />\n<translate>== A ==</translate>": "<languages />\n<translate>\n== A ==\n</translate>",
            "<languages />\n<translate>* a</translate>": "<languages />\n* <translate>a</translate>",
            "<languages />\n{{T|x|<translate>a</translate>}}": "<languages />\n{{T|1=x|2=<translate>a</translate>}}",
            body("[[Help:A]] x"): body("[[<tvar name=1>Special:MyLanguage/Help:A</tvar>|Help:A]] x"),
            body("[[<tvar name=1>Special:MyLanguage/A|b</tvar>]]"): body("[[<tvar name=1>Special:MyLanguage/A</tvar>|b]]"),
            body("[https://example.org x]"): body("[<tvar name=url>https://example.org</tvar> x]"),
            body("the <tvar>a.json</tvar>"): body("the <tvar name=1>a.json</tvar>"),
            body("the <tvar|x>a.json</>"): body("the <tvar name=x>a.json</tvar>"),
            body("$100 <tvar name=1>x</tvar> y"): body("&#36;100 <tvar name=1>x</tvar> y"),
            body("a\n[[Category:B]]"): body("a") + "\n[[Category:B{{#translation:}}]]",
            '<languages />\n<abbr title="<translate>a</translate>">b</abbr>': '<languages />\n<abbr title="<translate nowrap>a</translate>">b</abbr>',
            "<languages />\n<Translate>a</translate >": "<languages />\n<translate>a</translate>",
            "<translate>a</translate>": "<languages />\n<translate>a</translate>",
        }.items():
            self.assertEqual(fixed(before), after)

    def test_leaves_alone(self):
        for text in ("[[User:A|a]]", "[[#Top|top]]", "[[phab:T1]] x", "[[:en:A|b]]", "[[Talk:A|b]]", "[https://de.wikipedia.org x]", "<code>a</code> $5"):
            self.assertEqual(keys(body(text)), [], text)

    def test_translations_are_safe(self):
        text = body("<!--T:1-->\nSee [[Help:A|a]] and <tvar|x>b</>")
        self.assertEqual(fixed(text, False), body("<!--T:1-->\nSee [[Help:A|a]] and <tvar name=x>b</tvar>"))
        self.assertIn("Special:MyLanguage", fixed(text))

    def test_against_marked(self):
        old = {u.id: u for u in parser.Page(body("<!--T:1-->\nOne\n\n<!--T:2-->\nTwo")).units}
        self.assertEqual(fixed(body("<!--T:1-->\nOne\n\nTwo"), False, old=old), body("<!--T:1-->\nOne\n\n<!--T:2-->\nTwo"))
        self.assertIn("marker-hand", keys(body("<!--T:9-->\nNew"), old=old))
        self.assertEqual(fixed(body("<!--T:9-->\nNew"), False, old={}), body("New"))
        units = page.units(parser.Page(body("<!--T:1-->\nOther\n\nNew")), old)
        self.assertEqual([(u["id"], u["state"]) for u in units], [("1", "changed"), ("", "new"), ("2", "gone")])
        self.assertIn("marker-twice", keys(body("<!--T:1-->\na\n\n<!--T:1-->\nb")))
        self.assertIn("marker-long", keys(body("a"), title="A" * 250))

    def test_no_tags(self):
        text = "{{Box}}\nText with [[Help:A|a link]].\n== Head ==\nMore\n\n{| class=\"wikitable\"\n! Name !! 5\n|}\n[[Category:B]]"
        new, left = prepare.run(text)
        self.assertEqual(new, """<languages />
{{Box}}
<translate>
Text with [[<tvar name=1>Special:MyLanguage/Help:A</tvar>|a link]].

== Head ==

More
</translate>

{| class="wikitable"
! <translate>Name</translate> !! 5
|}
[[Category:B{{#translation:}}]]""")
        self.assertEqual(left, [])

    def test_translation(self):
        def found(source, text, names=None):
            return [k for k, _ in translation.check(source, text, names)]

        self.assertEqual(found("[[$1|a]] $tag", "[[$1|क]] $tag"), [])
        self.assertEqual(found("[[$1|a]]", "[[$१|क]]"), ["changed"])
        self.assertEqual(found("$1 and $10", "$10"), ["missing"])
        self.assertEqual(found("It is $5", "5 है", set()), [])
        self.assertEqual(found("(a)", "(क"), ["bracket"])
        self.assertEqual(found("== A ==", "अ"), ["heading"])
        self.assertEqual(found("* a\n* b", "* क\nख"), ["list"])

    def test_place(self):
        self.assertEqual(tool.place("https://commons.m.wikimedia.org/wiki/Help:A_b#c", meta), ("https://commons.wikimedia.org", "Help:A b"))
        self.assertEqual(tool.place("https://meta.wikimedia.org/w/index.php?title=A&action=edit", None), (meta, "A"))
        for bad in ("https://example.org/wiki/A", "", "#a"):
            with self.assertRaises(Problem):
                tool.place(bad, meta)

    def test_page(self):
        now, before = body("<!--T:1-->\nNew text"), body("<!--T:1-->\nOld text")

        def api(site, **p):
            if "revids" in p:
                return {"query": {"pages": [{"revisions": [{"slots": {"main": {"content": before}}}]}]}}
            return {"query": {"pages": [{"title": "A", "revisions": [{"revid": 2, "slots": {"main": {"content": now}}}]}],
                              "logevents": [{"action": "mark", "timestamp": "2026-01-01T00:00:00Z", "params": {"revision": 1}}]}}

        with patch.object(wiki, "api", api):
            data = app.test_client().post("/tools/translate-check/run", data={"kind": "page", "site": "meta", "page": "A"}).json
        self.assertEqual((data["state"], data["units"][0]["state"], data["units"][0]["was"]), ("good", "changed", "Old text"))

    def test_long_text(self):
        text = "हिंदी " * 40000
        self.assertEqual(app.test_client().post("/tools/translate-check/run", data={"kind": "text", "text": text}).json["state"], "none")


if __name__ == "__main__":
    unittest.main()
