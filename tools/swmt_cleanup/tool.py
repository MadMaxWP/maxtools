import ipaddress
import re
from collections import defaultdict

from core import db, wiki
from core.errors import Problem
from tools.swmt_cleanup import compare, items

title = "SWMT Cleanup"
about = "What is left to revert or delete of an account on all projects."
where = "Global"
groups = ("steward", "global-sysop", "global-rollbacker")
fields = ("users",)
keep = 600

most_users = 10
# an account with more edits is skipped
most_edits = 5000
most_together = 10000

edits_sql = """
    SELECT actor_name, rev_id, rev_parent_id, rev_timestamp, page_id, page_namespace, page_title, page_latest,
        EXISTS (SELECT 1 FROM change_tag JOIN change_tag_def ON ctd_id = ct_tag_id WHERE ct_rev_id = rev_id AND ctd_name = 'mw-reverted'),
        {comment}
    FROM actor_revision
    JOIN revision_userindex ON rev_actor = actor_id
    JOIN page ON page_id = rev_page
    WHERE actor_name IN ({marks})
"""
# only the summaries on wikidata are read
summary = "(SELECT comment_text FROM comment_revision WHERE comment_id = rev_comment_id)"
deleted_sql = """
    SELECT actor_name, ar_rev_id, ar_parent_id, ar_timestamp, ar_namespace, ar_title
    FROM archive_userindex
    JOIN actor ON actor_id = ar_actor
    WHERE actor_name IN ({marks})
"""


def run(args):
    names = usernames(args["users"])
    users, skipped, urls = accounts(names)
    if not users:
        raise Problem(" ".join(f"{s['user']}: {s['why']}." for s in skipped))
    if sum(u["edits"] for u in users) > most_together:
        raise Problem(f"These accounts have more than {most_together:,} edits together, please check fewer at once.")
    checked = [u["user"] for u in users]
    found, failed = db.on_wikis(urls, lambda conn, name: read(conn, name, checked))
    pages = [p for name, (live, gone) in found.items() for p in live + gone]
    linked, more, others = items.find(pages, checked, urls)
    for p in pages:
        if p["wiki"] == items.home and p["title"] in linked:
            p["state"] = linked[p["title"]]["state"]
    pages.sort(key=lambda p: p["edits"][-1]["time"], reverse=True)
    out = opted_out()
    return {
        "users": users, "skipped": skipped, "failed": failed, "urls": urls, "local": sorted(out & set(urls)),
        "pages": [row(p) for p in pages], "items": list(linked.values()), "more_items": more, "others": others,
        "compare": compare.users(pages, linked, checked) if len(checked) > 1 else None,
    }


def usernames(text):
    names = []
    for line in text.replace("|", "\n").splitlines():
        line = line.replace("_", " ").strip()
        if line.lower().startswith("user:"):
            line = line[5:]
        if line.strip():
            names.append(wiki.username({"user": line}))
    names = list(dict.fromkeys(names))
    if not names:
        raise Problem("Please enter a username.")
    if len(names) > most_users:
        raise Problem(f"Only {most_users} accounts can be checked at once.")
    return names


def is_ip(name):
    try:
        return bool(ipaddress.ip_network(name, False))
    except ValueError:
        return False


# like ~2026-12345-6
def is_temp(name):
    return bool(re.match(r"~\d{4}-", name))


# temporary accounts can't be locked, they get a global block. other accounts can have both
def global_block(name):
    found = wiki.api(wiki.meta, list="globalblocks", bgtargets=name, bgprop="target|expiry")["query"]["globalblocks"]
    return found[0]["expiry"] if found else ""


