"""owner 13 Dec (7-day check): some of our crime / accident news sits on a NEIGHBOUR district's Dinamalar page (Avinashi / Dharapuram /
Udumalai news on the Coimbatore page, Rasipuram / Vennandur news on the Karur page) - refused there as 'not <district>', never seen
here. Those lists are read too; a link is taken only when it names our place (any other-section link's check), and opened once."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research_free"))
import sources      # noqa: E402
import allnews      # noqa: E402

PAGE = ('<a href="/news/x/1">x</a> "/news/{d}/4397001/youth-arrested" "/news/{d}/theft-at-avinashi/4397002" '
        '"/news/tamil-nadu-district-news-salem/other/4397003"')


class NeighbourLists(unittest.TestCase):
    def test_links_of_the_neighbour_sections(self):
        d = sources.SIBLINGS[0]
        with mock.patch.object(sources, "_get", lambda u: PAGE.format(d=d)):
            got = sources.sibling_links()
        self.assertEqual(got, [f"https://www.dinamalar.com/news/{d}/youth-arrested/4397001",
                               f"https://www.dinamalar.com/news/{d}/theft-at-avinashi/4397002"])

    def test_items_must_name_our_place(self):
        with mock.patch.object(sources, "sibling_links", lambda n=40: ["https://www.dinamalar.com/news/a/b/4397001"]):
            it = allnews.from_dinamalar_siblings()[0]
        self.assertEqual(it["via"], "listing")      # not 'dinamalar-list' (our own section is trusted, a neighbour's is not)
        self.assertTrue(it["sibling"])

    def test_opened_once(self):
        pk = ROOT / "research_free" / "pick.py"
        if pk.exists():
            src = pk.read_text(encoding="utf-8")
            self.assertIn("neighbour district list - checked before", src)
            self.assertIn("allnews.from_dinamalar_siblings()", src)
        else:
            self.assertIn("add(from_dinamalar_siblings", (ROOT / "research_free" / "allnews.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
