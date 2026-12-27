import unittest
from unittest.mock import patch

import settings

settings.secret_key = "test"

from app import app
from core import apis, auth, cache, db, pages, wiki
from core.errors import Problem
from core.wikitext import pieces
from reports.prod_summary import tool as prod
from tools.ip_range_calculator import tool as ip_range
from tools.stats_for_ral import tool as ral
from tools.swmt_cleanup import compare, filters, items
from tools.swmt_cleanup import tool as cleanup


class Tests(unittest.TestCase):
    def setUp(self):
        self.web = app.test_client()
        cleanup.known.clear()

    def log_in(self, name):
        with self.web.session_transaction() as session:
            session["user"] = name

    def test_every_tool(self):
        self.log_in("Max")
        with patch.object(auth, "groups", return_value=["steward"]):
            for url, tool in pages.tools.items():
                self.assertTrue(tool.title and tool.about and callable(tool.run))
                self.assertEqual(self.web.get(url).status_code, 200, url)
                self.assertEqual(self.web.get(url + "page.js").status_code, 200, url)

    def test_login(self):
        self.assertEqual(self.web.get("/users/").location, "/login?next=%2Fusers%2F")
        self.assertEqual(self.web.get("/tools/patroller-gaps/?user=A").location, "/login?next=%2Ftools%2Fpatroller-gaps%2F%3Fuser%3DA")
        self.assertEqual(self.web.post("/reports/g13/run").status_code, 401)
        self.log_in("Somebody")
        self.assertEqual(self.web.get("/users/").status_code, 403)
        with patch.object(settings, "blocked", ["Somebody"]):
            self.assertEqual(self.web.get("/reports/g13/").status_code, 403)
            self.assertEqual(self.web.post("/reports/g13/run").status_code, 403)

    def test_only_goes_to_own_pages(self):
        for bad in ("//example.org", "https://example.org", "/\\example.org"):
            self.assertEqual(auth.safe(bad), "/")
        self.assertEqual(auth.safe("/users/"), "/users/")

    def test_ip_range(self):
        self.assertEqual(ip_range.run({"ips": "192.0.2.1\n192.0.2.200"})["range"], "192.0.2.0/24")
        self.assertEqual(ip_range.run({"ips": "2001:db8::1, 2001:db8::2"})["range"], "2001:db8::/126")
        self.assertTrue(ip_range.run({"ips": "10.0.0.1 192.0.2.1"})["too_big"])
        for bad in ("", "x", "192.0.2.1 2001:db8::1"):
            with self.assertRaises(Problem):
                ip_range.run({"ips": bad})
        self.assertEqual(ip_range.run({"ips": "2001:db8::1", "type": "6"})["range"], "2001:db8::1/128")
        with self.assertRaises(Problem):
            ip_range.run({"ips": "2001:db8::1", "type": "4"})

    def test_username(self):
        self.assertEqual(wiki.username({"user": " some_user "}), "Some user")

    def test_prod(self):
        text = "{{Proposed deletion/dated|concern=Fails [[WP:GNG|notability]]|timestamp=20260101000000|nom=Max}}"
        with patch.object(wiki, "api_all", return_value=[{"categorymembers": [{"title": "A"}, {"title": "B"}]}]), \
                patch.object(wiki, "texts", return_value={"A": text, "B": "nothing"}), \
                patch.object(wiki, "short_descriptions", return_value={"A": "First letter", "B": ""}):
            found = prod.run({})
        self.assertEqual(found["odd"], ["B"])
        self.assertEqual(found["rows"], [{
            "title": "A", "kind": "PROD", "parts": [["Fails ", ""], ["notability", "https://en.wikipedia.org/wiki/WP:GNG"]],
            "reason": "Fails notability", "by": "Max", "tags": 1, "since": "2026-01-01T00:00:00Z", "until": "2026-01-08T00:00:00Z", "short": "First letter",
        }])

    def test_links(self):
        en = "https://en.wikipedia.org/wiki/"
        for text, found in {
            "see WP:GNG.": [["see ", ""], ["WP:GNG", en + "WP:GNG"], [".", ""]],
            "[[:fr:Paris]]": [["fr:Paris", en + "fr:Paris"]],
            "[[#History]]": [["#History", en + "A#History"]],
            "'''[[B]]''' &amp; {{tl|C}}": [["B", en + "B"], [" & ", ""], ["{{C}}", en + "Template:C"]],
            "[https://a.org b] [javascript:x y]": [["b", "https://a.org"], [" [javascript:x y]", ""]],
        }.items():
            self.assertEqual(pieces(text, "A"), found)

    def test_cache(self):
        calls = []
        make = lambda args: calls.append(args) or {"n": len(calls)}
        for fresh, seconds, n in ((False, 60, 1), (False, 60, 1), (True, 60, 1), (False, 60, 1)):
            self.assertIn(f'"n": {n}', cache.answer("/t", {"user": "A"}, seconds, make, fresh).decode())
        cache.kept[("/t", ("user", "A"))]["at"] -= 90
        self.assertIn('"n": 2', cache.answer("/t", {"user": "A"}, 60, make, True).decode())
        self.assertEqual([x["form"] for x in cache.recent("/t")], [{"user": "A"}])
        cache.kept[("/t", ("user", "A"))]["until"] = 0
        self.assertEqual(cache.recent("/t"), [])

    def test_recent(self):
        self.assertEqual(self.web.get("/tools/avs/recent").json, [])
        for url in ("/tools/proxy-checker/", "/tools/global-page-creations/", "/reports/g13/"):
            self.assertEqual(self.web.get(url + "recent").status_code, 404)

    def test_other_tools(self):
        page = self.web.get("/").get_data(as_text=True)
        for name, *_ in settings.others:
            self.assertIn(f"https://{name}.toolforge.org/", page)

    def test_api(self):
        paths = self.web.get("/api/openapi.json").json["paths"]
        self.assertEqual(set(paths), {"/" + name for name in apis.apis})
        self.assertEqual(self.web.get("/api/v1/ip-range?ips=192.0.2.1,192.0.2.200").json["range"], "192.0.2.0/24")
        self.assertEqual(self.web.get("/api/v1/ip-range").status_code, 400)
        self.assertEqual(self.web.get("/api/v1/nope").status_code, 404)

    def test_login_page(self):
        self.assertIn(b"/login/start?next=/users/", self.web.get("/login?next=/users/").data)
        self.assertNotIn(b"evil", self.web.get("/login?next=//evil.org").data)
        self.assertIn(b"Only Max can see them", self.web.get("/login").data)
        self.assertEqual(self.web.get("/oauth-callback").location, "/login?failed")

    def test_groups(self):
        url = "/tools/swmt-cleanup/"
        self.assertEqual(self.web.get(url).status_code, 302)
        self.assertEqual(self.web.post(url + "run").status_code, 401)
        self.log_in("Somebody")
        with patch.object(auth, "groups", return_value=["global-interface-editor"]):
            self.assertIn(b"only for stewards", self.web.get(url).data)
            self.assertEqual(self.web.post(url + "run", data={"users": "A"}).status_code, 403)
            self.log_in("EggRoll97")
            self.assertEqual(self.web.get(url).status_code, 200)
            self.assertEqual(self.web.post(url + "run", data={"users": ""}).json["error"], "Please enter a username.")
            with patch.object(settings, "blocked", ["EggRoll97"]):
                self.assertEqual(self.web.get(url).status_code, 403)

    def test_cleanup_names(self):
        self.assertEqual(cleanup.usernames("User:some_user\n\n ~2026-1-2\nSome user"), ["Some user", "~2026-1-2"])
        for bad in ("", "\n".join(f"U{i}" for i in range(11))):
            with self.assertRaises(Problem):
                cleanup.usernames(bad)

    def test_cleanup_accounts(self):
        info = lambda name: {"name": name, "merged": [{"wiki": "enwiki", "url": "https://en.wikipedia.org", "editcount": 3}]}
        asked = []

        def blocks(site, **p):
            asked.append(p["bgtargets"])
            return {"query": {"globalblocks": [{"target": old, "expiry": "infinity"} for name, old in (("~2026-1-2", "~2026-1-2"), ("New", "Old")) if name in p["bgtargets"].split("|")]}}

        with patch.object(wiki, "global_user", side_effect=info), patch.object(wiki, "api", side_effect=blocks):
            users = cleanup.accounts(["A", "~2026-1-2"])[0]
            self.assertEqual([(u["temp"], u["global_block"]) for u in users], [(False, ""), (True, "infinity")])
            self.assertEqual(asked, ["A|~2026-1-2"])
            self.assertEqual([u["global_block"] for u in cleanup.accounts(["A", "New"])[0]], ["", "infinity"])

    def test_cleanup_domain(self):
        for text, site in {"https://com.example.www.": "example.com", "http://com.example.": "example.com", "https://V4.192.0.2.1.": "192.0.2.1", "mailto:x": ""}.items():
            self.assertEqual(cleanup.domain(text), site, text)

    def test_cleanup_compare(self):
        n = iter(range(1, 99))

        def page(name, title, edits, ns=0, sites=()):
            rows = [{"user": u, "id": next(n), "parent": parent, "time": time, "tags": set(tags), "comment": comment, "reverted": False} for u, time, parent, comment, tags in edits]
            return {"wiki": name, "id": next(n), "ns": ns, "title": title, "state": "delete", "sites": list(sites), "edits": rows}

        mobile = ["mobile edit", "mw-reverted"]
        pages = [
            page("enwiki", "Casino", [("A", "20260101100000", 0, "/* top */ Best casino", mobile), ("B", "20260101100030", 1, "best casino", mobile)], sites=["spam.example", "google.com"]),
            page("frwiki", "casino", [("B", "20260101100500", 0, "", mobile)], sites=["spam.example", "google.com"]),
            page("enwiki", "User talk:A", [("B", "20260101100600", 5, "Undid it", [*mobile, "mw-undo"])], ns=3),
            page("frwiki", "Other", [("C", "20260301000000", 5, "Undid it", ["mw-undo"])]),
        ]
        infos = [{"user": u, "temp": False, "registered": f"2026-01-01T0{i}:00:00+00:00"} for i, u in enumerate("ABC")]
        infos[2]["registered"] = ""
        found = compare.compare(pages, {}, infos, cleanup.maker)
        text = " | ".join(found["pairs"][0]["hints"])
        for part in ("1 same page, closest edits 30 seconds", "different projects: 1", "B edited 1 page that A made", "talk page of A", "1 same website in pages they made: spam.example",
                     "1 same edit summary, like “Best casino”", "A made 1 edit within 10 minutes of B, on 1 day", "Registered 1 hour apart"):
            self.assertIn(part, text)
        self.assertNotIn("google", text)
        self.assertEqual([p["hints"] for p in found["pairs"][1:]], [[], []])
        self.assertEqual(found["tags"], [{"tag": "mobile edit", "users": {"A": 100, "B": 100}}])
        self.assertEqual(found["summaries"], [{"text": "Best casino", "users": {"A": 1, "B": 1}}])

    def test_cleanup_state(self):
        edit = lambda number, parent, reverted=False: {"user": "A", "id": number, "parent": parent, "reverted": reverted}
        for latest, edits, state, diff in (
            (5, [edit(5, 0)], "delete", [0, 5]), (9, [edit(5, 0, True)], "delete", []), (6, [edit(5, 4), edit(6, 5)], "revert", [4, 6]),
            (9, [edit(5, 4, True)], "reverted", []), (9, [edit(5, 4, True), edit(7, 6)], "check", [6, 7]),
        ):
            p = {"id": 1, "ns": 0, "latest": latest, "edits": edits}
            self.assertEqual((cleanup.state(p), cleanup.diff(p)), (state, diff))
        self.assertEqual(cleanup.state({"id": 0, "edits": [edit(5, 0)]}), "deleted")
        for ns in (1, 3, 2600):
            self.assertEqual(cleanup.state({"id": 1, "ns": ns, "latest": 5, "edits": [edit(5, 0)]}), "talk")
        self.assertEqual(cleanup.state({"id": 1, "ns": 3, "latest": 9, "edits": [edit(5, 4, True)]}), "reverted")

    def test_cleanup_items(self):
        self.assertEqual(items.describe("/* wbsetsitelink-add:1|frwiki */ Paris"), {"what": "added link", "wiki": "frwiki", "text": "Paris"})
        for comment, what in {
            "/* wbeditentity-create-item:2|en */ A": "created", "/* wbeditentity:0| */ A": "created", "/* wbsetlabel-set:1|en */ A": "label",
            "/* clientsitelink-remove:1||frwiki */ A": "page deleted", "/* wbsetclaim-create:2||1 */ [[P31]]": "statement", "hello": "edit",
        }.items():
            self.assertEqual(items.describe(comment)["what"], what, comment)

    def test_cleanup_filters(self):
        def log(site, **p):
            if "fr." in site:
                raise Problem("no")
            hit = lambda name, number="", user=p["afluser"]: {"user": user, "filter": name, "filter_id": number, "timestamp": "2026-01-01T00:00:00Z", "result": "warn,tag"}
            return {"query": {"abuselog": [hit("Links", "global-7"), hit("Own", "3"), hit("Spam"), hit("Caps"), hit("Both"), hit("Odd"), hit("Own", "3", "B")]}, "continue": {}}

        names = {"enwiki": [(5, "Caps", 0), (6, "Both", 0)], "metawiki": [(9, "Spam", 1), (10, "Both", 1), (11, "Odd", 0)]}
        with patch.object(wiki, "api", side_effect=log), patch.object(db, "on_wikis", return_value=(names, [])):
            found = filters.find({"A": [("enwiki", "https://en.wikipedia.org"), ("frwiki", "https://fr.wikipedia.org")]})
        self.assertEqual([(h["kind"], h["number"]) for h in found["hits"]], [("global", "7"), ("local", "3"), ("global", "9"), ("local", "5"), ("", ""), ("", "")])
        self.assertEqual((found["closed"], found["more"], found["left"]), (["frwiki"], ["A on enwiki"], []))

    def test_cleanup_gaps(self):
        edits = [{"user": u, "time": f"202601010000{s}"} for u, s in (("A", "00"), ("B", "30"), ("B", "50"), ("A", "55"))]
        self.assertEqual(compare.gaps(edits), {("A", "B"): 5})
        self.assertEqual(compare.gaps(edits[1:3]), {})

    def test_ral_peak(self):
        from datetime import date
        self.assertEqual(ral.peak({date(2026, 1, 1): 2, date(2026, 1, 30): 3, date(2026, 1, 31): 4}), ["2026-01-30", 7])


if __name__ == "__main__":
    unittest.main()
