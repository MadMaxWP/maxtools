from datetime import datetime
from urllib.parse import quote

from core import db, wiki
from core.errors import Problem

title = "Global page creations"
about = "Pages a user has created."
where = "Global"
fields = ("user", "ns", "kind", "since", "until", "wikis", "without", "gone")
keep = 3600

# these names work on every wiki
prefixes = {
    1: "Talk:", 2: "User:", 3: "User talk:", 4: "Project:", 5: "Project talk:", 6: "File:", 7: "File talk:", 10: "Template:",
    11: "Template talk:", 14: "Category:", 15: "Category talk:", 100: "Portal:", 118: "Draft:", 119: "Draft talk:",
}
most = 50000


def day(text, time):
    if not text:
        return ""
    try:
        return datetime.strptime(text, "%Y-%m-%d").strftime("%Y%m%d") + time
    except ValueError:
        raise Problem("Dates have to be like 2026-01-31.")


def run(args):
    name = wiki.username(args)
    try:
        spaces = [int(n) for n in args.get("ns", "0").split(",")]
    except ValueError:
        raise Problem("Please choose a namespace.")
    values, dates = [name, *spaces], ""
    more = {"pages": "AND page_is_redirect = 0", "redirects": "AND page_is_redirect = 1"}.get(args.get("kind", "pages"), "")
    for sign, limit in ((">=", day(args.get("since"), "000000")), ("<=", day(args.get("until"), "235959"))):
        if limit:
            dates += f" AND rev_timestamp {sign} %s"
            values.append(limit)
    marks = ", ".join(["%s"] * len(spaces))
    deleted = f"""
        SELECT ar_namespace, ar_title, ar_len, ar_timestamp
        FROM archive_userindex
        WHERE ar_actor = (SELECT actor_id FROM actor WHERE actor_name = %s) AND ar_parent_id = 0 AND ar_namespace IN ({marks})
        {dates.replace("rev_", "ar_")}
        ORDER BY ar_timestamp DESC
        LIMIT {most}
    """
    sql = f"""
        SELECT page_id, page_namespace, page_title, page_is_redirect, page_len, rev_timestamp
        FROM revision_userindex
        JOIN actor_revision ON actor_id = rev_actor
        JOIN page ON page_id = rev_page
        WHERE actor_name = %s AND rev_parent_id = 0 AND page_namespace IN ({marks}) {more} {dates}
        ORDER BY rev_timestamp DESC
        LIMIT {most}
    """
    only, without = (set(args.get(k, "").lower().replace(",", " ").split()) for k in ("wikis", "without"))
    urls = {w["wiki"]: w["url"] for w in wiki.global_edits(name)}
    none = sorted(only - set(urls))
    urls = {w: url for w, url in urls.items() if (not only or w in only) and w not in without}
    if not urls:
        raise Problem("The user has no edits on these projects.", 404)

    def ask(conn, _):
        return db.rows(conn, sql, values), db.rows(conn, deleted, values) if args.get("gone") else []

    answers, failed = db.on_wikis(urls, ask)
    rows = [{
        "wiki": w, "title": prefixes.get(ns, "") + page.replace("_", " "), "url": f"{urls[w]}/w/index.php?curid={number}",
        "redirect": bool(redirect), "size": size, "created": wiki.iso(time),
    } for w, (found, _) in answers.items() for number, ns, page, redirect, size, time in found]
    for w, (_, found) in answers.items():
        for ns, page, size, time in found:
            full = prefixes.get(ns, "") + page.replace("_", " ")
            log = f"{urls[w]}/w/index.php?title=Special:Log&type=delete&page={quote(full)}"
            rows.append({"wiki": w, "title": full, "url": log, "gone": True, "size": size, "created": wiki.iso(time)})
    rows.sort(key=lambda r: r["created"], reverse=True)
    return {"rows": rows, "failed": failed, "none": none, "cut": [w for w, both in answers.items() if most in map(len, both)]}
