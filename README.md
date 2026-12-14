# static-seo-generator

Builds a multi-page static site from one JSON file, then reads the output back and refuses to call it publishable until the SEO checks pass. Python standard library only.

![A generated service page with breadcrumbs, a price table per clinic and an FAQ](docs/demo-service-page.webp)

## Why

I maintain a group of static sites where the same facts (prices, locations, providers) appear on dozens of pages. Editing HTML by hand means one price ends up different on two pages, and a new page ships without a canonical or with a title copied from its neighbour. So the sites are generated: facts live in one data file, pages are functions of that data, and a check runs on the built files before anything is uploaded.

This repository is that approach reduced to a small tool you can read in one sitting. The demo data is fictitious: Lumen Physio, its addresses, people and prices do not exist.

## What it generates

From [`data/site.json`](data/site.json) (4 services, 3 clinics, 9 offers) the demo produces 20 pages:

| Page type | Count | Structured data |
|---|---|---|
| Home | 1 | Organization, WebSite |
| Service | 4 | Service with AggregateOffer, FAQPage, BreadcrumbList |
| Clinic | 3 | LocalBusiness, BreadcrumbList |
| Service in a city | 9 | Service with Offer, BreadcrumbList |
| Clinics index, contact, 404 | 3 | BreadcrumbList (not on the 404) |

Plus `sitemap.xml`, `robots.txt` and `llms.txt`. Every page gets its own title, meta description, self-referencing canonical and Open Graph tags.

## No doorway pages

A service-in-a-city page exists only when the data has an offer for that pair, and an offer is rejected without a local note. Four services across three clinics could be twelve local pages; the demo builds nine, because the other three combinations have nothing local to say. The similarity check below is the second guard.

## Checks

`python -m sitegen check` parses the built HTML and reports:

- titles outside 15 to 65 characters, descriptions outside 50 to 160
- duplicate titles or descriptions
- pages without exactly one `h1`
- canonicals that are missing, relative or pointing elsewhere
- internal links to pages that were not built
- orphan pages that nothing links to
- sitemap entries that do not match the indexable pages
- JSON-LD that does not parse
- pairs of pages sharing more than 60% of their text (3-word shingles, Jaccard)

The command exits non-zero on any problem, so it works as a CI gate.

## Use

```bash
python -m sitegen build      # writes dist/
python -m sitegen check      # builds, then runs the checks
python -m sitegen serve      # builds and serves at http://localhost:8000
```

Options: `--data path/to/site.json`, `--out folder`, `--port 8000`. Python 3.11 or newer.

## Layout

```
sitegen/
  model.py     dataclasses and the JSON loader with validation
  pages.py     one function per page type
  schema.py    schema.org JSON-LD builders
  render.py    HTML shell, sitemap, robots.txt, llms.txt
  checks.py    reads dist/ back and reports problems
  build.py     writes files
data/site.json fictitious demo data
tests/         pytest suite, 15 tests
```

## Tests

```bash
pip install pytest
pytest
```

The tests build the demo, then break it on purpose (duplicate title, deleted page, cloned page, wrong domain) and assert that each check catches its problem.

## License

MIT
