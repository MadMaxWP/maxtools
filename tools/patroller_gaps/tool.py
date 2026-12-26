from datetime import datetime, timedelta

from core import wiki
from core.errors import Problem

title = "NPP review gaps"
about = "Reviews a new page patroller did less than a minute after the one before."
where = "English Wikipedia"
login = True
fields = ("user", "days")
keep = 300

most = 10000


def run(args):
    name = wiki.username(args)
    params = {"leuser": name, "ledir": "newer", "lelimit": "max", "leprop": "title|timestamp"}
    days = args.get("days", "").strip()
    if days:
        if not days.isdigit() or not 0 < int(days) < 10000:
            raise Problem("Days has to be a number, or empty for all time.")
        params["lestart"] = wiki.iso(wiki.now() - timedelta(days=int(days)))
    reviews = []
    for part in wiki.api_all(wiki.enwiki, list="logevents", leaction="pagetriage-curation/reviewed-article", **params):
        reviews += [(datetime.strptime(e["timestamp"], "%Y-%m-%dT%H:%M:%SZ"), e["title"]) for e in part["logevents"] if "title" in e]
        if len(reviews) >= most:
            break
    reviews = sorted(reviews[:most])
    rows = []
    for (before, _), (time, page) in zip(reviews, reviews[1:]):
        gap = int((time - before).total_seconds())
        # the first review of a day has nothing before it
        if gap < 60 and before.date() == time.date():
            rows.append({"title": page, "time": wiki.iso(time), "gap": gap})
    return {"reviews": len(reviews), "cut": len(reviews) == most, "rows": rows}
