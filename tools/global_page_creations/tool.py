from datetime import datetime

from core import db, wiki
from core.errors import Problem

title = "Global page creations"
about = "Pages a user has created on all wikis."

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
    values = [name, *spaces]
    more = {"pages": "AND page_is_redirect = 0", "redirects": "AND page_is_redirect = 1"}.get(args.get("kind", "pages"), "")
    for sign, limit in ((">=", day(args.get("since"), "000000")), ("<=", day(args.get("until"), "235959"))):
        if limit:
            more += f" AND rev_timestamp {sign} %s"
            values.append(limit)
    sql = f"""
        SELECT page_id, page_namespace, page_title, page_is_redirect, rev_timestamp
        FROM revision_userindex
        JOIN actor_revision ON actor_id = rev_actor
        JOIN page ON page_id = rev_page
        WHERE actor_name = %s AND rev_parent_id = 0 AND page_namespace IN ({", ".join(["%s"] * len(spaces))}) {more}
        ORDER BY rev_timestamp DESC
        LIMIT {most}
    """
    urls = {w["wiki"]: w["url"] for w in wiki.global_edits(name)}
    answers, failed = db.on_wikis(urls, lambda conn, _: db.rows(conn, sql, values))
    rows = [{
        "wiki": w, "title": prefixes.get(ns, "") + page.replace("_", " "), "url": f"{urls[w]}/w/index.php?curid={number}",
        "redirect": bool(redirect), "created": wiki.iso(time),
    } for w, found in answers.items() for number, ns, page, redirect, time in found]
    rows.sort(key=lambda r: r["created"], reverse=True)
    return {"rows": rows, "failed": failed, "cut": [w for w, found in answers.items() if len(found) == most]}
