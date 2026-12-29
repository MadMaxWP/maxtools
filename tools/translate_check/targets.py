import time

import requests

from core import wiki
from core.errors import Problem

most = 200
keep = 86400
seen = {}


# {(site, title): True if the page can be translated}, titles that could not be checked are left out
def find(asked, site):
    now = time.time()
    if len(seen) > 20000:
        seen.clear()
    # links of the same wiki come first
    todo = {}
    fresh = [k for k in asked if now - seen.get(k, (None, 0))[1] > keep]
    for where, title in sorted(fresh, key=lambda k: (k[0] != site, k))[:most]:
        todo.setdefault(where, []).append(title)
    for where, titles in todo.items():
        for i in range(0, len(titles), 50):
            try:
                seen.update({(where, title): (found, now) for title, found in look(where, titles[i:i + 50]).items()})
            except (Problem, requests.RequestException, KeyError, ValueError):
                break
    return {k: seen[k][0] for k in asked if k in seen}


# a marked page always has a copy in its own language, like Help:Contents/en
def look(site, titles):
    query = wiki.api(site, prop="info", redirects=1, titles="|".join(titles))["query"]
    names = {n["from"]: n["to"] for n in query.get("normalized", [])}
    moved = {r["from"]: r["to"] for r in query.get("redirects", [])}
    pages = {p["title"]: p for p in query.get("pages", [])}
    copies = {}
    for title in titles:
        name = names.get(title, title)
        for _ in range(3):
            name = moved.get(name, name)
        page = pages.get(name, {"missing": True})
        if not page.get("missing") and not page.get("invalid") and page.get("pagelanguage"):
            copies[title] = f"{name}/{page['pagelanguage']}"
    there = set()
    if copies:
        query = wiki.api(site, titles="|".join(sorted(set(copies.values()))))["query"]
        there = {p["title"] for p in query["pages"] if not p.get("missing") and not p.get("invalid")}
    return {title: copies.get(title) in there for title in titles}
