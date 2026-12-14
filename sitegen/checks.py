"""Checks that run against the built files, not against the templates.

Reading the output back is the point: a check on the templates would pass even
if a template bug produced two pages with the same title.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from itertools import combinations
from pathlib import Path

TITLE_RANGE = (15, 65)
DESCRIPTION_RANGE = (50, 160)
SIMILARITY_LIMIT = 0.6


@dataclass
class Parsed:
    path: str
    title: str = ""
    description: str = ""
    canonical: str = ""
    robots: str = ""
    h1_count: int = 0
    links: list[str] = field(default_factory=list)
    json_ld: list[str] = field(default_factory=list)
    main_text: str = ""

    @property
    def indexable(self) -> bool:
        return "noindex" not in self.robots


class _Reader(HTMLParser):
    def __init__(self, parsed: Parsed) -> None:
        super().__init__(convert_charrefs=True)
        self.page = parsed
        self._stack: list[str] = []
        self._in_json_ld = False
        self._main: list[str] = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        self._stack.append(tag)
        if tag == "meta" and attr.get("name") == "description":
            self.page.description = attr.get("content", "")
        elif tag == "meta" and attr.get("name") == "robots":
            self.page.robots = attr.get("content", "")
        elif tag == "link" and attr.get("rel") == "canonical":
            self.page.canonical = attr.get("href", "")
        elif tag == "h1":
            self.page.h1_count += 1
        elif tag == "a" and attr.get("href"):
            self.page.links.append(attr["href"])
        elif tag == "script" and attr.get("type") == "application/ld+json":
            self._in_json_ld = True
            self.page.json_ld.append("")
        if tag in ("meta", "link", "br", "img", "input"):
            self._stack.pop()

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_json_ld = False
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass

    def handle_data(self, data):
        if self._in_json_ld:
            self.page.json_ld[-1] += data
        elif self._stack and self._stack[-1] == "title":
            self.page.title += data
        elif "main" in self._stack and "nav" not in self._stack:
            self._main.append(data)

    def close(self):
        super().close()
        self.page.main_text = re.sub(r"\s+", " ", " ".join(self._main)).strip()


def read_site(out_dir: Path) -> list[Parsed]:
    pages = []
    for file in sorted(out_dir.rglob("*.html")):
        relative = "/" + file.relative_to(out_dir).as_posix()
        path = relative[: -len("index.html")] if relative.endswith("/index.html") else relative
        parsed = Parsed(path=path)
        reader = _Reader(parsed)
        reader.feed(file.read_text(encoding="utf-8"))
        reader.close()
        pages.append(parsed)
    return pages


def _shingles(text: str, size: int = 3) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i : i + size]) for i in range(max(len(words) - size + 1, 0))}


def similarity(a: str, b: str) -> float:
    left, right = _shingles(a), _shingles(b)
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _target_exists(out_dir: Path, href: str) -> bool:
    clean = href.split("#")[0].split("?")[0]
    if not clean:
        return True
    target = out_dir / clean.lstrip("/")
    if clean.endswith("/"):
        target = target / "index.html"
    return target.is_file()


def check_site(out_dir: str | Path, base_url: str) -> list[str]:
    """Return a list of problems. An empty list means the build is publishable."""
    out_dir = Path(out_dir)
    base_url = base_url.rstrip("/")
    pages = read_site(out_dir)
    problems: list[str] = []

    for page in pages:
        if not TITLE_RANGE[0] <= len(page.title) <= TITLE_RANGE[1]:
            problems.append(f"{page.path}: title has {len(page.title)} characters, expected {TITLE_RANGE}")
        if not DESCRIPTION_RANGE[0] <= len(page.description) <= DESCRIPTION_RANGE[1] and page.indexable:
            problems.append(
                f"{page.path}: description has {len(page.description)} characters, expected {DESCRIPTION_RANGE}"
            )
        if page.h1_count != 1:
            problems.append(f"{page.path}: {page.h1_count} h1 elements, expected 1")
        if page.canonical != base_url + page.path:
            problems.append(f"{page.path}: canonical is '{page.canonical}', expected '{base_url + page.path}'")
        for href in page.links:
            if href.startswith("/") and not _target_exists(out_dir, href):
                problems.append(f"{page.path}: broken internal link {href}")
        for block in page.json_ld:
            try:
                json.loads(block.replace("<\\/", "</"))
            except json.JSONDecodeError as error:
                problems.append(f"{page.path}: JSON-LD does not parse ({error.msg})")

    indexable = [page for page in pages if page.indexable]
    for label, getter in (("title", lambda p: p.title), ("description", lambda p: p.description)):
        seen: dict[str, str] = {}
        for page in indexable:
            value = getter(page)
            if value in seen:
                problems.append(f"{page.path}: same {label} as {seen[value]}")
            seen.setdefault(value, page.path)

    # A page linking to itself (breadcrumbs, navigation) does not count as an inbound link.
    linked = {
        href.split("#")[0]
        for page in pages
        for href in page.links
        if href.startswith("/") and href.split("#")[0] != page.path
    }
    for page in indexable:
        if page.path != "/" and page.path not in linked:
            problems.append(f"{page.path}: orphan page, no internal link points to it")

    sitemap_file = out_dir / "sitemap.xml"
    listed = set(re.findall(r"<loc>([^<]+)</loc>", sitemap_file.read_text(encoding="utf-8"))) if sitemap_file.is_file() else set()
    expected = {base_url + page.path for page in indexable}
    for url in sorted(expected - listed):
        problems.append(f"sitemap.xml: missing {url}")
    for url in sorted(listed - expected):
        problems.append(f"sitemap.xml: lists {url}, which is not an indexable page")

    for first, second in combinations(indexable, 2):
        score = similarity(first.main_text, second.main_text)
        if score > SIMILARITY_LIMIT:
            problems.append(
                f"{first.path} and {second.path}: {score:.0%} of the text is shared, limit is {SIMILARITY_LIMIT:.0%}"
            )

    return problems
