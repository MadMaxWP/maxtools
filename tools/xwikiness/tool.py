import math

from core import wiki
from core.errors import Problem

title = "xWikiness"
about = "How a user's edits are spread over the projects."
where = "Global"
fields = ("user",)
keep = 600


# 0 when every wiki has the same number of edits, 1 when one has them all
def theil(counts):
    average = sum(counts) / len(counts)
    return sum(c / average * math.log(c / average) for c in counts) / (len(counts) * math.log(len(counts)))


def run(args):
    name = wiki.username(args)
    wikis = wiki.global_edits(name)
    if len(wikis) < 2:
        raise Problem("This user has edits on only one project.")
    counts = [w["edits"] for w in wikis]
    for w in wikis:
        w["url"] = wiki.page_url(w["url"], "Special:Contributions/" + name)
    return {
        "user": name, "wikis": wikis, "total": sum(counts), "average": round(sum(counts) / len(counts), 1), "theil": round(theil(counts), 3),
        "above": [[n, sum(c > n for c in counts)] for n in (0, 5, 10, 25, 50, 100, 1000, 10000) if counts[0] > n],
    }
