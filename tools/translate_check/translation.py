import re
import unicodedata

from tools.translate_check import parser, scan

# level, title, what to do
rules = {
    "missing": ("bad", "Variable is missing", "Add {} where it belongs. The wiki puts a link, a name or a number there."),
    "changed": ("bad", "Variable was changed", "Write {} exactly like in the source, with the same letters and digits and without a space."),
    "tag": ("bad", "Tag that does not belong here", "Readers see it as text. Use only the short form like $1."),
    "bracket": ("bad", "Brackets are not closed", "Check {}. The wiki marks such a translation as outdated."),
    "html": ("bad", "HTML tag is not closed", "Check {}."),
    "heading": ("bad", "Not a heading any more", "Use the same = signs as the source."),
    "list": ("bad", "The list is different", "Every line starts with the same * # : ; as in the source."),
    "outdated": ("bad", "The source changed after this", "Compare it with the new source and update it."),
    "quotes": ("tip", "Bold or italic is different", "Check the '' and '''."),
    "extra": ("tip", "Variable that is not in the source", "{} is shown as it is."),
    "links": ("tip", "Links are missing", "The source has more links."),
    "same": ("tip", "Same as the source", "It looks like it was not translated."),
}
name = re.compile(r"\$[\w-]+")


def digits(text):
    return "".join(str(unicodedata.digit(c)) if unicodedata.digit(c, None) is not None else unicodedata.normalize("NFKC", c) for c in text)


# names: variables of the unit if they are known
def check(source, text, names=None):
    found = []

    def add(key, word=""):
        found.append((key, word))

    known = {"$" + n for n in names} if names is not None else set(name.findall(source))
    # the longest first, so that $1 is not found in $10
    signs = {k: f"\1{i}\2" for i, k in enumerate(sorted(known))}
    a, b = parser.swap(source, signs), parser.swap(text, signs)
    lost = [k for k in sorted(known) if signs[k] in a and signs[k] not in b]
    other = re.sub(r"\$\s+(?=\w)", "$", digits(text))
    wrong = [k for k in lost if signs[k] in parser.swap(other, signs)]
    if wrong:
        add("changed", ", ".join(wrong))
    if len(wrong) < len(lost):
        add("missing", ", ".join(k for k in lost if k not in wrong))
    here, there = {m for m in name.findall(b)}, {m for m in name.findall(a)}
    extra = sorted(here - there - known)
    if extra and not wrong:
        add("extra", ", ".join(extra))
    if re.search(r"</?(?:translate|tvar)\b|<tvar\||<!--T:", text, re.I) and not re.search(r"</?(?:translate|tvar)\b|<!--T:", source, re.I):
        add("tag")
    odd = [x + y for x, y in ("{}", "[]", "()") if source.count(x) == source.count(y) and text.count(x) != text.count(y)]
    odd += [x + y for x, y in (("[[", "]]"), ("{{", "}}")) if x[0] + y[0] not in odd and source.count(x) == source.count(y) and text.count(x) != text.count(y)]
    if odd:
        add("bracket", " and ".join(odd))
    if not scan.loose_tags(source):
        loose = sorted({f"<{m[2].lower()}>" for m in scan.loose_tags(text)})
        if loose:
            add("html", " and ".join(loose))
    m = parser.heading.match(source)
    if m:
        n = parser.heading.match(text)
        if not n or n[1] != m[1]:
            add("heading")
    else:
        signs = [[x[0] for x in re.findall(r"^([*#:;]+)()", t, re.M)] for t in (source, text)]
        if signs[0] != signs[1]:
            add("list")
    if not scan.loose_quotes(source) and scan.loose_quotes(text):
        add("quotes")
    if text.count("[[") < source.count("[[") and not odd:
        add("links")
    if text.strip() == source.strip() and len(re.findall(r"[^\W\d_]{2,}", re.sub(r"\$[\w-]+|\{\{[^{}]*\}\}|<[^<>]*>", "", source))) > 3:
        add("same")
    return found
