"""HTML shell, sitemap, robots.txt and llms.txt."""

from __future__ import annotations

import json
from html import escape

from . import schema
from .model import Site
from .pages import Page


def _json_ld(site: Site, page: Page) -> str:
    graph = list(page.schemas)
    if page.trail:
        graph.append(schema.breadcrumbs(site, page.trail))
    if not graph:
        return ""
    payload = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=2)
    # "</" inside a script element would end it early.
    payload = payload.replace("</", "<\\/")
    return '<script type="application/ld+json">\n' + payload + "\n</script>"


def _breadcrumbs(page: Page) -> str:
    if not page.trail:
        return ""
    parts = []
    for name, path in page.trail[:-1]:
        parts.append(f'<li><a href="{path}">{escape(name)}</a></li>')
    parts.append(f'<li aria-current="page">{escape(page.trail[-1][0])}</li>')
    return f'<nav aria-label="Breadcrumb"><ol class="crumbs">{"".join(parts)}</ol></nav>'


def render_page(site: Site, page: Page) -> str:
    canonical = site.url(page.path)
    robots = "index, follow" if page.indexable else "noindex"
    nav = "".join(f'<li><a href="/{item.slug}/">{escape(item.name)}</a></li>' for item in site.services)
    return f"""<!doctype html>
<html lang="{escape(site.language)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(page.title)}</title>
<meta name="description" content="{escape(page.description)}">
<link rel="canonical" href="{escape(canonical)}">
<meta name="robots" content="{robots}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{escape(site.name)}">
<meta property="og:title" content="{escape(page.title)}">
<meta property="og:description" content="{escape(page.description)}">
<meta property="og:url" content="{escape(canonical)}">
<link rel="stylesheet" href="/assets/site.css">
{_json_ld(site, page)}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header>
<a class="brand" href="/">{escape(site.name)}</a>
<nav aria-label="Main"><ul>{nav}<li><a href="/locations/">Clinics</a></li><li><a href="/contact/">Contact</a></li></ul></nav>
</header>
<main id="main">
{_breadcrumbs(page)}
<h1>{escape(page.h1)}</h1>
{page.body}
</main>
<footer>
<p>{escape(site.name)}. Demo site built from fictitious data.</p>
</footer>
</body>
</html>
"""


def sitemap(site: Site, pages: list[Page]) -> str:
    urls = "\n".join(
        f"  <url><loc>{escape(site.url(page.path))}</loc><lastmod>{escape(site.updated)}</lastmod></url>"
        for page in pages
        if page.indexable
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n"
    )


def robots(site: Site) -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {site.url('/sitemap.xml')}\n"


def llms_txt(site: Site, pages: list[Page]) -> str:
    """A plain-text map of the site for language-model crawlers (llmstxt.org convention)."""
    lines = [f"# {site.name}", "", f"> {site.description}", "", "## Services"]
    lines += [f"- [{item.name}]({site.url(f'/{item.slug}/')}): {item.summary}" for item in site.services]
    lines += ["", "## Clinics"]
    lines += [
        f"- [{place.city}]({site.url(f'/locations/{place.slug}/')}): {place.address}. {place.hours}."
        for place in site.locations
    ]
    lines += ["", "## Notes", f"- Prices checked on {site.updated}.", f"- Contact: {site.phone}"]
    return "\n".join(lines) + "\n"
