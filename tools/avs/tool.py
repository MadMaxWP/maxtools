import json
from datetime import timedelta

from core import db, wiki
from core.errors import Problem

title = "Anti-vandalism statistics"
about = "A user's undos and rollbacks."
where = "Global"
fields = ("user", "wikis")
keep = 86400
recent = True

# places where vandalism is reported: wiki, namespace, title
boards = [
    ("metawiki", 1, "Talk:Spam blacklist"),
    ("metawiki", 0, "Global sysops/Requests"),
    ("metawiki", 0, "Steward requests/Global"),
    ("metawiki", 4, "Meta:Requests for help from a sysop or bureaucrat"),
    ("enwiki", 4, "Wikipedia:Administrator intervention against vandalism"),
    ("wikidatawiki", 4, "Wikidata:Administrators' noticeboard"),
    ("commonswiki", 4, "Commons:Administrators' noticeboard/Vandalism"),
    ("dewiki", 4, "Wikipedia:Vandalismusmeldung"),
    ("frwiki", 4, "Wikipédia:Vandalisme en cours"),
    ("nlwiki", 4, "Wikipedia:Verzoekpagina voor moderatoren/IPBlok"),
    ("ruwiki", 4, "Википедия:Запросы к администраторам/Быстрые"),
    ("eswiki", 4, "Wikipedia:Vandalismo en curso"),
    ("itwiki", 4, "Wikipedia:Vandalismi in corso"),
    ("enwiktionary", 4, "Wiktionary:Vandalism in progress"),
    ("enwikivoyage", 4, "Wikivoyage:Ongoing vandalism"),
]

# days in the summary
last = (7, 30, 90, 365)

months = """
    SELECT LEFT(rev_timestamp, 6), SUM(ctd_name = 'mw-undo'), SUM(ctd_name = 'mw-rollback'), MIN(rev_timestamp), MAX(rev_timestamp),
        """ + ", ".join(f"SUM(ctd_name = 'mw-{tag}' AND rev_timestamp >= %s)" for _ in last for tag in ("undo", "rollback")) + """
    FROM revision_userindex
    JOIN change_tag ON ct_rev_id = rev_id
    JOIN change_tag_def ON ctd_id = ct_tag_id
    WHERE rev_actor = (SELECT actor_id FROM actor WHERE actor_name = %s) AND ctd_name IN ('mw-undo', 'mw-rollback')
    GROUP BY 1
"""

on_board = """
    SELECT COUNT(*)
    FROM revision_userindex
    JOIN page ON page_id = rev_page
    WHERE rev_actor = (SELECT actor_id FROM actor WHERE actor_name = %s) AND page_namespace = %s AND page_title = %s
"""


def run(args):
    if args.get("token"):
        return saved(args["token"])
    name = wiki.username(args)
    urls = {w["wiki"]: w["url"] for w in wiki.global_edits(name)}
    only = set(args.get("wikis", "").lower().replace(",", " ").split())
    none = sorted(only - set(urls))
    if only:
        urls = {w: url for w, url in urls.items() if w in only}
        if not urls:
            raise Problem("The user has no edits on these projects.", 404)

    since = [(wiki.now() - timedelta(days=n)).strftime("%Y%m%d%H%M%S") for n in last for _ in range(2)]

    def ask(conn, w):
        reports = {}
        for board, ns, page in boards:
            if board == w:
                key = (page.split(":", 1)[1] if ns else page).replace(" ", "_")
                reports[page] = db.rows(conn, on_board, (name, ns, key))[0][0]
        return db.rows(conn, months, (*since, name)), reports

    answers, failed = db.on_wikis(urls, ask)
    times = [m for found, _ in answers.values() for m in found]
    latest = {w: [int(sum(m[5 + i] for m in found)) for i in range(2 * len(last))] for w, (found, _) in answers.items() if found}
    return {
        "user": name, "urls": urls, "failed": failed, "none": none,
        "rows": [[w, m[:4] + "-" + m[4:], int(undo), int(rollback)] for w, (found, _) in answers.items() for m, undo, rollback, *_ in found],
        "last": last, "recent": latest, "first": wiki.iso(min((m[3] for m in times), default="")), "latest": wiki.iso(max((m[4] for m in times), default="")),
        "reports": [
            {"title": page, "wiki": w, "count": answers[w][1][page] if w in answers else 0}
            for w, _, page in boards if w not in failed and (not only or w in only)
        ],
    }


# links that were shared before still open, nothing new is saved
def saved(token):
    with db.own() as conn:
        found = db.rows(conn, "SELECT username, data, created_at FROM mt_avs_permalinks WHERE token = %s", (token,))
    if not found:
        raise Problem("This link does not exist.", 404)
    name, data, at = found[0]
    data = json.loads(data)
    counts = {}
    for month in data.get("period_summary", {}).get("months", []):
        for i, tag in enumerate(("mw-undo", "mw-rollback")):
            for w in month["by_wiki"].get(tag, []):
                counts.setdefault((w["dbname"], month["period"]), [0, 0])[i] = w["count"]
    # the oldest ones only have totals
    for w in data["wiki_data"]:
        rest = [w["counts"].get(tag, 0) - sum(c[i] for (n, _), c in counts.items() if n == w["dbname"]) for i, tag in enumerate(("mw-undo", "mw-rollback"))]
        if any(rest):
            counts[(w["dbname"], "")] = rest
    return {
        "user": name, "at": wiki.iso(at), "urls": {w["dbname"]: w["url"] for w in data["wiki_data"]},
        "failed": [w["dbname"] for w in data.get("failed_dbs", [])], "rows": [[w, m, *c] for (w, m), c in counts.items()],
        "reports": [
            {"title": r["title"], "wiki": next((w for w, _, page in boards if page == r["title"]), ""), "count": r["count"]}
            for r in data.get("page_edit_counts", []) if r["count"] is not None
        ],
    }
