import unittest
from unittest.mock import patch

import settings

settings.secret_key = "test"

from app import app
from core import auth, pages, wiki
from core.errors import Problem
from reports.prod_summary import tool as prod
from tools.ip_range_calculator import tool as ip_range
from tools.stats_for_ral import tool as ral


class Tests(unittest.TestCase):
    def setUp(self):
        self.web = app.test_client()

    def log_in(self, name):
        with self.web.session_transaction() as session:
            session["user"] = name

    def test_every_tool(self):
        self.log_in("Max")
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
        text = "{{Proposed deletion/dated|concern=No\nsources|timestamp=20260101000000}}"
        with patch.object(wiki, "api_all", return_value=[{"categorymembers": [{"title": "A"}, {"title": "B"}]}]), \
                patch.object(wiki, "texts", return_value={"A": text, "B": "nothing"}):
            self.assertEqual(prod.run({})["rows"], [
                {"title": "A", "reason": "No sources", "kind": "PROD", "since": "2026-01-01T00:00:00Z", "until": "2026-01-08T00:00:00Z"},
            ])

    def test_ral_peak(self):
        from datetime import date
        self.assertEqual(ral.peak({date(2026, 1, 1): 2, date(2026, 1, 30): 3, date(2026, 1, 31): 4}), ["2026-01-30", 7])


if __name__ == "__main__":
    unittest.main()
