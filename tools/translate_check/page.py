import re
from bisect import bisect_left, bisect_right
from collections import Counter
from copy import copy
from itertools import accumulate
from difflib import SequenceMatcher

from tools.translate_check import documentation, parser, scan
from tools.translate_check.rules import rules

order = {"save": 0, "mark": 1, "bad": 2, "tip": 3}
# canonical namespace names work on every wiki
basic = {
    "": 0, "talk": 1, "user": 2, "user talk": 3, "project": 4, "project talk": 5, "file": 6, "image": 6, "file talk": 7, "mediawiki": 8,
    "mediawiki talk": 9, "template": 10, "template talk": 11, "help": 12, "help talk": 13, "category": 14, "category talk": 15,
    "special": -1, "media": -2, "module": 828, "module talk": 829, "translations": 1198, "translations talk": 1199,
}
# an empty value skips the namespace allowlist
others = {
    "m": "", "meta": "", "mw": "", "mediawikiwiki": "", "wmf": "", "foundation": "", "outreach": "", "wikimania": "", "species": "", "incubator": "",
    "c": "commons help", "commons": "commons help", "d": "wikidata help", "wikidata": "wikidata help",
}
wikis = {
    **dict.fromkeys(("m", "meta"), "https://meta.wikimedia.org"), **dict.fromkeys(("mw", "mediawikiwiki"), "https://www.mediawiki.org"),
    **dict.fromkeys(("wmf", "foundation"), "https://foundation.wikimedia.org"), **dict.fromkeys(("c", "commons"), "https://commons.wikimedia.org"),
    **dict.fromkeys(("d", "wikidata"), "https://www.wikidata.org"), "outreach": "https://outreach.wikimedia.org",
    "wikimania": "https://wikimania.wikimedia.org", "species": "https://species.wikimedia.org", "incubator": "https://incubator.wikimedia.org",
}
plain_name = re.compile(r"[\w$-]+\Z")
own_language = re.compile(r"https?://[a-z-]+\.(?:m\.)?(?:wikipedia|wiktionary|wikibooks|wikinews|wikiquote|wikisource|wikiversity|wikivoyage)\.org", re.I)
magic = re.compile(r"__[A-Z]+__|\{\{\s*(?:DEFAULTSORT|DISPLAYTITLE)\s*:[^{}]*\}\}")
no_text = re.compile(r"tlx?|tlp|tag|ping|u|user|user link|formatnum\s*:.*|int\s*:.*|fullurl\s*:.*|canonicalurl\s*:.*|lwp|ll|clear|dirstart|dirend", re.S | re.I)
here = re.compile(r"(?:\||(?<!\[)\[[^\[\s]\S*[ \t]+)(click here|here|this page|this link|link)\s*\]", re.I)


class Issue:
    def __init__(self, key, start, end, edits=(), unit=None, keep=False, word=""):
        self.key, self.start, self.end, self.edits, self.unit, self.keep, self.word = key, start, end, list(edits), unit, keep, word
        self.level = rules[key][0]

    def touches(self):
        return bool(self.unit and self.unit.id and not self.keep)


