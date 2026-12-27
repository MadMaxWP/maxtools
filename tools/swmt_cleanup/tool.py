import ipaddress
import re
import time
from collections import defaultdict

import pymysql

from core import db, wiki
from core.errors import Problem
from tools.swmt_cleanup import compare, filters, items

title = "SWMT Cleanup"
about = "What is left to revert or delete of an account on all projects."
where = "Global"
groups = ("steward", "global-sysop", "global-rollbacker")
# can open it without one of the groups
allowed = ["EggRoll97"]
# part=filters gives the filter hits
fields = ("users", "part")
keep = 600

most_users = 10
# an account with more edits is skipped
most_edits = 5000
most_together = 10000

edits_sql = """
    SELECT actor_name, rev_id, rev_parent_id, rev_timestamp, page_id, page_namespace, page_title, page_latest,
        (SELECT GROUP_CONCAT(ctd_name SEPARATOR '|') FROM change_tag JOIN change_tag_def ON ctd_id = ct_tag_id WHERE ct_rev_id = rev_id),
        (SELECT comment_text FROM comment_revision WHERE comment_id = rev_comment_id)
    FROM actor_revision
    JOIN revision_userindex ON rev_actor = actor_id
    JOIN page ON page_id = rev_page
    WHERE actor_name IN ({marks})
"""
# summaries of deleted edits are not public
deleted_sql = """
    SELECT actor_name, ar_rev_id, ar_parent_id, ar_timestamp, ar_namespace, ar_title,
        (SELECT GROUP_CONCAT(ctd_name SEPARATOR '|') FROM change_tag JOIN change_tag_def ON ctd_id = ct_tag_id WHERE ct_rev_id = ar_rev_id)
    FROM archive_userindex
    JOIN actor ON actor_id = ar_actor
    WHERE actor_name IN ({marks})
"""
links_sql = "SELECT el_from, el_to_domain_index FROM externallinks WHERE el_from IN ({marks}) GROUP BY el_from, el_to_domain_index LIMIT 5000"
own_sites = r"(.+\.)?(wikipedia|wikimedia|wikidata|wiktionary|wikibooks|wikinews|wikiquote|wikisource|wikiversity|wikivoyage|mediawiki|wmcloud|wmflabs|toolforge)\.org"
# accounts that were just looked up, the filters need them again
known = {}
wikiset = {"at": 0, "wikis": set()}


def run(args):
    names = usernames(args["users"])
    if args.get("part") == "filters":
        return filters.find(attached(names))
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
        "sites": websites(pages), "compare": compare.compare(pages, linked, users, maker) if len(checked) > 1 else None,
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
def global_blocks(names):
    ask = lambda targets: wiki.api(wiki.meta, list="globalblocks", bgtargets=targets, bgprop="target|expiry", bglimit=50)["query"]["globalblocks"]
    found = {b.get("target", ""): b["expiry"] for b in ask("|".join(names))} if names else {}
    # a block has the old name when the account was renamed after it
    if found.keys() - set(names):
        found = {name: b["expiry"] for name in names for b in ask(name)[:1]}
    return found


# the global account, or why it's not checked
def look_up(name):
    now = time.time()
    if name not in known or now - known[name][0] > 120:
        for old in [n for n, x in list(known.items()) if now - x[0] > 120]:
            known.pop(old, None)
        known[name] = now, ask_account(name)
    return known[name][1]


def ask_account(name):
    if is_ip(name):
        return {}, "an IP has no global account"
    info = wiki.global_user(name)
    edits = sum(w.get("editcount", 0) for w in info.get("merged", []))
    if "missing" in info or not info.get("merged"):
        return {}, "there is no global account with this name"
    if edits >= most_edits:
        return {}, f"{edits:,} edits, only accounts with less than {most_edits:,} are checked"
    return info, ""


# filters may have stopped every edit on a wiki, so the ones without edits count too
def attached(names):
    found = [info for info, why in map(look_up, names) if not why]
    return {info["name"]: [(w["wiki"], w["url"]) for w in sorted(info["merged"], key=lambda w: -w.get("editcount", 0))] for info in found}


def accounts(names):
    users, skipped, urls = [], [], {}
    for name in names:
        info, why = look_up(name)
        if why:
            skipped.append({"user": name, "why": why})
        else:
            merged = [w for w in info["merged"] if w.get("editcount")]
            urls.update({w["wiki"]: w["url"] for w in merged})
            users.append({
                "user": info["name"], "home": info.get("home", ""), "registered": info.get("registration", ""), "locked": bool(info.get("locked")),
                "temp": is_temp(name), "global_block": "", "attached": len(info["merged"]),
                "groups": info.get("groups", []), "edits": sum(w["editcount"] for w in merged), "wikis": len(merged),
                "blocked": sorted(w["wiki"] for w in info["merged"] if "blocked" in w),
            })
    blocks = global_blocks([u["user"] for u in users])
    for u in users:
        u["global_block"] = blocks.get(u["user"], "")
    return users, skipped, urls


