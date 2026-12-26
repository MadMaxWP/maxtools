from datetime import datetime, timedelta

import mwparserfromhell
import requests

from core import wiki
from core.errors import Problem
from core.wikitext import pieces

title = "PROD summary"
about = "Articles proposed for deletion."
where = "English Wikipedia"
login = True
fields = ()
keep = 300

# template: (name, days until it's deleted)
templates = {"proposed deletion/dated": ("PROD", 7), "prod blp/dated": ("BLP PROD", 7), "prod llm/dated": ("LLM PROD", 5)}


# the prod tag of an article, or nothing
def read(page, text):
    tags = [t for t in mwparserfromhell.parse(text).filter_templates() if kind_of(t) in templates]
    if not tags:
        return None
    kind, days = templates[kind_of(tags[0])]
    value = {name: str(tags[0].get(name).value).strip() if tags[0].has(name) else "" for name in ("concern", "timestamp", "nom")}
    try:
        since = datetime.strptime(value["timestamp"], "%Y%m%d%H%M%S")
    except ValueError:
        since = None
    parts = pieces(value["concern"], page)
    return {
        "title": page, "kind": kind, "parts": parts, "reason": "".join(words for words, _ in parts), "by": value["nom"], "tags": len(tags),
        "since": wiki.iso(since), "until": wiki.iso(since and since + timedelta(days=days)),
    }


def kind_of(template):
    return str(template.name).strip().replace("_", " ").lower()


def run(args):
    titles = [m["title"] for part in wiki.api_all(
        wiki.enwiki, list="categorymembers", cmtitle="Category:All articles proposed for deletion", cmlimit="max", cmnamespace=0,
    ) for m in part["categorymembers"]]
    texts = wiki.texts(wiki.enwiki, titles)
    try:
        short = wiki.short_descriptions(titles)
    except (requests.RequestException, Problem):
        short = {}  # the list is still useful without them
    found = {page: read(page, texts.get(page, "")) for page in titles}
    rows = [{**tag, "short": short.get(page, "")} for page, tag in found.items() if tag]
    return {"rows": sorted(rows, key=lambda r: r["since"]), "odd": [page for page, tag in found.items() if not tag]}
