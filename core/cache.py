import json
import threading
import time
import zlib
from collections import defaultdict

from core import wiki

# answers live in memory, a restart empties it
most = 64 * 1024 * 1024
kept = {}
locks = defaultdict(threading.Lock)


# the same search is only done once at a time. fresh does it again, but not more than once a minute
def answer(url, args, seconds, make, fresh=False):
    key = (url, *sorted(args.items()))
    with locks[key]:
        now = time.time()
        old = kept.get(key)
        if not old or now > old["until"] or (fresh and now - old["at"] > 60):
            try:
                data = {"at": wiki.iso(wiki.now()), **make(args)}
            except Exception:
                locks.pop(key, None)
                raise
            old = {"at": now, "until": now + seconds, "url": url, "args": args, "data": zlib.compress(json.dumps(data).encode())}
            kept[key] = old
            clean()
    return zlib.decompress(old["data"])


def clean():
    size, now = 0, time.time()
    for key, x in sorted(kept.items(), key=lambda x: -x[1]["at"]):
        size += len(x["data"])
        if now > x["until"] or size > most:
            kept.pop(key, None)
            locks.pop(key, None)


def recent(url):
    now = time.time()
    found = sorted((x for x in list(kept.values()) if x["url"] == url and now < x["until"]), key=lambda x: -x["at"])
    return [{"form": x["args"], "at": wiki.iso(time.gmtime(x["at"]))} for x in found[:10]]
