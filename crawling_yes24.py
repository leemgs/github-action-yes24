from html import escape
from urllib.parse import urljoin, urlsplit, urlunsplit


def parsing_beautifulsoup(url):
    """Fetch HTML with a finite timeout; reject HTTP errors before parsing."""
    import requests
    from bs4 import BeautifulSoup

    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def extract_book_data(soup):
    """Build escaped issue HTML from complete, YES24-hosted book rows."""
    contents = []
    for book in soup.select(".goodsTxtInfo"):
        anchors = book.select("a")
        prices = book.select(".priceB")
        if not anchors or not prices:
            continue
        name = anchors[0].text.strip()
        price = prices[0].text.strip()
        href = next((a.get("href") for a in anchors[1:] + anchors[:1]
                     if a.get("href") and not a.get("href").startswith("#")), None)
        if not name or not price or not href:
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
        if parsed.username or parsed.password:
            continue
        url = urlunsplit(("https", parsed.netloc, parsed.path, parsed.query, parsed.fragment))
        contents.append(f'<a href="{escape(url, quote=True)}">{escape(name)}</a>, {escape(price)}<br/>\n')

    if not contents:
        raise ValueError("No complete YES24 book rows found; the page layout may have changed.")
    return "".join(contents)
