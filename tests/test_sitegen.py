import copy
import json
from pathlib import Path

import pytest

from sitegen.build import build_site
from sitegen.checks import check_site, read_site, similarity
from sitegen.model import DataError, load_site

DATA = Path(__file__).resolve().parent.parent / "data" / "site.json"


@pytest.fixture()
def raw():
    return json.loads(DATA.read_text(encoding="utf-8"))


def build(tmp_path, raw):
    data_file = tmp_path / "site.json"
    data_file.write_text(json.dumps(raw), encoding="utf-8")
    out = tmp_path / "dist"
    site = build_site(data_file, out)
    return site, out


def test_demo_site_builds_and_passes_every_check(tmp_path, raw):
    site, out = build(tmp_path, raw)
    assert check_site(out, site.base_url) == []


def test_local_pages_exist_only_where_there_is_an_offer(tmp_path, raw):
    _site, out = build(tmp_path, raw)
    assert (out / "post-surgery-rehabilitation" / "cork" / "index.html").is_file()
    # Galway has no post-surgery offer in the data, so no page is invented for it.
    assert not (out / "post-surgery-rehabilitation" / "galway").exists()


def test_sitemap_matches_indexable_pages(tmp_path, raw):
    site, out = build(tmp_path, raw)
    sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
    pages = read_site(out)
    indexable = [page for page in pages if page.indexable]
    assert sitemap.count("<loc>") == len(indexable)
    assert site.base_url + "/404.html" not in sitemap
    assert all(site.base_url + page.path in sitemap for page in indexable)


def test_every_page_has_parseable_json_ld_with_breadcrumbs(tmp_path, raw):
    _site, out = build(tmp_path, raw)
    for page in read_site(out):
        if page.path in ("/", "/404.html"):
            continue
        graph = json.loads(page.json_ld[0])["@graph"]
        crumbs = [node for node in graph if node["@type"] == "BreadcrumbList"]
        assert len(crumbs) == 1, page.path
        assert crumbs[0]["itemListElement"][-1]["item"].endswith(page.path)


def test_text_is_escaped(tmp_path, raw):
    raw["services"][0]["name"] = 'Knees & "ankles" <script>'
    _site, out = build(tmp_path, raw)
    html = (out / raw["services"][0]["slug"] / "index.html").read_text(encoding="utf-8")
    assert "<script>" not in html.split("</head>")[1]
    assert "Knees &amp; &quot;ankles&quot; &lt;script&gt;" in html


def test_check_reports_duplicate_titles(tmp_path, raw):
    raw["services"][1]["name"] = raw["services"][0]["name"]
    site, out = build(tmp_path, raw)
    problems = check_site(out, site.base_url)
    assert any("same title as" in problem for problem in problems)


def test_check_reports_broken_links_and_orphans(tmp_path, raw):
    site, out = build(tmp_path, raw)
    (out / "contact" / "index.html").unlink()
    problems = check_site(out, site.base_url)
    assert any("broken internal link /contact/" in problem for problem in problems)

    orphan = out / "hidden" / "index.html"
    orphan.parent.mkdir()
    orphan.write_text(
        (out / "locations" / "index.html").read_text(encoding="utf-8").replace("/locations/\"", "/hidden/\""),
        encoding="utf-8",
    )
    problems = check_site(out, site.base_url)
    assert any(problem.startswith("/hidden/: orphan page") for problem in problems)


def test_check_reports_near_duplicate_pages(tmp_path, raw):
    site, out = build(tmp_path, raw)
    source = out / "sports-injury-rehab" / "cork" / "index.html"
    clone = out / "sports-injury-rehab" / "cork-copy" / "index.html"
    clone.parent.mkdir()
    clone.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    problems = check_site(out, site.base_url)
    assert any("of the text is shared" in problem for problem in problems)


def test_check_reports_long_titles_and_wrong_canonicals(tmp_path, raw):
    raw["services"][0]["name"] = "Sports injury rehabilitation and return to play for field sports"
    site, out = build(tmp_path, raw)
    problems = check_site(out, "https://other.example")
    assert any("title has" in problem for problem in problems)
    assert any("canonical is" in problem for problem in problems)


def test_similarity_bounds():
    text = "one two three four five six seven eight"
    assert similarity(text, text) == 1.0
    assert similarity(text, "alpha beta gamma delta epsilon zeta") == 0.0


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda raw: raw["offers"][0].update(service="unknown"), "unknown service"),
        (lambda raw: raw["offers"][0].pop("note"), "missing 'note'"),
        (lambda raw: raw["offers"].append(copy.deepcopy(raw["offers"][0])), "listed twice"),
        (lambda raw: raw["services"][0].update(slug="Bad Slug"), "must be lowercase"),
        (lambda raw: raw["site"].update(base_url="http://example.com"), "https://"),
    ],
)
def test_bad_data_is_rejected_with_a_clear_message(tmp_path, raw, mutate, message):
    mutate(raw)
    data_file = tmp_path / "site.json"
    data_file.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(DataError, match=message):
        load_site(data_file)
