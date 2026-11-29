"""site review 29 Nov - News360 Backend: a long posts list opens with 60 posts and a "Show more" button (a phone had to scroll
through 400 stacked posts), top posts show the whole headline on phones, and the built website file carries the same page."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "dashboard" / "Index.html").read_text(encoding="utf-8")


class PostsListOpensShort(unittest.TestCase):
    def test_sixty_first_then_more_on_request(self):
        self.assertIn("S.more = 60", HTML)
        self.assertIn("list.slice(0, shown)", HTML)
        self.assertNotIn("list.slice(0, 400)", HTML)
        self.assertIn('data-more="1"', HTML)
        self.assertIn("button[data-more]", HTML)      # the one click listener handles it

    def test_the_count_starts_again_when_a_filter_changes(self):
        self.assertIn("[location.pathname, location.hash, S.period, S.page, S.plat, S.sort, S.q].join('|')", HTML)
        self.assertIn("if (S.moreKey !== fkey)", HTML)


class PhoneReading(unittest.TestCase):
    def test_top_posts_show_the_headline_on_its_own_line(self):
        self.assertIn(".toplist .row .tt{order:5;flex:0 0 100%;white-space:normal", HTML)

    def test_list_links_are_easy_to_tap(self):
        self.assertIn("td .pg,.hb .nm{min-height:36px}", HTML)


class BuiltFileIsCurrent(unittest.TestCase):
    def test_the_website_file_was_rebuilt_from_this_page(self):
        for f in ("worker.js", "pages/_worker.js"):
            js = (ROOT / "dashboard" / f).read_text(encoding="utf-8")
            self.assertIn("S.more = 60", js, f)
            self.assertIn("morebtn", js, f)


if __name__ == "__main__":
    unittest.main()
