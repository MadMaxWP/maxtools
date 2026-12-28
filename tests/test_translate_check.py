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

    def test_displayed_tags(self):
        examples = """ <trans<nowiki/>late>
 {{Tunit|42|A heading}}
 </trans<nowiki/>late>
 <<nowiki />translate nowrap>
 [<nowiki/>[File:{{Tunit|64|View}}.jpg|thumb|left|alt={{Tunit|65|A hill}}|{{Tunit|66|Caption}}]]
 </<nowiki/>translate>
 &lt;tvar name="icon">[<nowiki/>[File:Icon.png|alt=🙂]]&lt;/tvar&gt;"""
        text = body("Introduction") + "\n" + examples
        self.assertEqual(keys(text, site=meta), [])
        self.assertEqual(fixed(text), text)
        self.assertEqual(prepare.run("Introduction\n" + examples), (text, []))
        self.assertEqual(keys(body("See [<nowiki/>[Help:Links|the help page]] here.")), [])
        self.assertIn("split", keys(body("See [<nowiki/>[Help:Links|example]] and [[Broken")))

    def test_displayed_file_and_live_file(self):
        example = '[<nowiki/>[File:<translate><!--T:64--> View</translate>.jpg|thumb|left|alt=<translate><!--T:65--> A hill</translate>]]'
        real = '[[File:X.png|alt=<translate>Real</translate>]]'
        for wrapper in ("{}", "[<nowiki/>[Help:Links|{} ]]"):
            text = "<languages />\n" + example + " " + wrapper.format(real)
            self.assertEqual(keys(text, site=meta), ["nowrap"])
            self.assertEqual(fixed(text), text.replace("<translate>Real", "<translate nowrap>Real"))
            self.assertEqual([u.id for u in parser.Page(text).units], ["64", "65", ""])

    def test_untranslated_example_words(self):
        example = "[<nowiki />[Image:{{Tunit|70|Example}}.png|thumb|alt={{Tunit|118|A screenshot}}|{{Tunit|71|Caption}}]]"
        for words in ("alt=Still English", "alt={{Tunit|118|A screenshot}}|An untranslated caption"):
            text = body("Page") + "\n" + example + "\n" + example.replace("alt={{Tunit|118|A screenshot}}", words)
            issues = page.Checker(text).run()
            self.assertEqual([(i.key, text.count("\n", 0, i.start) + 1) for i in issues], [("outside", 6)])
            self.assertEqual(fixed(text), text)
        self.assertEqual(keys(body("Page") + "\n" + example + " Outside prose"), ["outside"])

    def test_variable_in_a_link_example(self):
        target = """<tvar name="'''HelpLink'''">Special:MyLanguage/Help:Links</tvar>"""
        text = '<languages />\n [<nowiki/>[' + target + '|<translate><!--T:94--> Help</translate>]]'
        issues = page.Checker(text).run()
        self.assertEqual([(i.key, text[i.start:i.end]) for i in issues], [("tvar-example", target)])
        self.assertEqual(fixed(text), text)
        escaped = target.replace("<tvar", "<tv<nowiki/>ar").replace("</tvar>", "&lt;/tvar>")
        self.assertEqual(keys(text.replace(target, escaped)), [])
        self.assertIn("tvar-out", keys(body("Page") + "\n" + target))

    def test_variable_showing_another_variable(self):
        for name in ("\"'''date'''\"", "'''1'''"):
            example = '<tvar name="date"><tvar name=' + name + '><nowiki>{{dateT||9|24}}&lt;/tvar></nowiki></tvar>'
            text = body("Meet on " + example + ".")
            self.assertEqual(keys(text), [])
            self.assertEqual(parser.Page(text).units[0].shown(), "Meet on $date.")
            self.assertEqual(fixed(text), text)
        for bad in ("<tvar name=1>Broken", "<tvar name=1>A<tvar name=2>B</tvar>",
                    "<tvar name=1>A<tvar name=2>B</tvar> &lt;/tvar>"):
            self.assertIn("tvar-open", keys(body(bad)))

    def test_templates_with_variables(self):
        text = body("Use {{<tvar name=1>tlx</tvar>|example}} or {{<tvar name=2>tlx|TNT|</tvar>|example}} and {{Tunit|5|Help}}.")
        self.assertEqual(keys(text), [])
        self.assertEqual(fixed(text), text)
        partial = body("See {{tlx|<tvar name=1>Example</tvar>}}.")
        self.assertEqual(keys(partial), ["template"])
        self.assertEqual(fixed(partial), partial)
        self.assertEqual(fixed(body("See {{Example}}.")), body("See <tvar name=1>{{Example}}</tvar>."))

    def test_code_examples(self):
        for example in ("|=<translate><!--T:29--> <full template code></translate>", "<translate>* Text</translate>",
                        "== <translate>Heading</translate> =="):
            text = "<languages />\n<pre>\n" + example + "\n</pre>"
            self.assertEqual([(i.key, i.level) for i in page.Checker(text).run()], [("nowrap-pre", "tip")])
            self.assertEqual(fixed(text), text)
        code = '<languages />\n<syntaxhighlight lang="php">// <translate>Note</translate></syntaxhighlight>'
        self.assertEqual(keys(code), ["nowrap"])
        self.assertEqual(fixed(code), code.replace("<translate>", "<translate nowrap>"))
        self.assertIn("open", keys("<pre><translate>Oops</pre>"))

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

    def test_ambiguous_markers(self):
        for text in (body("One") + "\n<!--T:12-->\n<translate>Two</translate>", body("<!--T:1-->\n\nText")):
            self.assertEqual(fixed(text), text)
        old = {u.id: u for u in parser.Page(body("<!--T:1--> Text\n\n<!--T:2--> Text")).units}
        self.assertEqual(fixed(body("Text"), old=old), body("Text"))
        self.assertEqual(fixed(body("Text\n\nText"), old={"1": old["1"]}), body("Text\n\nText"))
        self.assertEqual(fixed(body("<!--T:1-->\n\nText"), old=old), body("<!--T:1-->\nText"))

    def test_duplicate_unit_safety(self):
        first = parser.Page(body("<!--T:1--> One\n\n<!--T:1--> Two"))
        second = parser.Page(body("<!--T:1--> Two"))
        self.assertTrue(page.moved(first, second))
        self.assertTrue(page.moved(first, second, everything=True))
        self.assertTrue(page.moved(first, parser.Page(body("<!--T:1--> Other\n\n<!--T:1--> Two"))))
        self.assertEqual(fixed(first.text, False), first.text)
        self.assertEqual(fixed(first.text, False, old={"1": first.units[0]}), body("<!--T:1--> One\n\nTwo"))

    def test_preserve_only_block(self):
        for text in ("{{Box}}\n<translate></translate>", "<translate> \n</translate>", body("{{Box}}"), body("<!--T:7--> {{Box}}\n\nHello")):
            self.assertEqual(fixed(text), text)

    def test_conditional_categories(self):
        for inner in ("{{#if:1|[[Category:Hidden]]}}", "[[Category:Hidden|{{#translation:}}]]", "Text [[Category:Hidden]]",
                      "Text\n[[Category:Hidden|<nowiki>Sort</nowiki>]]", "<ref>\n[[Category:Hidden]]\n</ref>"):
            self.assertIn("category-in", keys(body(inner)))
            self.assertEqual(fixed(body(inner)), body(inner))
        text = body("Intro") + "\n{{#if:1|[[Category:Hidden]]}}"
        self.assertEqual(fixed(text), text)

    def test_file_options_and_descriptions(self):
        for option in ("{{dir|{{PAGELANGUAGE}}|left|right}}", "style=\"width:100%;\"", "100x50px", "link=Page", "alt=🙂"):
            self.assertEqual(keys(body("Intro") + "\n[[File:X.jpg|" + option + "]]"), [])
        text = body("Intro") + "\n[[File:X.jpg|alt=A red ball|A caption]]"
        self.assertCountEqual(keys(text), ["caption", "alt"])
        self.assertEqual(fixed(text), body("Intro") + "\n[[File:X.jpg|alt=<translate nowrap>A red ball</translate>|<translate>A caption</translate>]]")
        text = body("Intro") + "\n[[File:X.jpg|<!--T:51--> A caption]]"
        self.assertEqual(fixed(text), text)

    def test_alt_option_inside_unit(self):
        text = body("Intro") + "\n[[File:X.jpg|<translate><!--T:1--> alt=Hello</translate>]]"
        self.assertEqual(keys(text), ["alt-in"])
        self.assertEqual(fixed(text, False), text)
        self.assertEqual(fixed(text), body("Intro") + "\n[[File:X.jpg|alt=<translate nowrap><!--T:1--> Hello</translate>]]")

    def test_embedded_variables(self):
        text = body("See [[<tvar name=1>File:A.png|right|frameless</tvar>]]")
        self.assertNotIn("tvar-label", keys(text))
        self.assertIn("tvar-label", keys(text.replace("File:", ":File:")))
        self.assertEqual(keys(body("See <tvar>A</tvar>.")), ["tvar-form"])
        self.assertEqual(keys(body("See <tvar>A</tvar>.</tvar>")), ["tvar-form", "tvar-end"])
        self.assertNotIn("tvar-name", keys(body("See <tvar name=one_1>A</tvar>.")))
        self.assertEqual(keys(body("Intro") + "\n<tvar name=x>URL</tvar>").count("tvar-out"), 1)

    def test_gallery_and_outside_lines(self):
        pic = "<gallery>\nFile:Name.jpg|link=Example\nFile:B.png|alt=Sunset\nFile:C.svg|Description\n</gallery>"
        text = body("Intro\n\nNext") + "\n" + pic
        rows = tool.together(text, page.Checker(text).run(), "")
        self.assertEqual([(i["line"], i["text"]) for r in rows for i in r["places"]], [(9, "File:B.png|alt=Sunset"), (10, "File:C.svg|Description")])
        self.assertIn(pic, prepare.run("Intro\n" + pic)[0])
        self.assertEqual(keys(body("Intro") + '\n<div style="color:red;\nfont-weight:bold;">\n</div>'), [])

    def test_outside_labels(self):
        for text in ("[[User:Foo|Foo]] ([[User talk:Foo|talk]]) 04:23, 2 May 2026 (UTC)", "[[Special:Contributions/Foo|Foo]]",
                     "info@example.org", "| en-N, hi-4", '| data-sort-value="ITA"| ITA', "&nbsp;"):
            self.assertEqual(keys(body("Intro") + "\n" + text), [], text)
        for text in ("[[User:Foo|Our team]]", "[[Special:MyLanguage/Page|Go to page]]", "| 日本", "| हिन्दी", '| data-sort-value="ITA"| Italy'):
            self.assertIn("outside", keys(body("Intro") + "\n" + text), text)

    def test_generated_rows(self):
        before = body("Intro") + "\n"
        table = "{{Wikidata list|query=x}}\n| Generated text\n[[File:X.jpg|Caption]]\n{{Wikidata list end}}"
        self.assertEqual(keys(before + table), [])
        self.assertEqual(fixed(before + table), before + table)
        self.assertEqual(keys(before + table + "\nOther prose"), ["outside"])
        self.assertIn("outside", keys(before + table.rsplit("\n", 1)[0]))

    def test_literal_code(self):
        for example in ("<nowiki>hello</nowiki>", "<nowiki>hi</nowiki>", "<nowiki><tvar|x>text</></nowiki>",
                        "See <tvar name=1>today</tvar> <nowiki>$1</nowiki>"):
            text = body("Intro\n\n" + example)
            self.assertEqual(fixed(text), text)
        self.assertEqual(keys(body("Intro") + "\n<code>pip install pywikibot</code>"), [])
        self.assertIn("outside", keys(body("Intro") + "\n<code>cmd</code> Run this"))

    def test_parameter_boundaries(self):
        outer = "<languages />\n{{Box|{{Inner|<translate nowrap>Text</translate>}}}}"
        self.assertEqual(fixed(outer), outer.replace("Inner|", "Inner|1="))
        for lead in ("1=x|", "  padded  |"):
            text = "<languages />\n{{Box|" + lead + "<translate>Text</translate>}}"
            self.assertIn("param", keys(text))
            self.assertEqual(fixed(text), text)

    def test_uncertain_links(self):
        text = body("See [[An article|the article]] or [[<tvar name=1>Project:Guide</tvar>|our guide]].")
        self.assertEqual([(i.key, i.level) for i in page.Checker(text).run()], [("link-lang", "tip")] * 2)
        self.assertEqual(fixed(text), text)
        self.assertNotIn("url", keys(body("https://example.org/{{lang}}/rest")))
        self.assertEqual(fixed(body("See https://example.org/wiki/A_(B).")), body("See <tvar name=url>https://example.org/wiki/A_(B)</tvar>."))

    def test_tag_form_and_redirect(self):
        data = tool.check("<Translate>Page</Translate>", "", meta, None)
        self.assertTrue(data["tagged"])
        self.assertEqual(data["fixed"]["text"], "<languages />\n<translate>Page</translate>")
        for text in ('<translate lang="fr">Page</translate>', "#REDIRECT [[Help:A]]", "<!-- <translate>Page</translate> -->\n<languages />"):
            self.assertEqual(tool.check(text, "", meta, None)["fixed"]["text"], text)

    def test_separate_explanations(self):
        text = body("See [[Link\n\n{{Template here")
        rows = [r for r in tool.check(text, "", meta, None)["issues"] if r["key"] == "split"]
        self.assertEqual(len(rows), 2)
        self.assertIn("[[]]", rows[0]["text"])
        self.assertIn("{{}}", rows[1]["text"])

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
