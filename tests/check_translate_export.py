"""Run with PYTHONPATH=. python tests/check_translate_export.py meta_pages.zip"""

import argparse
import csv
import io
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

from tools.translate_check import page, parser, tool


def pages(path):
    seen = set()
    with ZipFile(path) as archive:
        index = {}
        if "index.csv" in archive.namelist():
            for row in csv.DictReader(io.StringIO(archive.read("index.csv").decode("utf-8-sig"))):
                index[row["file"], row["title"]] = row
        for name in sorted(archive.namelist()):
            if not name.endswith(".txt"):
                continue
            data = archive.read(name).decode("utf-8-sig").replace("\r\n", "\n")
            for part in re.split(r"\n\n-{35}\n\n(?=Title: )", data):
                head, sep, text = part.partition("\n\n")
                if not sep or not head.startswith("Title: "):
                    raise ValueError(f"unexpected page header in {name}")
                title = head[7:]
                site, wiki, marked = tool.sites["meta"], "metawiki", False
                if index:
                    row = index[name, title]
                    site = "https://" + urlsplit(row["permalink"]).netloc
                    wiki = row["wiki"]
                    if site not in tool.sites.values() or not re.fullmatch(r"[a-z0-9_-]+", wiki):
                        raise ValueError(f"unexpected wiki in {name}")
                    marked = row["status"] == "marked" and row["marked_revision"] == row["exported_revision"]
                if not title or (site, title) in seen:
                    raise ValueError(f"empty or duplicate title in {name}: {title}")
                seen.add((site, title))
                yield site, wiki, title, text, marked
    if index and len(seen) != len(index):
        raise ValueError("page count differs from index.csv")
    if not seen:
        raise ValueError("no pages found")


def verify(title, source, site, result, old=None):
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
            info = tool.spaces[site]
            again, _ = page.fix(text, everything=mode == "all", title=title, site=site, old=old,
                                spaces=info["names"], vocabulary=info.get("vocabulary", ((), ())))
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
    args = argparse.ArgumentParser(description="Check a Meta or multi-wiki export offline.")
    args.add_argument("zip")
    args.add_argument("--siteinfo", type=Path, help="directory of optional siteinfo responses, e.g. mediawikiwiki.json")
    options = args.parse_args()
    counts = Counter()
    for site, wiki, title, source, marked in pages(options.zip):
        if site not in tool.spaces:
            if options.siteinfo:
                query = json.loads((options.siteinfo / (wiki + ".json")).read_text(encoding="utf-8"))["query"]
                tool.spaces[site] = {"names": tool.read_spaces(query), "vocabulary": tool.read_vocabulary(query)}
            else:
                tool.spaces[site] = {"names": meta_spaces() if site == tool.sites["meta"] else {}}
        old = None
        if marked:
            parsed = parser.Page(source)
            ids = [u.id for u in parsed.units if u.id]
            if ids and not parsed.errors and len(ids) == len(set(ids)):
                old = {u.id: u for u in parsed.units if u.id}
        result = tool.check(source, title, site, old)
        counts["units"] += verify(title, source, site, result, old)
        counts["pages"] += 1
        counts["findings"] += sum(len(r["places"]) + r.get("more", 0) for r in result["issues"])
        counts["default edits"] += result["fixed"]["text"] != source
        counts["different opt-in results"] += bool(result["all"] and result["all"]["text"] != result["fixed"]["text"])
    for label, count in counts.items():
        print(f"{label}: {count}")


if __name__ == "__main__":
    main()
