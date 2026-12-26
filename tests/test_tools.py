import unittest
from unittest.mock import patch

import settings

settings.secret_key = "test"

from app import app
from core import apis, auth, cache, pages, wiki
from core.errors import Problem
from core.wikitext import pieces
from reports.prod_summary import tool as prod
from tools.ip_range_calculator import tool as ip_range
from tools.stats_for_ral import tool as ral
from tools.swmt_cleanup import compare, items
from tools.swmt_cleanup import tool as cleanup


class Tests(unittest.TestCase):
    def setUp(self):
        self.web = app.test_client()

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

    def test_cleanup_names(self):
        self.assertEqual(cleanup.usernames("User:some_user\n\n ~2026-1-2\nSome user"), ["Some user", "~2026-1-2"])
        for bad in ("", "\n".join(f"U{i}" for i in range(11))):
            with self.assertRaises(Problem):
                cleanup.usernames(bad)

    def test_cleanup_accounts(self):
        info = {"name": "A", "merged": [{"wiki": "enwiki", "url": "https://en.wikipedia.org", "editcount": 3}]}
        blocks = lambda site, **p: {"query": {"globalblocks": [{"expiry": "infinity"}] if p["bgtargets"] == "~2026-1-2" else []}}
        with patch.object(wiki, "global_user", return_value=info), patch.object(wiki, "api", side_effect=blocks):
            users = cleanup.accounts(["A", "~2026-1-2"])[0]
        self.assertEqual([(u["temp"], u["global_block"]) for u in users], [(False, ""), (True, "infinity")])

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

    def test_cleanup_gaps(self):
        edits = [{"user": u, "time": f"202601010000{s}"} for u, s in (("A", "00"), ("B", "30"), ("B", "50"), ("A", "55"))]
        self.assertEqual(compare.gaps(edits), {("A", "B"): 5})
        self.assertEqual(compare.gaps(edits[1:3]), {})

    def test_ral_peak(self):
        from datetime import date
        self.assertEqual(ral.peak({date(2026, 1, 1): 2, date(2026, 1, 30): 3, date(2026, 1, 31): 4}), ["2026-01-30", 7])


if __name__ == "__main__":
    unittest.main()
