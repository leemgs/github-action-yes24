import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from crawling_yes24 import extract_book_data, parsing_beautifulsoup


def tag(text="", href=None):
    obj = Mock()
    obj.text = text
    obj.get.side_effect = lambda key: href if key == "href" else None
    return obj


def book(anchors, prices):
    obj = Mock()
    obj.select.side_effect = lambda key: anchors if key == "a" else prices
    return obj


def soup(rows):
    obj = Mock()
    obj.select.return_value = rows
    return obj


class CrawlerTest(unittest.TestCase):
    def test_complete_and_incomplete_rows(self):
        valid = book([tag("C & Python"), tag(href="/Product/Goods/123?a=1&b=2")],
                     [tag("12,000원")])
        broken = book([tag("Missing price")], [])
        result = extract_book_data(soup([broken, valid]))
        self.assertIn("C &amp; Python", result)
        self.assertIn("https://www.yes24.com/Product/Goods/123?a=1&amp;b=2", result)
        self.assertNotIn("Missing price", result)

    def test_single_anchor_row(self):
        row = book([tag("Book", "/Product/Goods/99")], [tag("1000")])
        self.assertIn("/Product/Goods/99", extract_book_data(soup([row])))

    def test_malformed_links_do_not_abort_valid_rows(self):
        malformed = [book([tag("Bad link", href)], [tag("1000")])
                     for href in ("https://[broken", "https://yes24.com:notaport/book")]
        valid = book([tag("Valid book", "/Product/Goods/99")], [tag("1000")])
        result = extract_book_data(soup(malformed + [valid]))
        self.assertIn("/Product/Goods/99", result)
        self.assertNotIn("Bad link", result)
        with self.assertRaisesRegex(ValueError, "No complete"):
            extract_book_data(soup(malformed))

    def test_invalid_or_empty_results_do_not_post(self):
        external = book([tag("Book", "https://example.org/")], [tag("1000")])
        with self.assertRaisesRegex(ValueError, "No complete"):
            extract_book_data(soup([external]))
        with self.assertRaises(ValueError):
            extract_book_data(soup([]))

    def test_fetch_timeout_and_http_error(self):
        response = Mock()
        response.raise_for_status.side_effect = RuntimeError("HTTP error")
        requests = SimpleNamespace(get=Mock(return_value=response))
        bs4 = SimpleNamespace(BeautifulSoup=Mock())
        with patch.dict("sys.modules", {"requests": requests, "bs4": bs4}):
            with self.assertRaises(RuntimeError):
                parsing_beautifulsoup("https://www.yes24.com/")
        requests.get.assert_called_once_with("https://www.yes24.com/", timeout=30)
        bs4.BeautifulSoup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
