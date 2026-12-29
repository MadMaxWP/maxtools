import re
import time
from difflib import SequenceMatcher
from urllib.parse import parse_qs, quote, unquote, urlsplit

from core import wiki
from core.errors import Problem
from tools.translate_check import page, parser, prepare, targets, translation
from tools.translate_check.rules import rules

title = "Translation checker"
about = "Find and fix mistakes in pages and translations of the Translate extension."
where = "Global"

sites = {
    "meta": "https://meta.wikimedia.org", "mediawiki": "https://www.mediawiki.org", "commons": "https://commons.wikimedia.org",
    "wikidata": "https://www.wikidata.org", "wikimania": "https://wikimania.wikimedia.org", "outreach": "https://outreach.wikimedia.org",
    "incubator": "https://incubator.wikimedia.org", "foundation": "https://foundation.wikimedia.org", "species": "https://species.wikimedia.org",
    "wikifunctions": "https://www.wikifunctions.org", "wikisource": "https://wikisource.org", "betawikiversity": "https://beta.wikiversity.org",
    "test": "https://test.wikipedia.org",
}
most = 500_000
spaces = {}


def run(args):
    site = sites.get(args.get("site", "meta"))
    kind = args.get("kind", "page")
    if kind == "text":
        text = args.get("text", "").replace("\r\n", "\n").rstrip()
        if not text.strip():
            raise Problem("Please paste the wikitext.")
        return check(text, "", site or sites["meta"], None, lookup=targets.find)
    site, name = place(args.get("page", ""), site)
    if kind == "translation":
        return translations(site, name, args.get("language", ""))
    found = load(site, name)
    return check(found["text"], found["title"], site, found["old"], found, targets.find)


def place(name, site):
    name = name.strip()
    if name.startswith(("http://", "https://", "//")):
        link = urlsplit(name)
        site = "https://" + link.netloc.lower().replace(".m.", ".")
        if site not in sites.values():
            raise Problem("Please use a page of one of the projects in the list.")
        name = link.path.removeprefix("/wiki/") if link.path.startswith("/wiki/") else parse_qs(link.query).get("title", [""])[0]
        name = unquote(name)
    name = " ".join(name.replace("_", " ").split()).partition("#")[0].strip()
    if not name:
        raise Problem("Please enter a page.")
    if not site:
        raise Problem("Please pick a project.")
    return site, name


def load(site, name):
    more = {"meta": "siteinfo", "siprop": "namespaces|namespacealiases|usergroups"} if time.time() - spaces.get(site, {}).get("at", 0) > 86400 else {}
    query = wiki.api(site, prop="revisions", rvprop="ids|content|contentmodel", rvslots="main", titles=name,
                     list="logevents", letype="pagetranslation", letitle=name, lelimit=50, **more)["query"]
    if more:
        spaces[site] = {"at": time.time(), "names": read_spaces(query), "vocabulary": read_vocabulary(query)}
    found = query["pages"][0]
    if "invalid" in found:
        raise Problem("This is not a page name.")
    if not found.get("revisions"):
        raise Problem("There is no such page.", 404)
    rev = found["revisions"][0]
    main = rev["slots"]["main"]
    if main.get("contentmodel", "wikitext") != "wikitext":
        raise Problem("This is not a wikitext page.")
    text = main.get("content", "")
    last = next((e for e in query.get("logevents", []) if e.get("action") in ("mark", "unmark")), None)
    old, at = {}, ""
    if last and last["action"] == "mark":
        at = last["timestamp"]
        marked = parser.Page(marked_text(site, last, rev["revid"], text))
        ids = [u.id for u in marked.units if u.id]
        # a broken revision can't tell us which marker belongs to which unit
        old = None if marked.errors or len(ids) != len(set(ids)) else {u.id: u for u in marked.units if u.id} or None
    elif last:
        # unmarking leaves the translations in place
        old = None
    elif parser.marker.search(text):
        # the log stays under the old title after a move
        old = None if wiki.api(site, list="allpages", apnamespace=1198, apprefix=found["title"] + "/", aplimit=1)["query"].get("allpages") else {}
    return {"title": found["title"], "text": text, "old": old, "marked": at, "current": bool(last) and last.get("params", {}).get("revision") == rev["revid"]}


def marked_text(site, entry, now, text):
    rev = entry.get("params", {}).get("revision")
    if rev == now:
        return text
    if not rev:
        return ""
    found = wiki.api(site, prop="revisions", rvprop="content", rvslots="main", revids=rev)["query"].get("pages", [])
    return found[0]["revisions"][0]["slots"]["main"].get("content", "") if found and found[0].get("revisions") else ""


def read_spaces(query):
    names = {}
    for s in query.get("namespaces", {}).values():
        names[s["name"].lower()] = names[s.get("canonical", s["name"]).lower()] = s["id"]
    return names | {s["alias"].lower(): s["id"] for s in query.get("namespacealiases", [])}


def read_vocabulary(query):
    groups = query.get("usergroups", [])
    return {right for g in groups for right in g.get("rights", [])}, {g["name"] for g in groups}


examples = re.compile(r"&lt;/?(?:translate|tvar)\b|<nowiki>[^<]*</?(?:translate|tvar)\b|<nowiki\s*/>(?:translate|late>|tvar)|\{\{\s*tag\s*\|\s*(?:translate|tvar)", re.I)