class Checker:
    # old is empty for unmarked pages and unset if the history is unknown
    def __init__(self, text, title="", site="", spaces=None, old=None, vocabulary=((), ()), links=None):
        self.text, self.title, self.site, self.old = text, title, site, old
        self.spaces = {**basic, **(spaces or {})}
        self.doc = documentation.kind(title, site, self.space(title))
        self.vocabulary = vocabulary
        self.page = parser.Page(text)
        hidden = self.page.hidden
        self.hidden = hidden
        self.blocks = scan.blocks(hidden)
        # mask text without shifting offsets
        self.plain = scan.hide_all(hidden, [(a, b) for a, b, _ in self.blocks])
        self.code = [b for b in self.blocks if b[2]]
        # which link targets can be translated, and which ones we want to know
        self.links_known, self.asked = links or {}, set()
        self.found = []
        self.sections = self.page.sections
        self.starts = [s.start for s in self.sections]
        self.outside_view = scan.hide_all(self.plain, [(s.start, s.end) for s in self.sections])
        self.outside_nodes = scan.nodes(self.outside_view)
        self.generated = list(scan.generated_ranges(self.outside_view, self.outside_nodes))
        if self.doc:
            self.generated.extend(documentation.examples(text))
        self.records = list(documentation.records(text))
        self.queries = [(n.start, n.end) for n in self.outside_nodes if n.kind == "{{" and
                        documentation.query_template.fullmatch(self.outside_view[n.start + 2:n.parts()[0][1]].strip())]
        protected = self.generated + self.records + self.queries + [(a, b) for a, b, name in self.blocks if not name and "<translate" in hidden[a:b]]
        protected += [m.span() for m in parser.nowiki.finditer(text)]
        protected.sort()
        self.protected = [a for a, _ in protected]
        self.protected_ends = list(accumulate((b for _, b in protected), max))
        self.examples = scan.example_links(self.outside_view)
        self.names = {}
        self.tvars = [(v, u, u.start) for u in self.page.units for v in u.tvars]
        # keep variables distinct from other masked text
        view = list(self.plain)
        for v, _, at in self.tvars:
            view[at + v.start:at + v.end] = "\1" * (v.end - v.start)
        self.view = "".join(view)
        self.nodes = scan.nodes(self.view)
        self.node_starts = [n.start for n in self.nodes]
        self.redirect = bool(re.match(r"\s*#\w+[ \t]*:?[ \t]*\[\[", self.plain)) and "redirect" in self.plain[:30].lower()

    def add(self, key, start, end, *args, **more):
        issue = Issue(key, start, end, *args, **more)
        if issue.edits and self.in_code(start) and key != "nowrap":
            issue.edits = []
        if issue.level == "tip" and any(a <= start < b for a, b in self.generated):
            return
        for lo, hi, _ in issue.edits:
            j = bisect_left(self.protected, hi)
            if j and lo < self.protected_ends[j - 1]:
                issue.edits = []
                break
        self.found.append(issue)

    def section(self, at):
        i = bisect_right(self.starts, at) - 1
        return self.sections[i] if i >= 0 and at < self.sections[i].end else None

    def run(self):
        self.syntax()
        self.tags()
        self.markers()
        self.variables()
        for unit in self.page.units:
            if not unit.error:
                self.unit(unit)
        self.around()
        self.files()
        self.params()
        self.lists()
        if self.old is not None and not self.page.errors:
            self.changes()
        rank = {name: i for i, name in enumerate(rules)}
        self.found.sort(key=lambda x: (order[x.level], rank[x.key], x.start))
        return self.found

    def syntax(self):
        for key, start, end in self.page.errors:
            edits = []
            # the marker can match all the way to the last -->
            if key == "marker-alone" and parser.marker.sub("", self.text[start:end]).strip():
                key = "marker-place"
            if key == "marker-many":
                m = list(parser.marker.finditer(self.text, start, end))[1]
                line = self.text.rfind("\n", 0, m.start()) + 1
                if line > start and (m.start() == line or re.match(r"=+.*=+\s*$", self.text[line:m.start()])):
                    edits = [(line, line, "\n")]
            elif key == "marker-empty":
                m = re.compile(r"\s*<!--T:\s*-->[ \n]?").search(self.text, start, end)
                edits = [(m.start(), m.end(), "\n" if m.start() > start and m.end() < end else "")] if m else []
            elif key == "marker-place":
                m = parser.marker.search(self.text, start, end)
                if m.start() == start and m.end() < end:
                    edits = [(m.end(), m.end(), " ")]
            elif key == "marker-alone":
                section = self.section(start)
                after = [u for u in section.units if u.start > start] if section else []
                gap = self.text[end:after[0].start] if after else ""
                id_ = parser.marker.search(self.text, start, end)[1].strip()
                # a blank line may have split the marker from its text
                if after and not after[0].id and not after[0].error and self.old and id_ in self.old and self.old[id_].shown() == after[0].shown():
                    edits = [(end, end + len(gap), "\n")]
            self.add(key, start, end, edits)

    def tags(self):
        opened, wrong = 0, []
        for m in re.finditer(r"<\s*(/?)\s*translate\b([^<>]*)>", self.plain, re.I):
            if m[0] in ("<translate>", "<translate nowrap>"):
                opened += 1
            elif m[0] == "</translate>":
                opened -= 1
            else:
                good = "</translate>" if m[1] else "<translate nowrap>" if "nowrap" in m[2].lower() else "<translate>"
                # a stray slash often means a closing tag
                valid = not m[2].strip() or not m[1] and m[2].strip().lower() == "nowrap"
                edits = [(*m.span(), good)] if valid else []
                if m[2].strip() == "/" and not m[1]:
                    edits = [(*m.span(), "</translate>")] if opened > 0 else []
                wrong.append(Issue("tag-form", *m.span(), edits))
                opened += -1 if m[1] or m[2].strip() == "/" else 1
        # don't offer a fix that adds parse errors
        def worse(some):
            return len(parser.Page(apply(self.text, some)).errors) > len(self.page.errors)

        if wrong and worse(wrong):
            for i in wrong:
                if worse([i]):
                    i.edits = []
        for i in wrong:
            self.add(i.key, i.start, i.end, i.edits)
        for a, b, name in self.blocks:
            if not name and re.search(r"</?translate[ >]", self.hidden[a:b]):
                self.add("comment", a, b)
        for s in self.sections:
            if not s.units and not self.in_code(s.start) and not re.search(r"\{\{\s*#switch:\s*$", self.text[:s.start]):
                end = s.end
                lone = (s.start == 0 or self.text[s.start - 1] == "\n") and self.text[end:end + 1] == "\n"
                self.add("empty", s.start, s.end, [(s.start, end + lone, "")] if self.page.units else [])
        example_pipes = {a - 1 for _, _, parts in self.examples for a, _ in parts[1:]}
        for s in self.sections:
            if s.open != "<translate>":
                continue
            before = self.hidden[max(0, s.start - 300):s.start]
            attr = re.search(r"<\w[^<>]*=\s*(?:\"[^\"<>]*|'[^'<>]*)\Z", before)
            if attr and "\n" in attr[0] and not re.match(r"""[^<>"']*["'][^<>]*>""", self.hidden[s.end:s.end + 300]):
                attr = None
            alt = re.search(r"\|\s*alt\s*=\s*[^|\[\]{}<>]*\Z", before, re.I)
            if alt and s.start - len(alt[0]) not in example_pipes:
                attr = True
            if not attr:
                line = before[before.rfind("\n") + 1:]
                attr = re.match(r"\s*(?:\{\||\|-|[|!]).*[\w-]=\"[^\"<>]*\Z", line)
            code = self.in_code(s.start)
            if code == "pre":
                self.add("nowrap-pre", s.start, s.end)
            elif attr or code:
                self.add("nowrap", s.start, s.end, [(s.start, s.start + 11, "<translate nowrap>")])

    def in_code(self, at):
        i = bisect_right(self.code, at, key=lambda block: block[0]) - 1
        if i >= 0:
            start, end, name = self.code[i]
            if start < at < end:
                return name
        return ""

    def markers(self):
        used = {}
        for u in self.page.units:
            if u.id and not u.error:
                used.setdefault(u.id, []).append(u)
        for id_, units in used.items():
            m = parser.marker.search(self.text, units[0].start)
            if re.search(r"[_/\n<>#\[\]{}|]", id_):
                self.add("marker-name", *m.span())
            if len(units) > 1:
                same = [u for u in units if self.old and id_ in self.old and self.old[id_].shown() == u.shown()]
                for u in units if len(same) != 1 else [u for u in units if u is not same[0]]:
                    if len(same) == 1 or u is not units[0]:
                        self.add("marker-twice", u.start, u.end, [self.no_marker(u)] if len(same) == 1 else [], unit=u, keep=True)
            if id_ == parser.title_id:
                self.add("marker-twice", *m.span())
        if self.title:
            for id_ in [parser.title_id, *used]:
                if len(f"{self.title}/{id_}/xx-yyyyyyyyyy".encode()) > 255:
                    self.add("marker-long", 0, 0)
                    break
        for m in parser.marker.finditer(self.hidden):
            if not self.section(m.start()) and not self.in_code(m.start()) and not any(a <= m.start() < b for _, a, b in self.page.errors):
                self.add("marker-out", *m.span())

    def no_marker(self, u):
        return (u.start, u.end, u.text)

    def variables(self):
        inside = [(at + v.start, at + v.end) for v, _, at in self.tvars]
        starts = {a for a, _ in inside}
        ends = {b for _, b in inside}
        # escaping the brackets doesn't escape the tags inside
        for _, _, parts in self.examples:
            a, b = parts[0]
            if parser.new_tvar.fullmatch(self.outside_view, a, b):
                self.add("tvar-example", a, b)
                starts.add(a)
                ends.add(b)
        for v, u, at in self.tvars:
            start, end = at + v.start, at + v.end
            if self.plain[start] == "\0":
                continue
            value = self.plain[at + v.value_start:at + v.value_end]
            link = self.text[max(0, start - 2):start] == "[["
            label = re.match(r"([^\[\]{}|<>\0]+)\|", value)
            if label and self.embed(label[1]):
                label = None
            close = "</>" if v.old else "</tvar>"
            again = re.search(r"<tvar[\s|>]", value, re.I)
            # the sample closing tag can be inside nowiki
            if again and scan.shown_tvar.fullmatch(v.value.strip()):
                again = None
            if again and not re.search(r"<(?:code|syntaxhighlight|pre|nowiki)\b", v.value[:again.start()], re.I):
                cut = at + v.value_start + label.end() - 1 if link and label and label.end() <= again.start() else None
                self.add("tvar-open", start, end, [(cut, cut, close)] if cut else [], unit=u)
            elif link and label and self.text[end:end + 2] == "]]" and scan.has_words(value[label.end():]):
                a, b = at + v.value_start + label.end() - 1, at + v.value_end
                self.add("tvar-label", start, end, [(a, end, close + self.text[a:b])], unit=u)
            elif not again and half_link(value):
                self.add("tvar-bracket", start, end, unit=u)
            if v.old:
                name = re.sub(r"[\"'>]", "", v.name)
                quote = '"' if re.search(r"[\s`=<]", name) or not name else ""
                self.add("tvar-old", start, end, [(start, end, f"<tvar name={quote}{name}{quote}>{v.value}</tvar>")] if name == v.name else [], unit=u, keep=True)
        outside = set()
        for m in re.finditer(r"<\s*(/?)\s*tvar\b[^<>]*>", self.plain, re.I):
            if m.start() in starts or m.end() in ends or any(a < m.start() < b for a, b in inside):
                continue
            section = self.section(m.start())
            if not section:
                if self.page.errors or m.start() in outside:
                    continue
                end = m.end()
                if not m[1]:
                    close = re.compile(r"</tvar\s*>|</>|<tvar\b|<translate\b", re.I).search(self.plain, end)
                    if close and close[0].startswith("</"):
                        end = close.end()
                        outside.add(close.start())
                self.add("tvar-out", m.start(), end)
            elif m[1]:
                self.add("tvar-end", *m.span())
            else:
                close = self.bad_tvar(m, section)
                if close is not None:
                    ends.add(close)
        for u in self.page.units:
            values, seen = {}, set()
            for v in u.tvars:
                values.setdefault(v.name, []).append(v)
                if not plain_name.match(v.name) and v.name not in seen:
                    seen.add(v.name)
                    name = re.sub(r"-+", "-", re.sub(r"[^\w-]+", "-", v.name)).strip("-") or self.number(u)
                    same = [x for x in u.tvars if x.name == v.name]
                    free = name not in {x.name for x in u.tvars}
                    self.add("tvar-name", u.start + v.start, u.start + v.end, [(u.start + x.start, u.start + x.end, f"<tvar name={name}>{x.value}</tvar>") for x in same] if free else [], unit=u)
            for name, same in values.items():
                if len({v.value for v in same}) > 1:
                    edits, first = [], same[0].value
                    for v in same[1:]:
                        if v.value != first:
                            edits.append((u.start + v.start, u.start + v.end, f"<tvar name={self.number(u)}>{v.value}</tvar>"))
                    self.add("tvar-same", u.start + same[-1].start, u.start + same[-1].end, edits, unit=u)
            names = [v.name for v in u.tvars if v.name]
            if names:
                rest = self.view[u.start:u.end]
                hits = list(re.finditer("|".join(re.escape("$" + n) for n in sorted(names, key=len, reverse=True)), rest))
                if hits:
                    self.add("tvar-dollar", u.start + hits[0].start(), u.start + hits[0].end(), [(u.start + h.start(), u.start + h.start() + 1, "&#36;") for h in hits], unit=u, word=hits[0][0])

    def bad_tvar(self, m, section):
        unit = next((u for u in section.units if u.start <= m.start() < u.end), None)
        if not unit:
            return
        end = re.compile(r"</tvar\s*>|</>|<tvar[\s|>]", re.I).search(self.plain, m.end(), unit.end)
        named = re.fullmatch(r"<tvar(?:\s+name\s*=\s*|\s*\|\s*|\s+|\s*=\s*)[\"']?([\w-]+)[\"']?\s*>", m[0], re.I)
        closed = end and not end[0].lower().startswith("<tvar")
        if not closed:
            label = re.compile(r"[^\[\]{}|<>\0\n]+(?=\|)").match(self.plain, m.end(), unit.end)
            cut = label.end() if label and not self.embed(label[0]) and self.text[m.start() - 2:m.start()] == "[[" else None
            self.add("tvar-open", *m.span(), [(cut, cut, "</tvar>")] if cut else [], unit=unit)
        elif not named:
            simple = re.fullmatch(r"<tvar\s*>", m[0], re.I)
            self.add("tvar-form", m.start(), end.end(), [(*m.span(), f"<tvar name={self.number(unit)}>"), (*end.span(), "</tvar>")] if simple else [], unit=unit)
        else:
            self.add("tvar-form" if end[0] != "</>" and "name" not in m[0].lower() else "tvar-open", m.start(), end.end(),
                     [(*m.span(), f"<tvar name={named[1]}>"), (*end.span(), "</tvar>")], unit=unit)
        if closed:
            return end.end()

    def number(self, unit, word=""):
        used = self.names.setdefault(unit.start, {v.name for v in unit.tvars})
        n = 1
        while True:
            name = word + ("" if word and n == 1 else ("-" if word else "") + str(n))
            if name not in used and "$" + name not in unit.raw:
                used.add(name)
                return name
            n += 1

    def cut(self, unit, new):
        section = unit.section
        if unit.id or len(self.page.units) <= 1:
            return []
        if section.inline and len(section.units) == 1:
            return [(section.start, section.end, new)]
        if section.content.startswith("\n") and section.content.endswith("\n"):
            return [(unit.start, unit.end, f"</translate>\n{new}\n{section.open}")]
        return []

    def unit(self, u):
        view = self.view[u.start:u.end]
        plain = self.plain[u.start:u.end]
        # skip wiki formatting checks inside code
        if not plain.strip("\0") and self.in_code(u.start):
            return
        left = bisect_left(self.node_starts, u.start)
        right = bisect_left(self.node_starts, u.end)
        inside = [n for n in self.nodes[left:right] if n.end <= u.end]
        templates = [n for n in scan.outer(inside) if n.kind == "{{"]
        files = [n for n in inside if n.kind == "[[" and self.embed(self.view[n.start + 2:n.end - 2]) == 6]
        rest = scan.hide_all(view, [(n.start - u.start, n.end - u.start) for n in inside if n.kind != "[[" or n in files])
        rest = magic.sub(scan.blank, rest)
        words = re.sub(r"<[^<>]*>", scan.blank, rest)
        self.headings(u, view)
        self.balance(u, view)
        cats = self.categories(u, view)
        links = self.links(u, view, templates)
        lang = re.search(r"<languages\s*/?>", view, re.I)
        if lang:
            self.add("languages-in", u.start + lang.start(), u.start + lang.end(), self.cut(u, lang[0]) if lang[0] == u.text.strip() else [], unit=u)
        for n in files:
            self.add("file-in", n.start, n.end, unit=u)
        for n in templates:
            name = self.view[n.parts()[0][0]:n.parts()[0][1]].strip()
            # sometimes only the template name is wrapped in a tvar
            if (name and not name.strip("\1")) or name.lower() == "tunit":
                continue
            if self.site == "https://www.wikidata.org" and re.fullmatch(r"\{\{\s*([QP])\s*\|\s*\1?\d+\s*\}\}", self.view[n.start:n.end], re.I):
                continue
            if re.match(r"(?:gender|plural|grammar)\s*:", name, re.I) or name.startswith("#") or name.lower() == "tnt" or "<" in self.view[n.start:n.end]:
                continue
            alone = not re.search(r"\w", words)
            if alone and len(templates) == 1 and not files:
                if len(n.parts()) == 1:
                    self.add("nothing", u.start, u.end, self.cut(u, clean(u)), unit=u)
                    return
                self.add("template", n.start, n.end, unit=u)
            elif (len(n.parts()) == 1 or no_text.fullmatch(name)) and "\1" not in self.view[n.start:n.end]:
                self.add("template", n.start, n.end, [(n.start, n.end, f"<tvar name={self.number(u)}>{self.text[n.start:n.end]}</tvar>")], unit=u)
            else:
                self.add("template", n.start, n.end, unit=u)
        if not re.search(r"\w", words) and not templates and not files and not cats and not lang and "\0" not in plain:
            self.add("nothing", u.start, u.end, self.cut(u, clean(u)), unit=u)
        lines = view.split("\n")
        items = [x for x in lines if re.match(r"[*#:;]", x)]
        if len(items) > 1 and (len(items) > 8 or sum(len(re.findall(r"\w+", x)) for x in items) > 160):
            self.add("list-long", u.start, u.end, self.each_item(u) if not u.id else [], unit=u)
        elif len(re.sub(r"[\0\1]+", " ", view)) > 1200 and len(items) < 2:
            self.add("long", u.start, u.end)
        if not links and scan.loose_quotes(view.replace("\0", " ")):
            self.add("quotes", u.start, u.end)
        for m in re.finditer(r"\n[ \t]+(?=\n)", plain):
            if plain[:m.start()].strip() and plain[m.end():].strip():
                self.add("space-line", u.start, u.end, [(u.start + m.start() + 1, u.start + m.end(), "")], unit=u)
                break
        m = here.search(view)
        if m:
            self.add("here", u.start + m.start(1), u.start + m.end(1))

    def headings(self, u, view):
        lines = view.split("\n")
        if len([x for x in lines if x.strip("\0 \t")]) > 1:
            at = u.start
            for i, line in enumerate(lines):
                if re.match(r"(={1,6})[^=].*\1[ \t\0]*$", line) and scan.has_words(line):
                    edits = []
                    if i and lines[i - 1].strip(" \t\0"):
                        edits.append((at, at, "\n"))
                    if i < len(lines) - 1 and lines[i + 1].strip(" \t\0"):
                        edits.append((at + len(line), at + len(line), "\n"))
                    if edits:
                        self.add("heading-text", at, at + len(line), edits, unit=u)
                    break
                at += len(line) + 1

    def each_item(self, u):
        section, out, intro = u.section, [], []
        if section.inline or not section.content.startswith("\n") or not section.content.endswith("\n") or "\0" in self.view[u.start:u.end]:
            return []
        lines = u.raw.split("\n")
        shown = self.view[u.start:u.end].split("\n")
        for line, view in zip(lines, shown):
            m = re.match(r"([*#:;]+[ \t]*)(.*\S)[ \t]*$", line)
            if not m:
                if out:
                    return []
                intro.append(line)
                continue
            if m[1].strip().endswith(";") or re.search(r"\[\[[^\]]*$|\{\{[^}]*$", view):
                return []
            sign = m[1] if m[1][-1] in " \t" else m[1] + " "
            out.append(f"{sign}<translate>{m[2]}</translate>" if re.search(r"[^\W_]", re.sub(r"\[\[|\]\]", "", m[2])) else line)
        before = "\n".join(intro) + "\n</translate>\n" if intro else "</translate>\n"
        return [(u.start, u.end, before + "\n".join(out) + "\n<translate>")]

    def balance(self, u, view):
        # some templates put only the translation tags inside noinclude
        s = u.section
        if (len(s.units) == 1 and re.search(r"<noinclude>\s*(?:<languages\s*/>\s*)?$", self.text[max(0, s.start - 80):s.start], re.I)
                and self.text[s.end:s.end + 12].lower() == "</noinclude>"):
            wrapper = re.fullmatch(r"[\0\s]*</noinclude>(.*)<noinclude>\s*", view, re.S | re.I)
            if wrapper:
                view = wrapper[1]
        if self.doc and "<nowiki>" in u.raw:
            view = re.sub(r"<code\b[^<>]*>[^<>]*</code>", lambda m: scan.blank(m) if "\0" in m[0] else m[0], view, flags=re.I)
        # ignore the closing brackets of [<nowiki/>[...]]
        if "[<" in view:
            view = scan.hide_all(view, [(end - 2, end) for _, end, _ in scan.example_links(view)])
        lost = [f"{a}{b}" for a, b in (("[[", "]]"), ("{{", "}}")) if view.count(a) != view.count(b)]
        lost += ["{| |}"] if len(re.findall(r"^\s*:*\{\|", view, re.M)) != len(re.findall(r"^\s*\|\}(?!\})", view, re.M)) else []
        lost += sorted({f"<{m[2].lower()}>" for m in scan.loose_tags(view)})
        if lost:
            self.add("split", u.start, u.end, word=" and ".join(lost))

    def space(self, target):
        name, colon, _ = target.lstrip(": ").partition(":")
        name = " ".join(name.replace("_", " ").lower().split())
        return self.spaces.get(name) if colon else 0

    def embed(self, target):
        if not target.lstrip().startswith(":"):
            space = self.space(target)
            if space in (6, 14):
                return space

    def categories(self, u, view):
        found = list(re.finditer(r"\[\[\s*([^\[\]|:\0\1]+:[^\[\]|\1]+)(\|[^\[\]]*)?\]\]\n?", view))
        found = [m for m in found if self.space(m[1]) == 14]
        if not found:
            return found
        movable = not re.search(r"<(?:noinclude|includeonly|onlyinclude|ref|gallery)\b", self.plain, re.I)
        for m in found:
            text = m[0].strip()
            start, end = u.start + m.start(), u.start + m.end()
            if not m[0].endswith("\n") and m.start() and view[m.start() - 1] == "\n":
                start -= 1
            at = u.start + m.start()
            alone = not view[:m.start()].rpartition("\n")[2].strip() and (m[0].endswith("\n") or not view[m.end():].partition("\n")[0].strip())
            nested = any(n.start < at < n.end for n in self.nodes)
            simple = not re.search(r"[\0\1{}<>]", text)
            edits = []
            if movable and alone and simple and not nested and view.strip() != text:
                whole = text.replace(m[1], m[1].rstrip() + "{{#translation:}}", 1)
                tail = ("" if self.text.endswith("\n") else "\n") + whole
                edits = [(start, end, ""), (len(self.text), len(self.text), tail)]
            self.add("category-in", at, u.start + m.end(), edits, unit=u)
        return found

    # the new target and if we know that it can be translated, "" for links that are fine and None if we can't tell
    def target(self, target):
        name = target.strip()
        new, where, title = self.better(name)
        if not where or new == "":
            return new, False
        title = " ".join(title.partition("#")[0].replace("_", " ").split())
        self.asked.add((where, title))
        known = self.links_known.get((where, title))
        if known is None:
            return new, False
        return (self.language_link(name) if known else ""), known

    def language_link(self, name):
        if name.startswith("/"):
            return "Special:MyLanguage/" + self.title + name.rstrip("/")
        if self.space(name) is not None:
            return "Special:MyLanguage/" + name
        wiki, _, rest = name.partition(":")
        return f"{wiki}:Special:MyLanguage/{rest.strip()}"

    # a guess, and the wiki and page to ask about
    def better(self, name):
        if self.site == "https://www.wikidata.org" and re.fullmatch(r"(?:Q\d+|(?:Property:)?P\d+|(?:Lexeme:)?L\d+(?:-[FS]\d+)?)", name, re.I):
            return "", "", ""
        if self.site == "https://www.wikifunctions.org" and re.fullmatch(r"Z\d+", name):
            return "", "", ""
        if name.startswith(("#", ":")) or not name:
            return "", "", ""
        if name.startswith("../"):
            return None, "", ""
        if name.startswith("/"):
            return None, self.title and self.site, self.title + name.rstrip("/")
        space = self.space(name)
        if space is not None:
            if name.lower().replace("_", " ").startswith("special:mylanguage/") or space < 0 or space % 2 or space in (2, 6, 8, 10, 14, 828, 1198):
                return "", "", ""
            return "Special:MyLanguage/" + name if space == 12 else None, self.site, name
        wiki, _, rest = name.partition(":")
        allowed = others.get(wiki.strip().lower())
        first, colon, _ = rest.strip().partition(":")
        first = first.strip().lower().replace("_", " ")
        if allowed is None or not rest.strip() or (allowed and (not colon or first not in allowed.split())):
            return "", "", ""
        if colon and (first in ("special", "user", "file", "image", "template", "category", "mediawiki", "module", "phab") or first.endswith("talk") or first in ("w", "en", "phab")):
            return "", "", ""
        new = f"{wiki}:Special:MyLanguage/{rest.strip()}" if first == "help" and colon else None
        return new, wikis[wiki.strip().lower()], rest

    def links(self, u, view, templates):
        def in_template(at):
            return any(n.start <= u.start + at < n.end for n in templates)

        found = False
        for m in re.finditer(r"\[\[([^\[\]|\n\0\1{}<>]+)(\|[^\[\]]*)?\]\]", view):
            if in_template(m.start()):
                continue
            new, sure = self.target(m[1])
            label = m[2][1:] if m[2] else m[1].strip().lstrip(":")
            start, end = u.start + m.start(), u.start + m.end()
            label = self.text[start + 2 + len(m[1]) + 1:end - 2] if m[2] else label
            special = m[1].strip().lower().replace("_", " ")
            if new is None:
                self.add("link-lang", start, end, unit=u)
            elif new or "special:mylanguage/" in special:
                name = new or m[1].strip()
                edits = [(start, end, f"[[<tvar name={self.number(u)}>{name}</tvar>|{label}]]")] if label.strip() and "\0" not in m[0] else []
                self.add("link-known" if sure else "link-lang" if new else "link-target", start, end, edits, unit=u)
        for v in u.tvars:
            before = u.raw[:v.start]
            if before.endswith("[[") and re.match(r"\s*(?:\||\]\])", u.raw[v.end:]) and not re.search(r"[\[\]{}|<>\n]", v.value):
                new, sure = self.target(v.value)
                if new != "":
                    edits = [(u.start + v.value_start, u.start + v.value_end, new)] if new else []
                    self.add("link-known" if sure else "link-lang", u.start + v.start - 2, u.start + v.end, edits, unit=u, keep=True)
        for m in re.finditer(r"(?<!\[)\[((?:https?:)?//[^\s\[\]<>\"\0\1{}|]+)(?=[ \t\]])|(?<![\w/\[=\"'])(https?://[^\s\[\]<>\"\0\1{}|]+)", view):
            url = m[1] or m[2]
            if in_template(m.start()) or own_language.match(url):
                continue
            if m[2]:
                if view[m.end():m.end() + 1] in ("{", "\0", "\1") or view.startswith("<tvar", m.end()):
                    continue
                url = re.sub(r"[.,;:!?'।]+$", "", url)
                while url.endswith(")") and url.count(")") > url.count("("):
                    url = url[:-1]
            at = u.start + m.start(1 if m[1] else 2)
            self.add("url", at, at + len(url), [(at, at + len(url), f"<tvar name={self.number(u, 'url')}>{url}</tvar>")], unit=u)
        return found

    def around(self):
        if not self.page.has_tags or self.page.errors:
            return
        text = self.plain
        if self.page.units and not re.search(r"<languages\s*/?>", text, re.I) and not self.redirect:
            new = "<noinclude><languages /></noinclude>" if self.space(self.title) == 10 and self.title else "<languages />\n"
            self.add("languages", 0, 0, [(0, 0, new)])
        for m in re.finditer(r"^(={1,6})[ \t]*(<translate(?: nowrap)?>)(.*?)</translate>[ \t]*\1[ \t\0]*$", self.hidden, re.M):
            if self.in_code(m.start(2)):
                continue
            section = self.section(m.start(2))
            u = section.units[0] if section and len(section.units) == 1 and section.end == m.end(3) + len("</translate>") else None
            if u:
                new = f"{m[1]} {u.text.strip()} {m[1]}" + (f" <!--T:{u.id}-->" if u.id else "")
                self.add("heading-out", *m.span(), [(m.start(), m.end(), f"{section.open}\n{new}\n</translate>")], unit=u)
            else:
                self.add("heading-out", *m.span())
        for s in self.sections:
            if self.in_code(s.start):
                continue
            line = self.text.rfind("\n", 0, s.start) + 1
            m = re.match(r"[ \t]*(={1,6})[^=\n][^\n]*\1[ \t]*(?:<!--[^\n]*?-->)?[ \t]*(?=\n|\Z)", s.content)
            if m and s.units:
                alone = not self.text[line:s.start].strip()
                edits = [(s.start + len(s.open), s.start + len(s.open) + len(m[0]) - len(m[0].lstrip()), "\n")]
                if not s.content.endswith("\n"):
                    edits.append((s.end - 12, s.end - 12, "\n"))
                after = self.text[s.end:s.end + 1]
                if after and after != "\n":
                    edits.append((s.end, s.end, "\n"))
                self.add("heading-line", s.start, s.end, edits if alone else [], unit=s.units[0], keep=True)
            m = re.match(r"(<!--T:.*?-->[ \n])?([*#:;]+)[ \t]*(?=\S)", s.content)
            if m and s.inline and len(s.units) == 1 and not self.text[line:s.start].strip() and not s.units[0].error:
                u = s.units[0]
                body = u.text[len(m[2]):].strip()
                mark = f"<!--T:{u.id}--> " if u.id else ""
                self.add("list-in", s.start, s.end, [(s.start, s.end, f"{m[2]} {s.open}{mark}{body}</translate>")], unit=u)
        view = self.outside_view
        found = self.outside_nodes
        standalone = {n.start for n in scan.outer(found) if n.kind == "[["}
        for m in re.finditer(r"\[\[\s*([^\[\]|:\0]+:[^\[\]|{}\0]+)(\|[^\[\]]*)?\]\]", view):
            if self.space(m[1]) == 14:
                end = m.start(1) + len(m[1].rstrip())
                edits = [(end, end, "{{#translation:}}")] if m.start() in standalone and "\0" not in m[0] else []
                self.add("category", *m.span(), edits)
        self.outside(view, found)

    def outside(self, view, found):
        hidden = self.generated + self.records
        # check the caption and alt text even in examples
        for _, _, parts in self.examples:
            a, b = parts[0]
            file = self.space(view[a:b]) == 6
            if len(parts) > 1 or file:
                hidden.append((a, b))
            if file:
                for a, b in parts[1:]:
                    alt = re.match(r"\s*alt\s*=\s*", view[a:b], re.I)
                    if alt:
                        hidden.append((a, a + alt.end()))
                    elif scan.file_setting(view[a:b]):
                        hidden.append((a, b))
        for n in found:
            if n.kind != "[[":
                hidden.append((n.start, n.end))
                continue
            parts = n.parts()
            first = parts[0]
            name = view[first[0]:first[1]]
            space = self.space(name)
            if self.site == "https://www.mediawiki.org" and re.match(r"\s*\{\{\s*lm\s*\|", name, re.I):
                hidden.append(first)
                for a, b in parts[1:]:
                    alt = re.match(r"\s*alt\s*=", view[a:b], re.I)
                    if alt:
                        hidden.append((a, a + alt.end()))
                    elif scan.file_setting(view[a:b]):
                        hidden.append((a, b))
                continue
            target = name.strip().lstrip(":").replace("_", " ")
            user = re.fullmatch(r"(?:(?:[a-z-]+):)?(?:user(?: talk)?:|special:contributions/)([^|]+)", target, re.I)
            if len(parts) == 2:
                label = view[parts[1][0]:parts[1][1]].strip().replace("_", " ")
                if user and (label == user[1] or "user talk:" in target.lower() and label.lower() in ("talk", "discussion")):
                    hidden.append((n.start, n.end))
                    continue
                if space is None and label == target.partition(":")[2]:
                    hidden.append((n.start, n.end))
                    continue
                if label == re.sub(r"(^|:)Special:MyLanguage/", r"\1", target, flags=re.I) and "special:mylanguage/" in target.lower():
                    hidden.append((n.start, n.end))
                    continue
                api = re.search(r"(?:^|:)Special:ApiHelp/(?:query\+)?(.*)$", target, re.I)
                if api and label == api[1]:
                    hidden.append((n.start, n.end))
                    continue
            embedded = space in (6, 14) and not name.lstrip().startswith(":")
            if embedded or len(parts) == 1 and (space is None or space < 0 or space in (2, 3)):
                hidden.append((n.start, n.end))
            elif len(parts) > 1:
                hidden.append((n.start, first[1]))
        view = magic.sub(scan.blank, view)
        view = scan.hide_all(view, hidden)
        view = scan.hide_example_tags(view)
        view = re.sub(r"^\s*#\w+(?=\s*:?\s*\0)", scan.blank, view, flags=re.M) if self.redirect else view
        for start, end in scan.outside_lines(self.text, view, self.doc, self.vocabulary):
            self.add("outside", start, end)

    def files(self):
        if not self.page.has_tags or self.page.errors:
            return
        for n in scan.nodes(self.plain):
            if n.kind != "[[":
                continue
            parts = n.parts()
            if self.embed(self.plain[parts[0][0]:parts[0][1]]) != 6:
                continue
            inside = self.section(n.start)
            for a, b in parts[1:]:
                side = self.plain[a:b].strip().lower()
                if side in ("left", "right") and self.site == "https://meta.wikimedia.org":
                    self.add("side", a, b)
            if inside:
                continue
            for a, b in parts[1:]:
                start = a + len(self.plain[a:b]) - len(self.plain[a:b].lstrip())
                section = self.section(start)
                if not section or section.start != start or len(section.units) != 1 or section.end > b:
                    continue
                u = section.units[0]
                alt = re.fullmatch(r"alt\s*=\s*(.+)", u.text, re.I)
                if alt:
                    edits = []
                    if not self.plain[section.end:b].strip() and not re.search(r"[<>{}\[\]|]", alt[1]):
                        mark = f"<!--T:{u.id}--> " if u.id else ""
                        edits = [(start, section.end, f"alt=<translate nowrap>{mark}{alt[1]}</translate>")]
                    self.add("alt-in", start, section.end, edits, unit=u)
            caption = [(a, b) for a, b in parts[1:] if not scan.file_setting(self.plain[a:b])]
            if caption:
                a, b = caption[-1]
                words = self.plain[a:b]
                if not re.search(r"</?translate\b", words, re.I) and scan.has_words(re.sub(r"\{\{[^{}]*\}\}|<[^<>]*>|(?:https?:)?//[^\s\]]+", "", words)):
                    a, b = a + len(words) - len(words.lstrip()), b - (len(words) - len(words.rstrip()))
                    edits = [] if re.search(r"[\0<>{}]", words) else [(a, a, "<translate>"), (b, b, "</translate>")]
                    self.add("caption", a, b, edits)
            for a, b in parts[1:]:
                m = re.match(r"\s*alt\s*=\s*(.*\S)\s*$", self.plain[a:b], re.S | re.I)
                if m and "<" not in m[1] and "{{" not in m[1] and scan.has_words(m[1]):
                    edits = [] if "\0" in m[1] else [(a + m.start(1), a + m.start(1), "<translate nowrap>"), (a + m.end(1), a + m.end(1), "</translate>")]
                    self.add("alt", a, b, edits)

    def params(self):
        if self.page.errors:
            return
        view = self.outside_view
        found = self.outside_nodes
        for index, n in enumerate(found):
            if n.kind != "{{":
                continue
            parts = n.parts()
            name = view[parts[0][0]:parts[0][1]].strip()
            if name.lower() == "tnt" and not re.match(r"\s*Translations:", view[parts[1][0]:parts[1][1]] if len(parts) > 1 else "", re.I):
                self.add("tnt", n.start, n.end)
            first = bisect_right(self.starts, n.start)
            last = bisect_left(self.starts, n.end)
            if first == last or len(parts) == 1:
                continue
            if documentation.query_template.fullmatch(name):
                continue
            if name.startswith("#") or re.match(r"(?:safesubst:|subst:)?\s*#", name) or ":" in name and self.space(name) not in (0, 2, 4, 10, 12) or not name:
                continue
            # nested calls handle their own parameters
            end = index + 1
            while end < len(found) and found[end].start < n.end:
                end += 1
            children = scan.outer(found[index + 1:end])
            flat = scan.hide_all(view[n.start:n.end], [(c.start - n.start, c.end - n.start) for c in children])
            bare, numbered, hit, padded = [], False, False, False
            for a, b in parts[1:]:
                value = flat[a - n.start:b - n.start]
                if "=" in value:
                    numbered |= bool(re.match(r"\s*\d+\s*=", value))
                    continue
                bare.append(a)
                padded |= self.text[a:b] != self.text[a:b].strip()
                for j in range(bisect_left(self.starts, a), bisect_left(self.starts, b)):
                    s = self.sections[j]
                    if s.end <= b and not self.in_code(s.start) and not any(c.start < s.start < c.end for c in children):
                        hit = True
            if not hit:
                continue
            # named parameters trim leading and trailing whitespace
            edits = [] if numbered or padded else [(a, a, f"{i}=") for i, a in enumerate(bare, 1)]
            self.add("param", n.start, n.end, edits)

    def lists(self):
        if self.page.errors:
            return
        view = scan.hide_all(self.plain, self.queries + self.records + self.generated)
        for m in re.finditer(r"^(?:<translate(?: nowrap)?>)?([*#])[^\n]*(\n(?:[ \t]*\n)+)(?=(?:<translate(?: nowrap)?>)?\1)", view, re.M):
            a, b = m.span(2)
            first, second = self.section(a), self.section(b)
            edits = [(a, b, "\n")]
            if first and first is second:
                near = [u for u in first.units if u.end == a or u.start == b]
                if any(u.id or u.error for u in near):
                    edits = []
            self.add("list-gap", *m.span(), edits)

    def changes(self):
        now = {u.id for u in self.page.units if u.id}
        if not self.old:
            for u in self.page.units:
                if u.id:
                    self.add("marker-early", u.start, u.end, [self.no_marker(u)], unit=u, keep=True)
            return
        gone = {}
        for id_, u in self.old.items():
            if id_ not in now:
                gone.setdefault(u.shown(), []).append(id_)
        unmarked = Counter(u.shown() for u in self.page.units if not u.id)
        for u in self.page.units:
            if not u.id:
                ids = gone.get(u.shown())
                if ids and len(ids) == unmarked[u.shown()] == 1:
                    id_ = ids[0]
                    edits = [(u.start, u.end, parser.marked(u, id_))] if self.old[id_].text == u.text else []
                    self.add("marker-lost", u.start, u.end, edits, unit=u, keep=True)
            elif u.id not in self.old:
                self.add("marker-hand", u.start, u.end)
            elif len(u.text) > 40 and self.old[u.id].text != u.text and SequenceMatcher(None, self.old[u.id].shown()[:3000], u.shown()[:3000], False).ratio() < .4:
                self.add("changed-much", u.start, u.end)


