import re

from tools.translate_check import page, parser, scan


def run(text, **about):
    checker = page.Checker(text, **about)
    if checker.redirect or checker.page.has_tags or re.search(r"<\s*/?\s*translate\b", checker.plain, re.I):
        return text, checker.run()
    plain = checker.plain
    found = scan.nodes(plain)
    solid = [(n.start, n.end) for n in scan.outer(found)]
    hidden = [m.span() for m in scan.comment.finditer(checker.hidden)] + [m.span() for m in scan.code.finditer(checker.hidden)]
    hidden += [m.span() for m in parser.nowiki.finditer(text)]
    hidden += [m.span() for m in scan.gallery.finditer(plain)] + checker.generated
    # keep multiline templates and files together
    lines = list(plain)
    for a, b in solid + hidden:
        for i in range(a, b):
            if lines[i] == "\n":
                lines[i] = "\0"
    lines = "".join(lines).split("\n")
    plain = scan.hide_all(plain, hidden)
    view = scan.hide_all(plain, [(n.start, n.end) for n in found if n.kind != "[[" or checker.space(plain[n.start + 2:n.end - 2]) in (6, 14) and not plain[n.start + 2:].lstrip().startswith(":")])
    view = scan.hide_example_tags(view)
    if checker.examples:
        view = scan.hide_all(view, [(a, b) for a, b, _ in checker.examples])
    view = page.magic.sub(scan.blank, re.sub(r"<[^<>]*>|(?:https?:)?//[^\s\]]+", scan.blank, view))
    keep = whole(lines, view)
    out, block, at, depth = [], [], 0, 0

    # leave blank lines outside the tags
    def trim():
        n = len(block)
        while block and not block[-1].strip():
            block.pop()
        return n - len(block)

    def close():
        if block:
            body = "\n".join(block)
            out.append(f"<translate>\n{body}\n</translate>")
        block.clear()

    for n, line in enumerate(lines):
        real, words = text[at:at + len(line)], view[at:at + len(line)]
        start = line.lstrip(" \t:")
        if start.startswith("{|") or depth and start[:1] in ("|", "!"):
            blanks = trim()
            close()
            out += [""] * blanks
        if start.startswith("{|"):
            depth += 1
            out.append(real)
        elif depth and start.startswith("|}"):
            depth -= 1
            out.append(real)
        elif depth and start[:1] in ("|", "!"):
            out.append(real if start.startswith("|-") else cells(real, line, words))
        elif not line.strip():
            if block:
                block.append(real)
            else:
                out.append(real)
        elif not scan.has_words(words) and n not in keep:
            blanks = trim()
            close()
            out += [""] * blanks + [real]
        else:
            before, after = edges(line)
            if before or after:
                blanks = trim()
                if before:
                    close()
                    out += [""] * blanks
                    out.append(real[:before] + "<translate>" + real[before:len(real) - after] + "</translate>" + real[len(real) - after:])
                else:
                    block += [""] * blanks + [real[:len(real) - after]]
                    close()
                    out[-1] += "\n" + real[len(real) - after:]
            else:
                block.append(real)
        at += len(line) + 1
    blanks = trim()
    close()
    out += [""] * blanks
    tagged = "\n".join(out)
    if parser.Page(tagged).errors:
        return text, checker.run()
    return page.fix(tagged, everything=True, **about)


# keep punctuation and list markers with their text
def whole(lines, view):
    found, at, run = set(), 0, []

    def done():
        if any(words for _, words in run):
            found.update(i for i, words in run if not words)
        run.clear()

    kind = ""
    for i, line in enumerate(lines):
        words = view[at:at + len(line)]
        at += len(line) + 1
        rest = re.sub(r"<[^<>]*>", "", words).strip("\0 \t")
        now = "list" if re.match(r"[*#:;]", line) and not line.lstrip(":").startswith("{|") else "text" if rest and not re.match(r"[={|!]|-{4}", line.lstrip()) else ""
        if now != kind:
            done()
        kind = now
        if now:
            run.append((i, scan.has_words(words)))
    done()
    return found


def loose(line):
    return bool(scan.loose_tags(line))


# leave tags spanning multiple lines outside the unit
def edges(line):
    if not loose(line):
        return 0, 0
    before = re.match(r"(?:\s*<[^<>]+>)+\s*", line)
    after = re.search(r"\s*(?:<[^<>]+>\s*)+$", line)
    before = before.end() if before and scan.loose_tags(before[0]) else 0
    after = len(line) - after.start() if after and scan.loose_tags(after[0]) else 0
    middle = line[before:len(line) - after]
    if loose(middle):
        return 0, 0
    return before, after


def cells(real, line, words):
    nodes = scan.hide_all(line, [(n.start, n.end) for n in scan.outer(scan.nodes(line))])
    lead = re.match(r"[ \t]*(?:\|\+|[|!])", line).end()
    cuts = [m.span() for m in re.compile(r"\|\||!!" if line.lstrip().startswith("!") else r"\|\|").finditer(nodes, lead)]
    out, at = real[:lead], lead
    for a, b in [*cuts, (len(line), len(line))]:
        style = re.compile(r"[^|]*\|").match(nodes, at, a)
        start = style.end() if style else at
        cell = real[start:a]
        inner = cell.strip()
        lost = scan.loose_tags(line[start:a])
        out += real[at:start]
        if inner and scan.has_words(words[start:a]) and not lost:
            pad = len(cell) - len(cell.lstrip())
            out += cell[:pad] + "<translate>" + inner + "</translate>" + cell[pad + len(inner):]
        else:
            out += cell
        out += real[a:b]
        at = b
    return out
