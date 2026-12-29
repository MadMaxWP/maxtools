import re

# see the readme for the original parser and its license
tag = re.compile(r"<translate(?: nowrap)?>")
pair = re.compile(r"(<translate(?: nowrap)?>)(.*?)</translate>", re.S)
nowiki = re.compile(r"<nowiki>.*?</nowiki>", re.S)
gaps = re.compile(r"^\s*|\s*\n\n\s*|\s*$", re.A)
marker = re.compile(r"<!--T:(.*?)-->")
first = re.compile(r"\A<!--T:(.*?)-->[ \n]")
last = re.compile(r"\s*<!--T:(.*?)-->$", re.M | re.A)
heading = re.compile(r"\A(={1,6})[ \t]*(.+?)[ \t]*\1\s*$", re.A)
old_tvar = re.compile(r"<tvar\|([^>]+)>(.*?)</>", re.S)
new_tvar = re.compile(r"""<tvar\s+name\s*=\s*(?:'([^']*)'|"([^"]*)"|([^"'\s>]*))\s*>(.*?)</tvar\s*>""", re.S | re.I)
title_id = "Page display title"


class Tvar:
    def __init__(self, m, name, value, old):
        self.start, self.end = m.span()
        self.name, self.value, self.old = name, m[value], old
        self.value_start, self.value_end = m.span(value)


class Unit:
    def __init__(self, raw, start, inline, wrap):
        self.raw, self.start, self.end, self.inline, self.wrap = raw, start, start + len(raw), inline, wrap
        self.id, self.text, self.error, self.tvars = "", raw, "", tvars(raw)
        found = marker.findall(raw)
        if len(found) > 1:
            self.error = "marker-many"
        elif found:
            self.id = found[0].strip(" \n\r\t\v\0")
            if not self.id:
                self.error = "marker-empty"
                return
            self.text = last.sub("", first.sub("", raw))
            if marker.search(self.text):
                self.error = "marker-place"
            elif not self.text.strip(" \n\r\t\v\0"):
                self.error = "marker-alone"
        # the wiki gives new units a temporary id of -1
        if self.id == "-1":
            self.id = ""

    def shown(self):
        return swap(self.text, {self.text[v.start:v.end]: "$" + v.name for v in tvars(self.text)})

    def is_heading(self):
        return bool(heading.match(self.text))


class Section:
    def __init__(self, m):
        self.start, self.end = m.span()
        self.open, self.content = m[1], m[2]
        self.inner = m.start(2)
        self.units = []


class Page:
    def __init__(self, text):
        self.text, self.sections, self.units, self.errors = text, [], [], []
        self.hidden = hidden = hide(text)
        self.has_tags = bool(re.search(r"</?translate[ >]", hidden))
        rest = list(hidden)
        for m in pair.finditer(hidden):
            section = Section(m)
            rest[m.start():m.end()] = "\0" * (m.end() - m.start())
            nested = tag.search(m[2])
            if nested:
                self.errors.append(("nested", m.start(2) + nested.start(), m.start(2) + nested.end()))
                continue
            content = text[section.inner:section.inner + len(section.content)]
            section.content, section.inline = content, "\n" not in content
            for start, end in pieces(content):
                unit = Unit(content[start:end], section.inner + start, "\n" not in content, section.open == "<translate>")
                unit.section = section
                section.units.append(unit)
                if unit.error:
                    self.errors.append((unit.error, unit.start, unit.end))
            self.sections.append(section)
            self.units += section.units
        rest = "".join(rest)
        self.errors += [("open", *m.span()) for m in tag.finditer(rest)]
        self.errors += [("close", *m.span()) for m in re.finditer("</translate>", rest)]


# match the longest key first and never scan replacements again
def swap(text, names):
    names = {k: v for k, v in names.items() if k}
    if not names:
        return text
    return re.sub("|".join(re.escape(k) for k in sorted(names, key=len, reverse=True)), lambda m: names[m[0]], text)


# only nowiki hides translate tags from the parser
def hide(text):
    if not any("<nowiki>" in m[0][8:] for m in nowiki.finditer(text)):
        return nowiki.sub(lambda m: "\0" * len(m[0]), text)
    # the wiki hides every copy of a match before it looks for the next one
    while m := nowiki.search(text):
        text = text.replace(m[0], "\0" * len(m[0]))
    return text


def pieces(text):
    at = 0
    for m in gaps.finditer(text):
        if text[at:m.start()].strip(" \n\r\t\v\0"):
            yield at, m.start()
        at = max(at, m.end())
    if text[at:].strip(" \n\r\t\v\0"):
        yield at, len(text)


def tvars(text):
    found = [Tvar(m, m[1], 2, True) for m in old_tvar.finditer(text)]
    return found + [Tvar(m, (m[1] or "") + (m[2] or "") + (m[3] or ""), 4, False) for m in new_tvar.finditer(text)]


def marked(unit, id_):
    if unit.is_heading():
        return f"{unit.text} <!--T:{id_}-->"
    return f"<!--T:{id_}-->" + (" " if unit.inline else "\n") + unit.text
