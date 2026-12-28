"""Run with PYTHONPATH=. python tests/check_translate_export.py meta_pages.zip"""

import argparse
import re
from collections import Counter
from zipfile import ZipFile

from tools.translate_check import page, parser, tool


def pages(path):
    seen = set()
    with ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".txt"):
                continue
            data = archive.read(name).decode("utf-8-sig").replace("\r\n", "\n")
            for part in re.split(r"\n\n-{35}\n\n(?=Title: )", data):
                head, sep, text = part.partition("\n\n")
                if not sep or not head.startswith("Title: "):
                    raise ValueError(f"unexpected page header in {name}")
                title = head[7:]
                if not title or title in seen:
                    raise ValueError(f"empty or duplicate title in {name}: {title}")
                seen.add(title)
                yield title, text
    if not seen:
        raise ValueError("no pages found")


def verify(title, source, site, result):
    before = parser.Page(source)

    def markers(parsed, mode):
        return Counter((u.id, u.shown() if mode == "fixed" else "") for u in parsed.units if u.id and not u.error)

    for mode in ("fixed", "all"):
        text = (result[mode] or result["fixed"])["text"]
        after = parser.Page(text)
        problems = []
        if Counter(k for k, *_ in after.errors) - Counter(k for k, *_ in before.errors):
            problems.append("new parse errors")
        if any(text.count(c) > source.count(c) for c in ("\0", "\1")):
            problems.append("mask in output")
        if markers(before, mode) - markers(after, mode):
            problems.append("marked unit changed or disappeared")
        if text != source:
            again, _ = page.fix(text, everything=mode == "all", title=title, site=site, spaces=tool.spaces[site]["names"])
            if again != text:
                problems.append("second pass changed the result")
        if problems:
            raise AssertionError(f"{title} ({mode}): {', '.join(problems)}")
    return len(before.units)


def meta_spaces():
    names = {"meta": 4, "meta talk": 5, "image talk": 7, "r": 202}
    for key, number in (("grants", 200), ("research", 202), ("iberocoop", 206), ("schema", 470),
                        ("config", 482), ("timedtext", 710), ("cnbanner", 866), ("event", 1728)):
        names[key], names[key + " talk"] = number, number + 1
    return names


def main():
    args = argparse.ArgumentParser(description="Check a Meta export offline.")
    args.add_argument("zip")
    path = args.parse_args().zip
    site = tool.sites["meta"]
    tool.spaces[site] = {"names": meta_spaces()}
    counts = Counter()
    for title, source in pages(path):
        result = tool.check(source, title, site, None)
        counts["units"] += verify(title, source, site, result)
        counts["pages"] += 1
        counts["findings"] += sum(len(r["places"]) + r.get("more", 0) for r in result["issues"])
        counts["default edits"] += result["fixed"]["text"] != source
        counts["different opt-in results"] += bool(result["all"] and result["all"]["text"] != result["fixed"]["text"])
    for label, count in counts.items():
        print(f"{label}: {count}")


if __name__ == "__main__":
    main()