def accounts(names):
    users, skipped, urls = [], [], {}
    for name in names:
        if is_ip(name):
            skipped.append({"user": name, "why": "an IP has no global account"})
            continue
        info = wiki.global_user(name)
        merged = [w for w in info.get("merged", []) if w.get("editcount")]
        edits = sum(w["editcount"] for w in merged)
        if "missing" in info:
            skipped.append({"user": name, "why": "there is no global account with this name"})
        elif not merged:
            skipped.append({"user": name, "why": "no edits"})
        elif edits >= most_edits:
            skipped.append({"user": name, "why": f"{edits:,} edits, only accounts with less than {most_edits:,} are checked"})
        else:
            urls.update({w["wiki"]: w["url"] for w in merged})
            users.append({
                "user": info["name"], "home": info.get("home", ""), "registered": info.get("registration", ""), "locked": bool(info.get("locked")),
                "temp": is_temp(name), "global_block": global_block(name),
                "groups": info.get("groups", []), "edits": edits, "wikis": len(merged),
                "blocked": sorted(w["wiki"] for w in info["merged"] if "blocked" in w),
            })
    return users, skipped, urls


def read(conn, name, users):
    marks = ", ".join(["%s"] * len(users))
    live, gone = {}, {}
    for user, rev, parent, time, page, ns, text, latest, reverted, comment in db.rows(
        conn, edits_sql.format(marks=marks, comment=summary if name == items.home else "''"), users,
    ):
        p = live.setdefault(page, {"wiki": name, "id": page, "ns": ns, "title": full(ns, text), "latest": latest, "item": "", "edits": []})
        p["edits"].append({"user": user, "id": rev, "parent": parent, "time": time, "reverted": bool(reverted), "comment": comment or ""})
    for user, rev, parent, time, ns, text in db.rows(conn, deleted_sql.format(marks=marks), users):
        p = gone.setdefault((ns, text), {"wiki": name, "id": 0, "ns": ns, "title": full(ns, text), "latest": 0, "item": "", "edits": []})
        p["edits"].append({"user": user, "id": rev, "parent": parent, "time": time, "reverted": True, "comment": ""})
    for p in [*live.values(), *gone.values()]:
        p["edits"].sort(key=lambda e: (e["time"], e["id"]))
        p["state"] = state(p)
    made = [p["id"] for p in live.values() if maker(p)]
    if made and name != items.home:
        sql = f"SELECT pp_page, pp_value FROM page_props WHERE pp_propname = 'wikibase_item' AND pp_page IN ({', '.join(['%s'] * len(made))})"
        for page, item in db.rows(conn, sql, made):
            live[page]["item"] = item
    return list(live.values()), list(gone.values())


def full(ns, text):
    return wiki.prefixes.get(ns, "" if ns == 0 else f"{ns}:") + text.replace("_", " ")


# who made the page, when it's one of the checked users
def maker(p):
    return next((e["user"] for e in p["edits"] if e["parent"] == 0), "")


# 2600 is topic pages
def is_talk(ns):
    return ns > 0 and ns % 2 == 1 or ns == 2600


def state(p):
    if not p["id"]:
        return "deleted"
    if is_talk(p["ns"]):
        return "reverted" if all(e["reverted"] for e in p["edits"]) else "talk"
    if maker(p):
        return "delete"
    if any(e["id"] == p["latest"] for e in p["edits"]):
        return "revert"
    return "reverted" if all(e["reverted"] for e in p["edits"]) else "check"


# old and new revision of what is left
def diff(p):
    edits = {e["id"]: e for e in p["edits"]}
    if p["latest"] in edits:
        old = edits[p["latest"]]["parent"]
        while old in edits:
            old = edits[old]["parent"]
        return [old, p["latest"]]
    left = [e for e in p["edits"] if not e["reverted"]]
    return [left[-1]["parent"], left[-1]["id"]] if left else []


def row(p):
    count = defaultdict(int)
    for e in p["edits"]:
        count[e["user"]] += 1
    return {
        "wiki": p["wiki"], "id": p["id"], "title": p["title"], "state": p["state"], "by": maker(p), "item": p["item"], "users": count,
        "edits": len(p["edits"]), "last": wiki.iso(p["edits"][-1]["time"]), "diff": diff(p) if p["id"] else [],
    }


# wikis where global sysops can't act
def opted_out():
    sets = (s for part in wiki.api_all(wiki.meta, list="wikisets", wsprop="wikisincluded", wslimit="max") for s in part["wikisets"])
    found = next((s["wikisincluded"] for s in sets if s["name"] == "Opted-out of global sysop wikis"), [])
    return set(found.values() if isinstance(found, dict) else found)
