import re
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime, timezone
from difflib import SequenceMatcher
from itertools import combinations

from core import wiki

# edits this close together count as at the same time
near = 600
day = 86400
undone = {"mw-undo", "mw-rollback", "mw-manual-revert"}
# many people link these
common_sites = {
    "google.com", "youtube.com", "youtu.be", "facebook.com", "twitter.com", "x.com", "instagram.com", "linkedin.com", "archive.org", "doi.org",
    "worldcat.org", "viaf.org", "imdb.com", "nih.gov", "jstor.org", "loc.gov",
}


def stamp(time):
    return datetime.strptime(time, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc).timestamp()


def seconds(a, b):
    return int(abs(stamp(b) - stamp(a)))


def span(gap):
    for word, size in (("day", day), ("hour", 3600), ("minute", 60), ("second", 1)):
        if gap >= size or size == 1:
            n = int(gap // size)
            return f"{n:,} {word}{'' if n == 1 else 's'}"


def many(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def short(text):
    return text if len(text) <= 60 else text[:59] + "…"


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


# what they wrote themselves, without the section
def summary(edit, name):
    if name == "wikidatawiki" or undone & edit["tags"]:
        return ""
    text = " ".join(re.sub(r"/\*.*?\*/", "", edit["comment"]).split())
    return text if len(text) > 2 else ""


# everything about one user that is compared
class Person:
    def __init__(self, info):
        self.name, self.temp, self.registered = info["user"], info["temp"], info["registered"]
        self.edits, self.wikis, self.hours, self.tags = [], set(), [0] * 24, Counter()
        self.made, self.titles, self.edited, self.users = {}, {}, set(), set()
        self.sites, self.items, self.summaries = set(), set(), {}

    def add(self, p, made):
        key = p["wiki"], p["title"]
        self.wikis.add(p["wiki"])
        if made:
            self.made[key] = p["title"]
            self.titles[re.sub(r"^[^:]*:", "", p["title"]).casefold() if p["ns"] else p["title"].casefold()] = p["title"]
            self.sites.update(p["sites"])
        else:
            self.edited.add(key)
        if p["ns"] in (2, 3):
            self.users.add(p["title"].split(":", 1)[1].split("/")[0])

    def finish(self):
        self.times = sorted(stamp(e["time"]) for e in self.edits)


def close_edits(a, b):
    found = []
    for time in a.times:
        i = bisect_left(b.times, time)
        if any(abs(time - other) <= near for other in b.times[max(0, i - 1):i + 1]):
            found.append(int(time // day))
    return len(found), len(set(found))


# the signals for two users, in plain words
def hints(a, b, shared, page_gap, any_gap):
    found = []
    if shared:
        found.append(f"Edited {many(shared, 'same page')}, closest edits {span(page_gap)} apart")
    again = [title for key, title in a.made.items() if key in b.made]
    if again:
        found.append(f"Both made the same page on one project: {many(len(again), 'page')}, like {short(again[0])}")
    same = [title for key, title in a.titles.items() if key in b.titles and title not in again]
    if same:
        found.append(f"Made pages with the same title on different projects: {len(same):,}, like {short(same[0])}")
    for one, two in ((a, b), (b, a)):
        both = [key for key in one.edited if key in two.made]
        if both:
            found.append(f"{one.name} edited {many(len(both), 'page')} that {two.name} made")
        if two.name in one.users:
            found.append(f"{one.name} edited the user or talk page of {two.name}")
    if a.items & b.items:
        found.append(f"Worked on {many(len(a.items & b.items), 'same Wikidata item')}")
    sites = sorted(s for s in a.sites & b.sites if not is_common(s))
    if sites:
        found.append(f"Linked {many(len(sites), 'same website')} in pages they made: {', '.join(sites[:3])}")
    texts = sorted(a.summaries.keys() & b.summaries.keys(), key=len, reverse=True)
    if texts:
        found.append(f"Wrote {len(texts):,} same edit {'summary' if len(texts) == 1 else 'summaries'}, like “{short(a.summaries[texts[0]])}”")
    count, days = close_edits(a, b)
    if count:
        found.append(f"{a.name} made {many(count, 'edit')} within 10 minutes of {b.name}, on {many(days, 'day')}, closest {span(any_gap)}")
    for one, two in ((a, b), (b, a)):
        if one.times and two.times and 0 <= two.times[0] - one.times[-1] <= 7 * day:
            found.append(f"{two.name} started {span(two.times[0] - one.times[-1])} after the last edit of {one.name}")
    if a.registered and b.registered:
        gap = abs((datetime.fromisoformat(a.registered) - datetime.fromisoformat(b.registered)).total_seconds())
        if gap <= day:
            found.append(f"Registered {span(gap)} apart")
    if min(len(a.edits), len(b.edits)) >= 20:
        same_hours = sum(min(x / len(a.edits), y / len(b.edits)) for x, y in zip(a.hours, b.hours))
        if same_hours >= .6:
            found.append(f"Edit at the same hours of the day, {same_hours:.0%} alike")
    if min(len(a.edits), len(b.edits)) >= 5:
        tags = [t for t in a.tags if a.tags[t] >= len(a.edits) / 2 and b.tags[t] >= len(b.edits) / 2]
        if tags:
            found.append(f"Mostly edit the same way: {', '.join(sorted(tags)[:4])}")
    if not a.temp and not b.temp and SequenceMatcher(None, a.name.casefold(), b.name.casefold()).ratio() >= .8:
        found.append("Have similar names")
    return found


def is_common(site):
    return any(site == s or site.endswith("." + s) for s in common_sites)


# rows that at least two users have
def table(users, value):
    rows = defaultdict(dict)
    for u in users:
        for key, n in value(u).items():
            rows[key][u.name] = n
    return {key: found for key, found in rows.items() if len(found) > 1}


def compare(pages, items, infos, maker):
    people = {u["user"]: Person(u) for u in infos}
    shared, close, together, everything, counts = [], {}, defaultdict(int), [], defaultdict(Counter)
    for p in pages:
        made = maker(p)
        for name in {e["user"] for e in p["edits"]}:
            people[name].add(p, name == made)
        for e in p["edits"]:
            u = people[e["user"]]
            everything.append(e)
            u.edits.append(e)
            u.hours[int(e["time"][8:10])] += 1
            # the mw- ones are about the edit, not about how it was made
            u.tags.update(t for t in e["tags"] if not t.startswith("mw-"))
            text = summary(e, p["wiki"])
            if text:
                u.summaries.setdefault(text.casefold(), text)
                counts[e["user"]][text.casefold()] += 1
        found = gaps(p["edits"])
        for pair, gap in found.items():
            together[pair] += 1
            close[pair] = min(close.get(pair, 1 << 40), gap)
        if found:
            shared.append({
                "wiki": p["wiki"], "id": p["id"], "title": p["title"], "state": p["state"], "gap": min(found.values()),
                "users": sorted({e["user"] for e in p["edits"]}), "edits": [{"user": e["user"], "at": wiki.iso(e["time"]), "id": e["id"]} for e in p["edits"][-50:]],
            })
    for q, x in items.items():
        for name in {d["user"] for d in x["did"]} | {k["by"] for k in x["links"]}:
            if name in people:
                people[name].items.add(q)
    everything.sort(key=lambda e: e["time"])
    closest, users = gaps(everything), list(people.values())
    for u in users:
        u.finish()
    pairs = []
    for a, b in combinations(users, 2):
        pair = tuple(sorted((a.name, b.name)))
        pairs.append({"a": a.name, "b": b.name, "hints": hints(a, b, together[pair], close.get(pair), closest.get(pair))})
    tags = table(users, lambda u: {t: round(100 * n / len(u.edits)) for t, n in u.tags.items()})
    texts = table(users, lambda u: counts[u.name])
    return {
        "pairs": sorted(pairs, key=lambda p: -len(p["hints"])), "pages": sorted(shared, key=lambda s: s["gap"]), "hours": {u.name: u.hours for u in users},
        "tags": [{"tag": t, "users": found} for t, found in sorted(tags.items(), key=lambda x: -min(x[1].values()))[:20]],
        "summaries": [{"text": next(u.summaries[t] for u in users if t in u.summaries), "users": found} for t, found in sorted(texts.items(), key=lambda x: -sum(x[1].values()))[:50]],
        "days": per_day(users),
    }


# edits on each day, or each month when it's a long time
def per_day(users):
    times = [t for u in users for t in u.times]
    if not times:
        return {"labels": [], "users": {}}
    size = 10 if max(times) - min(times) < 60 * day else 7
    label = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()[:size]
    labels, t = [], min(times)
    while label(t) <= label(max(times)):
        if not labels or labels[-1] != label(t):
            labels.append(label(t))
        t += day
    found = {u.name: Counter(map(label, u.times)) for u in users}
    return {"labels": labels, "users": {name: [n[x] for x in labels] for name, n in found.items()}}
