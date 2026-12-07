import hashlib
import math
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

import httpx

# Tests replace this to avoid real network calls.
TRANSPORT: httpx.BaseTransport | None = None
URL = "https://hn.algolia.com/api/v1/search"


@dataclass
class Candidate:
    title: str
    url: str
    description: str
    points: int
    comments: int
    source_type: str = "hacker_news"


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, parts.query, ""))


def url_hash(url: str) -> str:
    return hashlib.sha256(normalize_url(url).encode()).hexdigest()


def fetch(limit: int = 30) -> list[Candidate]:
    """Front-page stories from Hacker News (public Algolia API, no key needed)."""
    with httpx.Client(timeout=15.0, transport=TRANSPORT) as client:
        res = client.get(URL, params={"tags": "front_page", "hitsPerPage": min(100, max(limit * 3, 30))})
        res.raise_for_status()
    out: list[Candidate] = []
    for hit in res.json().get("hits", []):
        title = (hit.get("title") or "").strip()
        if not title:
            continue
        url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
        points, comments = int(hit.get("points") or 0), int(hit.get("num_comments") or 0)
        out.append(Candidate(title, url, f"{points} points and {comments} comments on Hacker News", points, comments))
    return out


def relevance(title: str, keywords: list[str]) -> tuple[float, list[str]]:
    lowered = f" {title.lower()} "
    matched = [k for k in keywords if f" {k} " in lowered or k in lowered.replace("-", " ").split()]
    matched += [k for k in keywords if " " in k and k in lowered and k not in matched]
    return min(1.0, len(set(matched)) / 2), sorted(set(matched))


def performance(points: int) -> float:
    return min(1.0, math.log10(points + 1) / 3)