# lookup finds out which link targets can be translated
def check(text, name, site, old, found=None, lookup=None):
    if len(text) > most:
        raise Problem("This page is too long to check here.")
    info = spaces.get(site, {})
    about_page = {"title": name, "site": site, "spaces": info.get("names"), "old": old, "vocabulary": info.get("vocabulary", ((), ()))}
    checker = page.Checker(text, **about_page)
    issues = checker.run()
    if lookup:
        ready = checker
        if not checker.page.has_tags:
            ready = page.Checker(prepare.run(text, **about_page)[0], **about_page)
            ready.run()
        if ready.asked:
            about_page["links"] = lookup(ready.asked, site)
            checker = page.Checker(text, **about_page)
            issues = checker.run()
    notes = []
    tagged = checker.page.has_tags or any(i.key == "tag-form" for i in issues)
    if checker.redirect:
        notes.append("This page is a redirect.")
    if name and not tagged and re.search(r"/[a-z]{2,3}(-[a-z-]+)?$", name):
        notes.append(f"This looks like a translation. To check the source open {name.rpartition('/')[0]}.")
    if checker.doc:
        notes.append(f"{checker.doc}. Keep identifiers such as user rights, group names and API values unchanged. Check the surrounding instructions and labels for translation.")
    elif checker.space(name) == 10 or "{{{" in checker.plain or re.search(r"<(?:includeonly|onlyinclude)\b", checker.plain):
        notes.append("This page uses template syntax. Preview the suggested changes and test transclusion before marking it.")
    if len(examples.findall(text)) > 1:
        notes.append("This page shows examples of translation tags. Escaped examples are left as they are.")
    if checker.records:
        notes.append("The outside-text check skips lines identified as signed replies or contest entries.")
    # keep changes that need a fresh translation opt-in
    if not tagged:
        safe = prepare.run(text, **about_page)
        whole = safe
    else:
        initial = checker, issues
        safe = page.fix(text, initial=initial, **about_page)
        whole = page.fix(text, everything=True, initial=initial, **about_page) if any(i.edits and i.touches() for i in safe[1]) else safe
    levels = {i.level for i in issues}
    return {
        "title": name, "site": site, "url": wiki.page_url(site, name) if name else "", "tagged": tagged, "notes": notes,
        "state": "save" if "save" in levels else "none" if not tagged else "mark" if "mark" in levels else "bad" if "bad" in levels else "tip" if levels else "good",
        "marked": (found or {}).get("marked", ""), "current": (found or {}).get("current", False), "compared": bool(old), "known": old is not None,
        "issues": together(text, issues, name), "fixed": result(text, *safe, name), "all": result(text, *whole, name) if whole is not safe else None,
        "units": page.units(checker.page, old) if tagged and "save" not in levels else [],
    }


def together(text, issues, name):
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    rows = {}
    for i in issues:
        level, head, what, example = rules[i.key]
        row = rows.setdefault((i.key, i.word), {"key": i.key, "level": level, "title": head, "text": what.replace("{}", i.word), "example": example, "places": []})
        line = page.bisect_right(starts, i.start)
        words = " ".join(text[i.start:i.end].split())
        if len(row["places"]) < 1000:
            row["places"].append({"line": line if i.end else 0, "text": words[:160] + ("..." if len(words) > 160 else ""), "fix": "touches" if i.edits and i.touches() else "safe" if i.edits else ""})
        else:
            row["more"] = row.get("more", 0) + 1
    return list(rows.values())


def result(text, new, left, name):
    return {"text": new, "changes": changes(text, new), "left": together(new, left, name)}


def changes(old, new):
    if old == new:
        return []
    a, b = old.split("\n"), new.split("\n")
    out = []
    for kind, i, j, k, m in SequenceMatcher(None, a, b, len(a) > 2000).get_opcodes():
        if kind != "equal":
            out.append({"line": i + 1, "old": "\n".join(a[i:j]), "new": "\n".join(b[k:m]), "gone": kind == "delete"})
    return out


def translations(site, name, language):
    language = language.strip().lower()
    if not re.fullmatch(r"[a-z]{2,}(-[a-z0-9]+)*", language):
        raise Problem("Please enter a language code, like hi or pt-br.")
    name = name.removesuffix("/" + language)
    found = load(site, name)
    units = {u.id: u for u in parser.Page(found["text"]).units if u.id} if found["current"] else found["old"] or {}
    rows, done, outdated, total, more = [], 0, 0, 0, {}
    for _ in range(6):
        try:
            data = wiki.api(site, list="messagecollection", mcgroup="page-" + found["title"], mclanguage=language, mcprop="definition|translation|tags", mclimit=500, **more)
        except Problem as e:
            if "mcgroup" in str(e):
                raise Problem("This page is not marked for translation.")
            raise
        for m in data["query"].get("messagecollection", []):
            total += 1
            if m.get("translation") is None:
                continue
            old = "fuzzy" in m.get("tags", [])
            done, outdated = done + 1, outdated + old
            id_ = m["key"].rpartition("/")[2].replace("_", " ")
            names = {v.name for v in parser.tvars(units[id_].text)} if id_ in units else None
            issues = translation.check(m["definition"] or "", m["translation"], names if id_ != parser.title_id else set())
            if id_ == parser.title_id:
                issues = [i for i in issues if i[0] in ("tag", "bracket")]
            if old:
                issues.insert(0, ("outdated", ""))
            if issues:
                rows.append({"id": id_, "source": m["definition"], "text": m["translation"], "url": site + "/w/index.php?title=" + quote(m["title"]) + "&action=edit",
                             "issues": [{"level": translation.rules[k][0], "title": translation.rules[k][1], "text": translation.rules[k][2].replace("{}", word)} for k, word in issues]})
        more = data.get("continue")
        if not more:
            break
    if not total:
        raise Problem("This page is not marked for translation.")
    return {"title": found["title"], "url": wiki.page_url(site, found["title"] + "/" + language), "language": language, "total": total, "done": done, "outdated": outdated, "rows": rows, "cut": bool(more)}
