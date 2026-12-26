from core import wiki
from core.errors import Problem
from reports.prod_summary import tool

about = "Is an English Wikipedia article proposed for deletion, why and until when"
params = {"title": ("Title of the article", "Jaipur", True)}
reply = {
    "title": "Jaipur", "proposed": True, "kind": "PROD", "reason": "No sources found.", "by": "Max",
    "since": "2026-12-20T10:00:00Z", "until": "2026-12-27T10:00:00Z",
}


def run(args):
    found = wiki.texts(wiki.enwiki, [args["title"]])
    if not found:
        raise Problem("There is no article with this title.", 404)
    title, text = next(iter(found.items()))
    tag = tool.read(title, text)
    if not tag:
        return {"title": title, "proposed": False}
    return {"title": title, "proposed": True, **{k: tag[k] for k in ("kind", "reason", "by", "since", "until")}}
