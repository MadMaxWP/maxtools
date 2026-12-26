import re
from datetime import datetime, timedelta

import mwparserfromhell

from core import wiki

title = "PROD summary"
about = "Articles proposed for deletion on English Wikipedia."
login = True

# template: (name, days until it's deleted)
templates = {"proposed deletion/dated": ("PROD", 7), "prod blp/dated": ("BLP PROD", 7), "prod llm/dated": ("LLM PROD", 5)}


def value(template, name):
    return re.sub(r"\s+", " ", str(template.get(name).value)).strip() if template.has(name) else ""


def run(args):
    titles = [m["title"] for part in wiki.api_all(
        wiki.enwiki, list="categorymembers", cmtitle="Category:All articles proposed for deletion", cmlimit="max", cmnamespace=0,
    ) for m in part["categorymembers"]]
    rows = []
    for page, text in wiki.texts(wiki.enwiki, titles).items():
        for t in mwparserfromhell.parse(text).filter_templates():
            kind, days = templates.get(str(t.name).strip().replace("_", " ").lower(), ("", 0))
            if not kind:
                continue
            try:
                since = datetime.strptime(value(t, "timestamp"), "%Y%m%d%H%M%S")
            except ValueError:
                since = None
            rows.append({
                "title": page, "reason": value(t, "concern"), "kind": kind, "since": wiki.iso(since),
                "until": wiki.iso(since and since + timedelta(days=days)),
            })
            break
    return {"rows": sorted(rows, key=lambda r: r["since"])}
