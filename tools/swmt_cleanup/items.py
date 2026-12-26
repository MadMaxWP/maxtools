import re
from collections import defaultdict

import pymysql
import requests

from core import db, wiki
from core.errors import Problem

home = "wikidatawiki"
site = "https://www.wikidata.org"
most = 200
# with more links it's a known subject, who made each page is not looked up
most_links = 30

creators_sql = """
    SELECT pp_value, first.rev_timestamp, actor_name
    FROM page
    JOIN page_props ON pp_page = page_id AND pp_propname = 'wikibase_item'
    JOIN revision AS first ON first.rev_id = (SELECT rev_id FROM revision WHERE rev_page = page_id ORDER BY rev_timestamp, rev_id LIMIT 1)
    LEFT JOIN actor_revision ON actor_id = first.rev_actor
    WHERE (page_namespace = 0 AND page_title IN ({main})) OR (page_namespace IN (4, 10, 12, 14, 100, 828) AND page_title IN ({other}))
"""
kinds = [
    ("created", r"wbeditentity(-create.*)?|wbcreate-new|wbsetitem|special-create-item|wblinktitles-create"),
    ("added link", r"wbsetsitelink-add.*|wblinktitles-connect"), ("removed link", r"wbsetsitelink-remove"), ("changed link", r"wbsetsitelink-.*"),
    ("page moved", r"clientsitelink-update"), ("page deleted", r"clientsitelink-remove"), ("merged", r"wbmergeitems.*|wbcreateredirect"),
    ("label", r"wbsetlabel-.*"), ("description", r"wbsetdescription-.*"), ("alias", r"wbsetaliases-.*"),
    ("labels", r"wbsetlabeldescriptionaliases|wbeditentity-update-languages.*"), ("undo", r"undo|restore"),
    ("statement", r".*(claim|qualifier|reference|statement).*"),
]


# the summary of an edit on wikidata, like /* wbsetsitelink-add:1|frwiki */ Paris
def describe(comment):
    found = re.match(r"/\* ([\w-]+)(?::([^*]*))? \*/ ?(.*)", comment, re.S)
    if not found:
        return {"what": "edit", "wiki": "", "text": ""}
    key, args, text = found[1], (found[2] or "").split("|"), found[3]
    what = next((name for name, pattern in kinds if re.fullmatch(pattern, key)), "edit")
    return {"what": what, "wiki": args[1].strip() if "link" in what and len(args) > 1 else "", "text": text if what != "statement" else ""}


# items the users edited, and items of the pages they made
def find(pages, users, urls):
    edited = {p["title"]: p for p in pages if p["wiki"] == home and p["id"] and p["ns"] == 0}
    made = defaultdict(list)
    for p in pages:
        if p["item"]:
            made[p["item"]].append(p)
    last = {q: max(p["edits"][-1]["time"] for p in [*made.get(q, []), *([edited[q]] if q in edited else [])]) for q in {*edited, *made}}
    ids = sorted(last, key=last.get, reverse=True)
    more, ids = max(0, len(ids) - most), ids[:most]
    if not ids:
        return {}, 0, []
    links = sitelinks(ids)
    makers = creators({q: x for q, x in links.items() if len(x) <= most_links})
    names, found, others = labels(ids), {}, defaultdict(set)
    for q in ids:
        out, now = [], {(w, title) for w, title in links[q]}
        for name, title in links[q]:
            by, time = makers.get((name, q), ("", ""))
            if name in {p["wiki"] for p in made[q]} and not by:
                by = next(e["user"] for p in made[q] if p["wiki"] == name for e in p["edits"] if e["parent"] == 0)
            if by and by not in users and made[q]:
                others[by].add(q)
            if len(links[q]) <= most_links or by:
                out.append({"wiki": name, "title": title, "url": wiki.page_url(db.wikis()[name][0], title) if name in db.wikis() else "", "by": by, "at": wiki.iso(time)})
        did = []
        for e in edited[q]["edits"] if q in edited else []:
            what = describe(e["comment"])
            gone = what["what"] == "added link" and bool(what["text"]) and (what["wiki"], what["text"]) not in now
            did.append({"user": e["user"], "at": wiki.iso(e["time"]), "id": e["id"], "reverted": e["reverted"], "gone": gone, **what})
        found[q] = {
            "id": q, "label": names.get(q, ""), "state": state(edited.get(q), out, users, len(links[q])), "last": wiki.iso(last[q]),
            "links": sorted(out, key=lambda x: (x["by"] not in users, x["wiki"])), "total": len(links[q]), "did": did[::-1],
        }
    return found, more, [{"user": name, "items": sorted(qs)} for name, qs in sorted(others.items(), key=lambda x: (-len(x[1]), x[0]))]


# an item they made is only for deletion when no page of others is linked
def state(p, links, users, total):
    if not p:
        return ""
    if p["state"] == "delete" and (total > most_links or any(x["by"] not in users for x in links)):
        return "check"
    return p["state"]


def sitelinks(ids):
    found = {q: [] for q in ids}
    with db.wiki(home) as conn:
        sql = f"SELECT ips_item_id, ips_site_id, ips_site_page FROM wb_items_per_site WHERE ips_item_id IN ({', '.join(['%s'] * len(ids))})"
        for number, name, title in db.rows(conn, sql, [int(q[1:]) for q in ids]):
            found[f"Q{number}"].append((name, title))
    return found


# (wiki, item): who made the page and when
def creators(links):
    titles = defaultdict(list)
    for pages in links.values():
        for name, title in pages:
            titles[name].append(title.replace(" ", "_"))

    def ask(conn, name):
        main = titles[name]
        # the namespace has a local name here, the item tells if it's the right page
        other = [t.split(":", 1)[1] for t in main if ":" in t] or [""]
        sql = creators_sql.format(main=", ".join(["%s"] * len(main)), other=", ".join(["%s"] * len(other)))
        return db.rows(conn, sql, main + other)

    answers, _ = db.on_wikis([w for w in titles if w in db.wikis()], ask)
    return {(name, item): (by or "", time) for name, found in answers.items() for item, time, by in found if item in links}


def labels(ids):
    found = {}
    try:
        for i in range(0, len(ids), 50):
            data = wiki.api(site, action="wbgetentities", ids="|".join(ids[i:i + 50]), props="labels", languages="en", languagefallback=1)
            found.update({q: x["labels"]["en"]["value"] for q, x in data["entities"].items() if "en" in x.get("labels", {})})
    except (Problem, requests.RequestException, pymysql.Error):
        pass
    return found
