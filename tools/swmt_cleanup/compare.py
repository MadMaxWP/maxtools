from collections import defaultdict
from datetime import datetime
from itertools import combinations

from core import wiki


def seconds(a, b):
    return int(abs((datetime.strptime(b, "%Y%m%d%H%M%S") - datetime.strptime(a, "%Y%m%d%H%M%S")).total_seconds()))


# shortest time between edits of two users, edits are sorted by time
def gaps(edits):
    best, last = {}, {}
    for e in edits:
        for user, time in last.items():
            if user != e["user"]:
                pair = tuple(sorted((user, e["user"])))
                best[pair] = min(best.get(pair, 1 << 40), seconds(time, e["time"]))
        last[e["user"]] = e["time"]
    return best


def users(pages, items, names):
    shared, close, together = [], {}, defaultdict(int)
    everything, wikis, hours = [], defaultdict(set), {name: [0] * 24 for name in names}
    for p in pages:
        for e in p["edits"]:
            everything.append(e)
            wikis[e["user"]].add(p["wiki"])
            hours[e["user"]][int(e["time"][8:10])] += 1
        found = gaps(p["edits"])
        for pair, gap in found.items():
            together[pair] += 1
            close[pair] = min(close.get(pair, 1 << 40), gap)
        if found:
            shared.append({
                "wiki": p["wiki"], "id": p["id"], "title": p["title"], "state": p["state"], "gap": min(found.values()),
                "users": sorted({e["user"] for e in p["edits"]}), "edits": [{"user": e["user"], "at": wiki.iso(e["time"]), "id": e["id"]} for e in p["edits"][-50:]],
            })
    everything.sort(key=lambda e: e["time"])
    near = gaps(everything)
    on = {name: {q for q, x in items.items() if any(d["user"] == name for d in x["did"]) or any(k["by"] == name for k in x["links"])} for name in names}
    return {
        "pairs": [{
            "a": a, "b": b, "pages": together[pair], "wikis": len(wikis[a] & wikis[b]), "items": len(on[a] & on[b]),
            "page_gap": close.get(pair), "any_gap": near.get(pair),
        } for a, b in combinations(names, 2) for pair in [tuple(sorted((a, b)))]],
        "pages": sorted(shared, key=lambda s: s["gap"]), "hours": hours,
    }
