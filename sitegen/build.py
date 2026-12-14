"""Write the site to disk."""

from __future__ import annotations

import shutil
from pathlib import Path

from . import render
from .model import Site, load_site
from .pages import build_pages

ROOT = Path(__file__).resolve().parent.parent


def build_site(data_file: str | Path, out_dir: str | Path, assets_dir: str | Path | None = None) -> Site:
    site = load_site(data_file)
    pages = build_pages(site)
    out = Path(out_dir)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)

    for page in pages:
        target = out / page.path.lstrip("/")
        if page.path.endswith("/"):
            target = target / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render.render_page(site, page), encoding="utf-8")

    (out / "sitemap.xml").write_text(render.sitemap(site, pages), encoding="utf-8")
    (out / "robots.txt").write_text(render.robots(site), encoding="utf-8")
    (out / "llms.txt").write_text(render.llms_txt(site, pages), encoding="utf-8")

    assets = Path(assets_dir) if assets_dir else ROOT / "assets"
    if assets.is_dir():
        shutil.copytree(assets, out / "assets")
    return site
