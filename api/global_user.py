from core import wiki
from core.errors import Problem

about = "Global account of a user: home wiki, lock, groups and edits on each wiki"
params = {"user": ("Username", "Max", True)}
reply = {
    "user": "Max", "home": "enwiki", "registered": "2020-01-01T00:00:00Z", "locked": False, "groups": ["global-rollbacker"], "edits": 1200,
    "wikis": [{"wiki": "enwiki", "url": "https://en.wikipedia.org", "edits": 1200, "blocked": False}],
}


def run(args):
    info = wiki.api(wiki.meta, meta="globaluserinfo", guiuser=wiki.username(args), guiprop="groups|merged")["query"]["globaluserinfo"]
    if "missing" in info:
        raise Problem("There is no global account with this name.", 404)
    merged = sorted(info.get("merged", []), key=lambda w: -w.get("editcount", 0))
    return {
        "user": info["name"], "home": info.get("home", ""), "registered": info.get("registration", ""), "locked": bool(info.get("locked")),
        "groups": info.get("groups", []), "edits": sum(w.get("editcount", 0) for w in merged),
        "wikis": [{"wiki": w["wiki"], "url": w.get("url", ""), "edits": w.get("editcount", 0), "blocked": "blocked" in w} for w in merged],
    }