def read(conn, name, users):
    marks = ", ".join(["%s"] * len(users))
    live, gone = {}, {}
    for user, rev, parent, at, page, ns, text, latest, tags, comment in db.rows(conn, edits_sql.format(marks=marks), users):
        tags = set((tags or "").split("|")) - {""}
        p = live.setdefault(page, {"wiki": name, "id": page, "ns": ns, "title": full(ns, text), "latest": latest, "item": "", "sites": [], "edits": []})
        p["edits"].append({"user": user, "id": rev, "parent": parent, "time": at, "reverted": "mw-reverted" in tags, "tags": tags, "comment": comment or ""})
    for user, rev, parent, at, ns, text, tags in db.rows(conn, deleted_sql.format(marks=marks), users):
        p = gone.setdefault((ns, text), {"wiki": name, "id": 0, "ns": ns, "title": full(ns, text), "latest": 0, "item": "", "sites": [], "edits": []})
        p["edits"].append({"user": user, "id": rev, "parent": parent, "time": at, "reverted": True, "tags": set((tags or "").split("|")) - {""}, "comment": ""})
    for p in [*live.values(), *gone.values()]:
        p["edits"].sort(key=lambda e: (e["time"], e["id"]))
        p["state"] = state(p)
    made = [p["id"] for p in live.values() if maker(p)]
    if made and name != items.home:
        sql = f"SELECT pp_page, pp_value FROM page_props WHERE pp_propname = 'wikibase_item' AND pp_page IN ({', '.join(['%s'] * len(made))})"
        for page, item in db.rows(conn, sql, made):
            live[page]["item"] = item
        for page, site in links(conn, made):
            if not re.fullmatch(own_sites, site):
                live[page]["sites"].append(site)
    return list(live.values()), list(gone.values())


# commons has its links in another place, there the table can be gone
def links(conn, ids):
    try:
        found = db.rows(conn, links_sql.format(marks=", ".join(["%s"] * len(ids))), ids)
    except (pymysql.ProgrammingError, pymysql.OperationalError) as e:
        if e.args[0] not in (1142, 1146, 1356):
            raise
        return []
    return sorted({(page, domain(text)) for page, text in found if domain(text)})


# https://com.example.www. is www.example.com
def domain(text):
    parts = [x for x in text.split("//")[-1].split(".") if x]
    if parts and parts[0] in ("V4", "V6"):
        return ".".join(parts[1:])
    return ".".join(reversed(parts)).removeprefix("www.") if len(parts) > 1 else ""


# where the pages they made link to
def websites(pages):
    found = defaultdict(list)
    for p in pages:
        for site in p["sites"]:
            found[site].append(p)
    rows = [{"site": site, "pages": len(x), "wikis": len({p["wiki"] for p in x}), "users": sorted({maker(p) for p in x})} for site, x in found.items()]
    return sorted(rows, key=lambda r: (-r["pages"], r["site"]))[:100]


def full(ns, text):
    return wiki.prefixes.get(ns, "" if ns == 0 else f"{ns}:") + text.replace("_", " ")


def namespace(p):
    names = {0: "Item", 120: "Property", 146: "Lexeme"} if p["wiki"] == items.home else {0: "Main"}
    return names.get(p["ns"]) or wiki.prefixes.get(p["ns"], "").rstrip(":") or f"Namespace {p['ns']}"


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
        "wiki": p["wiki"], "id": p["id"], "title": p["title"], "ns": namespace(p), "state": p["state"], "by": maker(p), "item": p["item"], "users": count,
        "edits": len(p["edits"]), "last": wiki.iso(p["edits"][-1]["time"]), "diff": diff(p) if p["id"] else [],
    }


# wikis where global sysops can't act
def opted_out():
    if time.time() - wikiset["at"] > 86400:
        wikiset.update(wikis=ask_opted_out(), at=time.time())
    return wikiset["wikis"]


def ask_opted_out():
    sets = (s for part in wiki.api_all(wiki.meta, list="wikisets", wsprop="wikisincluded", wslimit="max") for s in part["wikisets"])
    found = next((s["wikisincluded"] for s in sets if s["name"] == "Opted-out of global sysop wikis"), [])
    return set(found.values() if isinstance(found, dict) else found)
