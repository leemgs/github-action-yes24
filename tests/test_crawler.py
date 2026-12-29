import unittest
from importlib.util import find_spec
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
    obj.select_one.return_value = None  # No #yesNewList on legacy pages.
    obj.select.return_value = rows
    return obj


class CrawlerTest(unittest.TestCase):
    def test_current_list_uses_title_link_and_sale_price(self):
        page = Mock()
        listing = page.select_one.return_value
        row = Mock()
        listing.select.return_value = [row]
        title = tag("C & Python", "/product/goods/123")
        sale = Mock()
        sale.get_text.return_value = "19,800원"
        row.select_one.side_effect = {
            ".info_name a.gd_name[href]": title,
            ".info_price strong.txt_num": sale,
        }.get
        self.assertEqual(extract_book_data(page),
                         '<a href="https://www.yes24.com/product/goods/123">C &amp; Python</a>, 19,800원<br/>\n')
        page.select_one.assert_called_once_with("#yesNewList")
        listing.select.assert_called_once_with(":scope > li[data-goods-no]")

    def test_access_challenge_with_success_status(self):
        page = Mock()
        requests = SimpleNamespace(get=Mock(return_value=Mock(text="challenge")))
        bs4 = SimpleNamespace(BeautifulSoup=Mock(return_value=page))
        with patch.dict("sys.modules", {"requests": requests, "bs4": bs4}):
            for title in ("Access Denied", "접근이 제한되었습니다", "Just a moment..."):
                page.title.get_text.return_value = title
                with self.subTest(title=title), self.assertRaisesRegex(ValueError, "access restriction"):
                    parsing_beautifulsoup("https://www.yes24.com/")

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


@unittest.skipUnless(find_spec("bs4"), "Install requirements.txt for HTML parsing tests")
class HtmlTest(unittest.TestCase):
    @staticmethod
    def parse(html):
        from bs4 import BeautifulSoup
        return extract_book_data(BeautifulSoup(html, "html.parser"))

    def test_only_new_books_and_selling_price(self):
        row = """
        <li data-goods-no="123">
          <div class="info_name">
            <a href="/search">Other</a>
            <a class="gd_name" href="/product/goods/123?a=1&amp;b=2">C &amp; &lt;Python&gt;</a>
            <a href="/product/goods/123">새창이동</a>
          </div>
          <div class="info_price">
            <span class="txt_sale">10%</span>
            <strong class="txt_num"><em class="yes_b">19,800</em>원</strong>
            <span class="txt_num dash">22,000원</span>
            <span class="yPoint">1,100원</span>
          </div>
        </li>"""
        html = f'<ul>{row}</ul><ul id="yesNewList">{row}</ul>'
        self.assertEqual(self.parse(html),
                         '<a href="https://www.yes24.com/product/goods/123?a=1&amp;b=2">'
                         'C &amp; &lt;Python&gt;</a>, 19,800원<br/>\n')

    def test_ignore_bad_rows_without_mixing_fields(self):
        def row(href, price):
            return (f'<li data-goods-no="1"><div class="info_name">'
                    f'<a class="gd_name" href="{href}">Book</a></div>'
                    f'<div class="info_price"><strong class="txt_num">{price}</strong></div></li>')

        broken = "".join(row(link, "100원") for link in (
            "", "#", "//yes24.com.evil.org/", "javascript:void(0)",
            "https://user@yes24.com/", "https://[broken", "https://yes24.com:bad/",
        )) + row("/product/goods/1", "원")
        with self.assertRaisesRegex(ValueError, "No complete"):
            self.parse(f'<ul id="yesNewList">{broken}</ul>')
        valid = row("http://www.yes24.com/product/goods/1", "100원")
        self.assertEqual(self.parse(f'<ul id="yesNewList">{broken}{valid}</ul>'),
                         '<a href="https://www.yes24.com/product/goods/1">Book</a>, 100원<br/>\n')

    def test_empty_current_list_does_not_use_legacy_sidebar(self):
        legacy = '<div class="goodsTxtInfo"><a href="/Product/Goods/1">Book</a><b class="priceB">100원</b></div>'
        self.assertIn("Book", self.parse(legacy))
        with self.assertRaisesRegex(ValueError, "No complete"):
            self.parse('<ul id="yesNewList"></ul>' + legacy)


if __name__ == "__main__":
    unittest.main()
