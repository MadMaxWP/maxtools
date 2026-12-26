from core import db, wiki
from core.errors import Problem

about = "Short descriptions of up to 50 articles, from the article or else from Wikidata"
params = {
    "titles": ("Titles with | between them", "Jaipur|Albert Einstein", True),
    "wiki": ("Database name of the wiki, enwiki if you leave it out", "enwiki", False),
}
reply = {"wiki": "enwiki", "descriptions": {"Jaipur": "Capital of Rajasthan, India", "Albert Einstein": "German-born theoretical physicist (1879–1955)"}}


def run(args):
    name = args["wiki"] or "enwiki"
    titles = list(dict.fromkeys(t.strip() for t in args["titles"].split("|") if t.strip()))
    if not 0 < len(titles) <= 50:
        raise Problem("Please give 1 to 50 titles.")
    if name not in db.wikis():
        raise Problem("There is no wiki with this name.", 404)
    return {"wiki": name, "descriptions": wiki.short_descriptions(titles, name, db.wikis()[name][0])}
