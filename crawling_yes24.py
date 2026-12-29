import re
from html import escape
from urllib.parse import urljoin, urlsplit, urlunsplit


def parsing_beautifulsoup(url):
    """Fetch HTML with a finite timeout; reject HTTP errors before parsing."""
    import requests
    from bs4 import BeautifulSoup

    response = requests.get(url, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    # Some access challenges return HTTP 200. Do not log the response body.
    title = soup.title.get_text(strip=True).casefold() if soup.title else ""
    if any(marker in title for marker in (
        "access denied", "just a moment", "captcha", "too many requests",
        "접근 제한", "접근이 제한", "비정상적인 접근",
    )):
        raise ValueError("Possible YES24 access restriction or challenge page.")
    return soup


def _book_rows(soup):
    """Yield title, sale price and link from the same book."""
    listing = soup.select_one("#yesNewList")
    if listing is not None:
        # Recommended books outside this list use the same item markup.
        for book in listing.select(":scope > li[data-goods-no]"):
            title = book.select_one(".info_name a.gd_name[href]")
            sale = book.select_one(".info_price strong.txt_num")
            if title is None or sale is None:
                continue
            price = sale.get_text(strip=True)
            if not re.fullmatch(r"[0-9]+(?:,[0-9]{3})*원", price):
                continue
            yield title.text.strip(), price, title.get("href").strip()
        return

    # Legacy layout may put the detail link on a separate anchor.
    for book in soup.select(".goodsTxtInfo"):
        anchors = book.select("a")
        prices = book.select(".priceB")
        if not anchors or not prices:
            continue
        name = anchors[0].text.strip()
        price = prices[0].text.strip()
        href = next((a.get("href") for a in anchors[1:] + anchors[:1]
                     if a.get("href") and not a.get("href").startswith("#")), None)
        yield name, price, href


def extract_book_data(soup):
    """Build escaped issue HTML from complete, YES24-hosted book rows."""
    contents = []
    for name, price, href in _book_rows(soup):
        if not name or not price or not href or href.startswith("#"):
            continue
        try:
            parsed = urlsplit(urljoin("https://www.yes24.com/", href))
            host = parsed.hostname or ""
            # Accessing port also validates malformed explicit port values.
            parsed.port
        except ValueError:
            # A single malformed link must not discard other valid book rows.
            continue
        if parsed.scheme not in ("http", "https") or not (host == "yes24.com" or host.endswith(".yes24.com")):
            continue
        if parsed.username is not None or parsed.password is not None:
            continue
        url = urlunsplit(("https", parsed.netloc, parsed.path, parsed.query, parsed.fragment))
        contents.append(f'<a href="{escape(url, quote=True)}">{escape(name)}</a>, {escape(price)}<br/>\n')

    if not contents:
        raise ValueError("No complete YES24 book rows found; the page layout may have changed.")
    return "".join(contents)
