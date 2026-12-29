import re

from tools.translate_check import documentation

codes = "pre|syntaxhighlight|source|math|chem|score|timeline|graph|mapframe|maplink|templatedata"
# a comment in a code sample is part of the sample
block = re.compile(rf"""<!--.*?(?:-->|\Z)|<({codes})(?=[\s>])(?:[^<>"']|"[^"]*"|'[^']*')*(?<!/)>.*?</\1\s*>""", re.S | re.I)
runs = re.compile(r"\{{2,}|\}{2,}|\[\[+|\]\]+|\|")
html = re.compile(r"<(/?)([a-z][a-z0-9]*)\b[^<>]*?(/?)>", re.I)
shown_tvar = re.compile(r"<tvar\s+name\s*=[^<>]*>(?:<nowiki>)?[^<>]*&lt;/tvar\s*(?:>|&gt;)(?:</nowiki>)?", re.I)
gallery = re.compile(r"<gallery\b[^<>]*>(.*?)</gallery\s*>", re.I | re.S)
gallery_file = re.compile(r"^[ \t]*(?:file:|image:)?[^|\n<>]+\.[a-z0-9]{2,8}[ \t]*(?=\||$)", re.M | re.I)
gallery_option = re.compile(r"\|[ \t]*(?:link|lang|class|page|start|end|thumbtime)[ \t]*=[^|\n]*|\|[ \t]*alt[ \t]*=", re.I)
signature = re.compile(r"\([|\s\0]*\)\s*\d{1,2}:\d\d, [0-9]{1,2} [A-Za-z]+ \d{4} \(UTC\)")
babel = re.compile(r"[a-z]{2,3}(?:-[a-z]{2,8})*-(?:N|\d(?:\.\d)?)(?:\s*,\s*[a-z]{2,3}(?:-[a-z]{2,8})*-(?:N|\d(?:\.\d)?))*")
paired = {
    "abbr", "b", "bdi", "bdo", "big", "blockquote", "center", "cite", "code", "del", "div", "em", "font", "gallery", "i", "includeonly",
    "ins", "kbd", "noinclude", "onlyinclude", "poem", "ref", "s", "samp", "section", "small", "span", "strike", "strong", "sub", "sup",
    "table", "tt", "u", "ul", "ol", "dl", "var",
}
# the last unrecognized file option is the caption
file_option = re.compile(r"(?:\d*x?\d+\s*px|thumb|thumbnail|frame|framed|frameless|border|left|right|center|centre|none|baseline|middle|sub|super|top|text-top|bottom|text-bottom|upright|muted|loop|noicon)|(?:thumb|thumbnail|upright|alt|link|lang|page|class|style|start|end|thumbtime|muted|loop)\s*=.*", re.S | re.I)


def file_setting(value):
    value = value.strip()
    if not value or file_option.fullmatch(value):
        return True
    if value.startswith("{{"):
        return any(n.start == 0 and n.end == len(value) for n in nodes(value))
    return False


def blank(m):
    return "\0" * len(m[0])


# start, end and name of comments and code, comments have no name
def blocks(hidden):
    return [(m.start(), m.end(), (m[1] or "").lower()) for m in block.finditer(hidden)]


class Node:
    def __init__(self, kind, start, end, pipes):
        self.kind, self.start, self.end, self.pipes = kind, start, end, pipes

    def parts(self):
        size = 3 if self.kind == "{{{" else 2
        cuts = [self.start + size - 1, *self.pipes, self.end - size]
        return [(a + 1, b) for a, b in zip(cuts, cuts[1:])]


def nodes(text):
    stack, found = [], []
    for m in runs.finditer(text):
        sign, n = m[0][0], len(m[0])
        if sign == "|":
            if stack:
                stack[-1][3].append(m.start())
        elif sign in "{[":
            stack.append([sign, m.start(), n if sign == "{" else 2, []])
            if sign == "[":
                stack[-1][1] = m.end() - 2
        else:
            at = m.start()
            while n >= 2 and stack and stack[-1][0] == ("{" if sign == "}" else "["):
                top = stack[-1]
                k = 3 if sign == "}" and n >= 3 and top[2] >= 3 else 2
                start = top[1] + top[2] - k
                found.append(Node("[[" if sign == "]" else "{" * k, start, at + k, top[3]))
                top[2], top[3] = top[2] - k, []
                at, n = at + k, n - k
                if top[2] < 2:
                    stack.pop()
    return sorted(found, key=lambda x: (x.start, -x.end))


