from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import requests

from core import db, wiki
from core.errors import Problem

# the filter log is not in the database, so every wiki is asked for every account
most = 200
most_hits = 50
central = "metawiki"


# attached: {user: [(wiki, url)]}, wikis with the most edits first
def find(attached):
    jobs = [(user, name, url) for user, wikis in attached.items() for name, url in wikis]
    jobs.sort(key=lambda job: attached[job[0]].index(job[1:]))
    jobs, left = jobs[:most], jobs[most:]
    hits, more, closed, stop = [], [], set(), []

    def ask(job):
        user, name, url = job
        if stop:
            return left.append(job)
        try:
            data = wiki.api(url, list="abuselog", afluser=user, afllimit=most_hits, aflprop="ids|filter|user|title|action|result|timestamp|revid")
        except Problem as e:
            if e.status != 503:
                return closed.add(name)
            # too many requests, leave the wikis alone
            stop.append(True)
            return left.append(job)
        except requests.RequestException:
            return left.append(job)
        hits.extend({"wiki": name, **hit} for hit in data["query"]["abuselog"] if hit["user"] == user)
        if "continue" in data:
            more.append(f"{user} on {name}")

    # slow on purpose, the wikis are shared
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(ask, jobs))
    kinds = numbers(hits)
    hits.sort(key=lambda hit: hit["timestamp"], reverse=True)
    return {
        "hits": [row(hit, *kinds(hit)) for hit in hits], "more": sorted(more), "closed": sorted(closed),
        "left": sorted({name for _, name, _ in left}), "sites": {name: url for _, name, url in jobs},
    }


def row(hit, kind, number):
    return {
        "wiki": hit["wiki"], "user": hit["user"], "at": hit["timestamp"], "filter": hit.get("filter", ""), "kind": kind, "number": number,
        "log": hit.get("id", ""), "title": hit.get("title", ""), "action": hit.get("action", ""), "revid": hit.get("revid", 0),
        "result": [r for r in hit.get("result", "").split(",") if r],
    }


# the api only gives the number of a filter on some wikis, on the others it's found by name
def numbers(hits):
    names = defaultdict(set)
    for hit in hits:
        names[hit["wiki"]].add(hit.get("filter", ""))
        names[central].add(hit.get("filter", ""))
    found, _ = db.on_wikis(names if hits else [], lambda conn, name: db.rows(
        conn, f"SELECT af_id, af_public_comments, af_global FROM abuse_filter WHERE af_public_comments IN ({', '.join(['%s'] * len(names[name]))})", sorted(names[name]),
    ))
    shared = {(str(number), text) for number, text, everywhere in found.get(central, []) if everywhere}

    def kind(hit):
        number, text, name = str(hit.get("filter_id", "")), hit.get("filter", ""), hit["wiki"]
        if number.startswith("global-"):
            return "global", number.removeprefix("global-")
        if number:
            return ("global" if name == central and (number, text) in shared else "local"), number
        own = {str(n) for n, t, everywhere in found.get(name, []) if t == text and not (name == central and everywhere)}
        other = {n for n, t in shared if t == text}
        if bool(own) == bool(other):
            return "", ""
        numbers = own or other
        return "local" if own else "global", numbers.pop() if len(numbers) == 1 else ""

    return kind
