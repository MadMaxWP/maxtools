import time
from datetime import datetime, timezone
from urllib.parse import quote

import requests

import settings
from core.errors import Problem

meta = "https://meta.wikimedia.org"
enwiki = "https://en.wikipedia.org"
# these names work on every wiki
prefixes = {
    1: "Talk:", 2: "User:", 3: "User talk:", 4: "Project:", 5: "Project talk:", 6: "File:", 7: "File talk:", 8: "MediaWiki:",
    9: "MediaWiki talk:", 10: "Template:", 11: "Template talk:", 12: "Help:", 13: "Help talk:", 14: "Category:", 15: "Category talk:",
    100: "Portal:", 118: "Draft:", 119: "Draft talk:", 828: "Module:", 829: "Module talk:",
}


# post, a list of titles can be too long for a url
def api(site, **params):
    r = requests.post(
        site + "/w/api.php", data={"action": "query", "format": "json", "formatversion": 2, **params},
        headers={"User-Agent": settings.user_agent}, timeout=30,
    )
    if r.status_code == 429:
        raise Problem("Too many requests to the wiki right now. Please try again in a minute.", 503)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise Problem(data["error"].get("info", "The wiki returned an error."), 502)
    return data


# every page of the answer
def api_all(site, **params):
    more = {}
    while more is not None:
        data = api(site, **params, **more)
        yield data["query"]
        more = data.get("continue")


def texts(site, titles):
    found = {}
    for i in range(0, len(titles), 50):
        query = api(site, prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[i:i + 50]))["query"]
        for page in query["pages"]:
            if page.get("revisions"):
                found[page["title"]] = page["revisions"][0]["slots"]["main"].get("content", "")
    return found


# english wikipedia only gives its own descriptions, the others come from wikidata
def short_descriptions(titles, name="enwiki", site=enwiki):
    found = dict.fromkeys(titles, "")
    for i in range(0, len(titles), 50):
        query = api(site, prop="description", titles="|".join(titles[i:i + 50]))["query"]
        real = {t: t for t in titles[i:i + 50]} | {n["from"]: n["to"] for n in query.get("normalized", [])}
        texts = {p["title"]: p["description"] for p in query["pages"] if p.get("description")}
        missing = [p["title"] for p in query["pages"] if p["title"] not in texts and "missing" not in p and "invalid" not in p]
        if missing:
            items = api("https://www.wikidata.org", action="wbgetentities", sites=name, titles="|".join(missing),
                        props="descriptions|sitelinks", languages="en", sitefilter=name)["entities"]
            for item in items.values():
                if name in item.get("sitelinks", {}) and "en" in item.get("descriptions", {}):
                    texts[item["sitelinks"][name]["title"]] = item["descriptions"]["en"]["value"]
        for title in titles[i:i + 50]:
            found[title] = texts.get(real[title], "")
    return found


def username(args):
    name = " ".join(args.get("user", "").replace("_", " ").split())
    if not name:
        raise Problem("Please enter a username.")
    return name[0].upper() + name[1:]


def global_user(name, prop="groups|merged"):
    return api(meta, meta="globaluserinfo", guiuser=name, guiprop=prop)["query"]["globaluserinfo"]


# the wikis where the user has edits, most edits first
def global_edits(name):
    info = global_user(name, "merged")
    found = [{"wiki": w["wiki"], "url": w["url"], "edits": w["editcount"]} for w in info.get("merged", []) if w.get("editcount")]
    if not found:
        raise Problem("There is no global account with this name, or it has no edits.", 404)
    return sorted(found, key=lambda w: -w["edits"])


def page_url(site, title):
    return site + "/wiki/" + quote(title.replace(" ", "_"), safe="/:")


# times always go to the browser like 2026-01-31T12:00:00Z
def iso(value):
    if not value:
        return ""
    if isinstance(value, time.struct_time):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", value)
    if isinstance(value, str):
        value = datetime.strptime(value, "%Y%m%d%H%M%S")
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def now():
    return datetime.now(timezone.utc)
