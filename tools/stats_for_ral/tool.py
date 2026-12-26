from collections import Counter
from datetime import datetime, timedelta

from core import db, wiki
from core.errors import Problem

title = "Potential RAL candidates"
about = "Users who create many good redirects, for the redirect autopatrol list."
where = "English Wikipedia"
fields = ("queue", "created", "deleted")
keep = 600

in_queue = """
    SELECT rev_actor, COUNT(*)
    FROM pagetriage_page
    JOIN page ON page_id = ptrp_page_id
    JOIN revision_userindex ON rev_page = page_id AND rev_parent_id = 0
    WHERE ptrp_reviewed = 0 AND page_namespace = 0 AND page_is_redirect = 1
    GROUP BY rev_actor
    HAVING COUNT(*) >= %s
    ORDER BY COUNT(*) DESC
    LIMIT 2000
"""

created = """
    SELECT rev_actor, MIN(rev_timestamp)
    FROM revision_userindex
    JOIN page ON page_id = rev_page
    WHERE rev_actor IN %s AND rev_parent_id = 0 AND page_namespace = 0 AND page_is_redirect = 1
    GROUP BY rev_actor, rev_page
"""

# redirects left by a move don't count
deleted = """
    SELECT ar_actor, COUNT(DISTINCT ar_rev_id)
    FROM archive_userindex
    WHERE ar_actor IN %s AND ar_namespace = 0 AND ar_parent_id = 0
    AND EXISTS (
        SELECT 1 FROM change_tag JOIN change_tag_def ON ctd_id = ct_tag_id
        WHERE ct_rev_id = ar_rev_id AND ctd_name = 'mw-new-redirect'
    )
    AND NOT EXISTS (
        SELECT 1 FROM logging_logindex
        WHERE log_namespace = ar_namespace AND log_title = ar_title AND log_actor = ar_actor
        AND log_type = 'move' AND log_action IN ('move', 'move_redir')
    )
    GROUP BY ar_actor
"""

names = "SELECT actor_id, actor_name, actor_user FROM actor WHERE actor_id IN %s"

blocks = """
    SELECT bt_user, bl_timestamp, bl_expiry, bl_sitewide, actor_name, comment_text
    FROM block_target
    JOIN block ON bl_target = bt_id
    LEFT JOIN actor ON actor_id = bl_by_actor
    LEFT JOIN comment ON comment_id = bl_reason_id
    WHERE bt_user IN %s
    ORDER BY bl_sitewide
"""


def number(args, name, default):
    value = args.get(name, "").strip() or default
    if not str(value).isdigit():
        raise Problem("These have to be numbers.")
    return int(value)


def busiest(counts):
    when, count = counts.most_common(1)[0]
    return [str(when), count]


# the 30 days with the most redirects
def peak(days):
    list_ = sorted(days)
    best = (0, None)
    first = total = 0
    for day in list_:
        total += days[day]
        while (day - list_[first]).days >= 30:
            total -= days[list_[first]]
            first += 1
        if total > best[0]:
            best = (total, list_[first])
    return [str(best[1]), best[0]]


def details(times):
    times = sorted(times)
    days = Counter(t.date() for t in times)
    months = Counter(t.strftime("%Y-%m") for t in times)
    now = wiki.now().replace(tzinfo=None)
    top = peak(days)
    return {
        "first": wiki.iso(times[0]), "last": wiki.iso(times[-1]), "active_days": len(days), "active_months": len(months),
        "day": busiest(days), "week": busiest(Counter(t.date() - timedelta(days=t.weekday()) for t in times)), "month": busiest(months),
        "year": busiest(Counter(t.year for t in times)), "per_day": round(len(times) / len(days), 1), "per_month": round(len(times) / len(months), 1),
        "gap": max(((b - a).days for a, b in zip(times, times[1:])), default=0),
        "last_30": sum(t >= now - timedelta(days=30) for t in times), "last_90": sum(t >= now - timedelta(days=90) for t in times),
        "peak": top, "bursts": top[1] >= len(times) / 2,
    }


def run(args):
    queue_min, created_min, deleted_max = number(args, "queue", 10), number(args, "created", 100), number(args, "deleted", 0)
    with db.wiki("enwiki") as conn:
        queue = dict(db.rows(conn, in_queue, (max(queue_min, 1),)))
        if not queue:
            return {"checked": 0, "rows": []}
        times = {}
        for actor, time in db.rows(conn, created, (list(queue),)):
            times.setdefault(actor, []).append(datetime.strptime(time, "%Y%m%d%H%M%S"))
        gone = dict(db.rows(conn, deleted, (list(queue),)))
        good = [a for a in queue if len(times.get(a, [])) >= max(created_min, 1) and gone.get(a, 0) <= deleted_max]
        if not good:
            return {"checked": len(queue), "rows": []}
        users = {actor: (name, number_) for actor, name, number_ in db.rows(conn, names, (good,))}
        ids = [number_ for _, number_ in users.values() if number_] or [0]
        blocked = {b[0]: {
            "since": wiki.iso(b[1]), "until": "" if b[2] == "infinity" else wiki.iso(b[2]), "sitewide": bool(b[3]), "by": b[4] or "", "reason": b[5] or "",
        } for b in db.rows(conn, blocks, (ids,))}
    rows = [{
        "user": users[a][0], "queue": queue[a], "created": len(times[a]), "deleted": gone.get(a, 0), "block": blocked.get(users[a][1]), **details(times[a]),
    } for a in good if a in users]
    return {"checked": len(queue), "rows": sorted(rows, key=lambda r: -r["created"])}
