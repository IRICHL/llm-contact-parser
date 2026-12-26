from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup


def validate_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ValueError("Expected an absolute http(s) URL")
    if parts.username is not None or parts.password is not None:
        raise ValueError("URLs containing credentials are not supported")
    return urldefrag(url)[0]


def page_text(html: str, limit: int = 16000) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for node in soup(["script", "style", "noscript", "svg"]):
        node.decompose()
    return soup.get_text(separator="\n", strip=True)[:limit]


def contact_links(html: str, source_url: str) -> list[dict[str, str]]:
    source_url = validate_url(source_url)
    origin = urlsplit(source_url)
    seen = set()
    links = []
    for tag in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        try:
            url = validate_url(urljoin(source_url, tag["href"]))
        except ValueError:
            continue
        parts = urlsplit(url)
        if (parts.scheme, parts.netloc) != (origin.scheme, origin.netloc):
            continue
        if url not in seen:
            links.append({"url": url, "text": tag.get_text(" ", strip=True)[:160]})
            seen.add(url)
        if len(links) >= 100:
            break
    return links


def chosen_contact_url(reply: str, candidates: list[dict[str, str]], source: str) -> str | None:
    """Accept only an actual discovered URL; never invent navigation from model output."""
    reply = reply.strip().strip('"')
    if reply.lower() == "none":
        return None
    try:
        chosen = validate_url(urljoin(source, reply))
    except ValueError:
        return None
    allowed = {item["url"] for item in candidates}
    return chosen if chosen in allowed else None