def clean(u):
    return parser.swap(u.text, {u.text[v.start:v.end]: v.value for v in parser.tvars(u.text)})


def units(page, old):
    out = []
    for u in page.units:
        shown = u.shown()
        state, was = "new", ""
        if u.id and old is None:
            state = ""
        elif u.id and old and u.id in old:
            before = old[u.id]
            state = "same" if before.text == u.text else "variables" if before.shown() == shown else "changed"
            was = before.shown() if state == "changed" else ""
        out.append({"id": u.id, "text": shown, "state": state, "was": was, "nowrap": not u.wrap})
    now = {u.id for u in page.units}
    gone = [{"id": id_, "text": u.shown(), "state": "gone", "was": "", "nowrap": False} for id_, u in (old or {}).items() if id_ not in now]
    return out + gone


def blockers(issues):
    return Counter(i.key for i in issues if i.level in ("save", "mark") or i.key in ("split", "tvar-open", "tvar-end"))


def fix(text, everything=False, rounds=100, initial=None, **about):
    if initial is None:
        best = Checker(text, **about)
        issues = best.run()
    else:
        best, issues = initial
    refused = set()
    for _ in range(rounds):
        todo = [i for i in issues if i.edits and (everything or not i.touches()) and (i.key, text[i.start:i.end]) not in refused]
        if not todo:
            break
        before = blockers(issues)
        # retry fixes one at a time if the batch fails
        for some in [todo, *([i] for i in todo)] if len(todo) > 1 else [todo]:
            new = apply(text, some)
            if new != text and all(new.count(c) <= text.count(c) for c in ("\0", "\1")):
                after = Checker(new, **about)
                if not moved(best.page, after.page, everything, some):
                    left = after.run()
                    if blockers(left) <= before:
                        text, best, issues = new, after, left
                        break
            if len(some) == 1:
                refused.add((some[0].key, text[some[0].start:some[0].end]))
    if refused:
        issues = [copy(i) for i in issues]
    for i in issues:
        if (i.key, text[i.start:i.end]) in refused:
            i.edits = []
    return text, issues