def outer(found):
    end, top = -1, []
    for x in found:
        if x.start >= end:
            top.append(x)
            end = x.end
    return top


# pad the escaped brackets to keep pipe positions intact
def example_links(text):
    if "[<" not in text:
        return []
    starts = {}

    def opening(m):
        starts[m.end() - 2] = m.start()
        return "\0" * (len(m[0]) - 2) + "[["

    view = re.sub(r"\[<nowiki\s*/>\[", opening, text, flags=re.I)
    if not starts:
        return []
    return [(starts[n.start], n.end, n.parts()) for n in nodes(view) if n.start in starts]


# a nowiki tag can split the tag name itself
def hide_example_tags(text):
    text = re.sub(r"<nowiki\s*/>", blank, text, flags=re.I)
    return re.sub(r"&lt;/?(?:translate|tvar)\b[^<>&\n]*(?:&gt;|>)", blank, text, flags=re.I)


def hide_all(text, spans):
    if not spans:
        return text
    text = list(text)
    for start, end in spans:
        text[start:end] = "\0" * (end - start)
    return "".join(text)


def generated_ranges(text, found):
    start = None
    for n in outer(found):
        if n.kind != "{{":
            continue
        a, b = n.parts()[0]
        name = " ".join(text[a:b].lower().replace("_", " ").split()).removeprefix("template:")
        if name == "wikidata list":
            start = n.end
        elif name == "wikidata list end" and start is not None:
            yield start, n.start
            start = None


def outside_lines(source, view, doc="", vocabulary=((), ())):
    # count masked newlines when reporting source lines
    chars = list(view)
    for m in re.finditer("\n", source):
        chars[m.start()] = "\n"
    view = "".join(chars)
    hidden = list(documentation.input_settings(view))
    for g in gallery.finditer(view):
        for pattern in (gallery_file, gallery_option):
            hidden.extend(m.span() for m in pattern.finditer(view, g.start(1), g.end(1)))
    view = hide_all(view, hidden)
    view = re.sub(r"<(code|kbd|samp)\b[^<>\n]*>[^<\n]*</\1>", blank, view, flags=re.I)
    view = re.sub(r"<[^<>\n]*>|</?[a-zA-Z][\w-]*\s[^<>]*>|&(?:[a-zA-Z]+|#x[\da-fA-F]+|#\d+);", lambda m: re.sub(r"[^\n]", "\0", m[0]), view)
    view = re.sub(r"(?:https?:)?//[^\s\]]+|(?<![\w.+-])[\w.+-]+@[\w.-]+\.\w+", blank, view)
    view = re.sub(r"^[ \t:]*(?:\{\||\|-).*$", blank, view, flags=re.M)
    view = re.sub(r"""^[ \t]*\|[ \t]*data-sort-value=["']([A-Z]{2,3})["'][ \t]*\|[ \t]*\1[ \t]*$""", blank, view, flags=re.M)
    view = re.sub(r"(?:^|(?<=\|\|)|(?<=!!))[ \t]*[|!]?[ \t\0]*(?:style|scope|width|height|align|valign|class|id|rowspan|colspan|data-[\w-]+)[ \t]*=[^|\n]*\|(?!\|)", blank, view, flags=re.M | re.I)
    literals = documentation.Literals(source, doc, vocabulary)
    at = 0
    for line in view.split("\n"):
        raw = source[at:at + len(line)]
        if re.search(r"\[\[\s*:?(?:user(?: talk)?:|special:contributions/)", raw, re.I):
            line = signature.sub(blank, line)
        words = line.strip("\0 \t|!")
        if not literals.row(raw, line) and words and not (line.lstrip().startswith("|") and babel.fullmatch(words)):
            if re.search(r"[^\W\d_]{2,}|[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]|[^\W\d_][\u0900-\u0903\u093a-\u094f]", words):
                yield at, at + len(line)
        at += len(line) + 1


def loose_tags(text):
    opened, loose = [], []
    for m in html.finditer(text):
        name = m[2].lower()
        if name not in paired or m[3]:
            continue
        if not m[1]:
            opened.append(m)
        elif opened and opened[-1][2].lower() == name:
            opened.pop()
        else:
            loose.append(m)
    return loose + opened


def loose_quotes(text):
    for line in text.split("\n"):
        i = b = 0
        for m in re.finditer("'{2,}", line):
            n = len(m[0])
            i, b = i + (n == 2 or n >= 5), b + (n != 2)
        if i % 2 or b % 2:
            return True
    return False


def has_words(text):
    return bool(re.search(r"[^\W\d_]", text))