# ]] before [[, or one without the other
def half_link(text):
    depth = 0
    text = re.sub(r"<(code|kbd|tt)\b[^<>]*>.*?</\1>", "", text, flags=re.S | re.I)
    for m in re.finditer(r"\[\[|\]\]", text):
        depth += 1 if m[0] == "[[" else -1
        if depth < 0:
            return True
    return depth > 0


# skip the whole fix if any edit overlaps
def apply(text, issues):
    edits, taken = [], []
    for issue in issues:
        spans = [(a, b) for a, b, _ in issue.edits]
        if any(a < d and c < b or a == c or b == d and (a == b or c == d) or a == b and a == d or c == d and c == b for a, b in spans for c, d in taken):
            continue
        taken += spans
        edits += issue.edits
    out, at = [], 0
    for a, b, words in sorted(edits, key=lambda e: e[0]):
        out.extend((text[at:a], words))
        at = b
    out.append(text[at:])
    return "".join(out)


def moved(before, after, everything=False, fixes=()):
    if before.units and not after.units:
        return True
    # only drop a marker when the history identifies a copy
    removed = {i.unit for i in fixes if i.key in ("marker-early", "marker-twice")}

    def marked(units):
        return Counter((u.id, None if everything else u.shown()) for u in units if u.id and not u.error and u not in removed)

    return bool(marked(before.units) - marked(after.units))
