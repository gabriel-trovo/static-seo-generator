"""Data model and loader. One JSON file describes the whole site."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


class DataError(ValueError):
    """The data file is missing something the generator needs."""


@dataclass(frozen=True)
class Service:
    slug: str
    name: str
    summary: str
    body: tuple[str, ...]
    faq: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Location:
    slug: str
    city: str
    address: str
    postal_code: str
    hours: str
    intro: str
    geo: tuple[float, float]


@dataclass(frozen=True)
class Offer:
    """A service delivered at a location. Only offers get a local landing page."""

    service: Service
    location: Location
    price_from: int
    minutes: int
    lead: str
    note: str


@dataclass(frozen=True)
class Site:
    name: str
    base_url: str
    language: str
    currency: str
    tagline: str
    description: str
    phone: str
    email: str
    updated: str
    services: tuple[Service, ...] = field(default_factory=tuple)
    locations: tuple[Location, ...] = field(default_factory=tuple)
    offers: tuple[Offer, ...] = field(default_factory=tuple)

    def url(self, path: str) -> str:
        return self.base_url.rstrip("/") + path

    def offers_for_service(self, service: Service) -> list[Offer]:
        return [offer for offer in self.offers if offer.service is service]

    def offers_at(self, location: Location) -> list[Offer]:
        return [offer for offer in self.offers if offer.location is location]


def _require(obj: dict, key: str, where: str):
    if key not in obj or obj[key] in ("", None, []):
        raise DataError(f"{where}: missing '{key}'")
    return obj[key]


def _unique(items: list[dict], where: str) -> None:
    seen: set[str] = set()
    for item in items:
        slug = _require(item, "slug", where)
        if slug in seen:
            raise DataError(f"{where}: duplicate slug '{slug}'")
        if slug != slug.lower() or " " in slug:
            raise DataError(f"{where}: slug '{slug}' must be lowercase with hyphens")
        seen.add(slug)


def load_site(path: str | Path) -> Site:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    meta = _require(raw, "site", "root")
    if not str(_require(meta, "base_url", "site")).startswith("https://"):
        raise DataError("site: base_url must start with https://")

    _unique(raw.get("services", []), "services")
    _unique(raw.get("locations", []), "locations")

    services = {
        item["slug"]: Service(
            slug=item["slug"],
            name=_require(item, "name", f"service {item['slug']}"),
            summary=_require(item, "summary", f"service {item['slug']}"),
            body=tuple(_require(item, "body", f"service {item['slug']}")),
            faq=tuple((q, a) for q, a in item.get("faq", [])),
        )
        for item in _require(raw, "services", "root")
    }
    locations = {
        item["slug"]: Location(
            slug=item["slug"],
            city=_require(item, "city", f"location {item['slug']}"),
            address=_require(item, "address", f"location {item['slug']}"),
            postal_code=item.get("postal_code", ""),
            hours=_require(item, "hours", f"location {item['slug']}"),
            intro=_require(item, "intro", f"location {item['slug']}"),
            geo=tuple(item.get("geo", (0.0, 0.0))),
        )
        for item in _require(raw, "locations", "root")
    }

    offers: list[Offer] = []
    pairs: set[tuple[str, str]] = set()
    for item in raw.get("offers", []):
        pair = (_require(item, "service", "offer"), _require(item, "location", "offer"))
        where = f"offer {pair[0]} / {pair[1]}"
        if pair[0] not in services:
            raise DataError(f"{where}: unknown service")
        if pair[1] not in locations:
            raise DataError(f"{where}: unknown location")
        if pair in pairs:
            raise DataError(f"{where}: listed twice")
        pairs.add(pair)
        offers.append(
            Offer(
                service=services[pair[0]],
                location=locations[pair[1]],
                price_from=int(_require(item, "price_from", where)),
                minutes=int(_require(item, "minutes", where)),
                lead=_require(item, "lead", where),
                # No local note, no local page: this is what keeps the site free of doorway pages.
                note=_require(item, "note", where),
            )
        )

    return Site(
        name=_require(meta, "name", "site"),
        base_url=meta["base_url"],
        language=meta.get("language", "en"),
        currency=meta.get("currency", "EUR"),
        tagline=_require(meta, "tagline", "site"),
        description=_require(meta, "description", "site"),
        phone=meta.get("phone", ""),
        email=meta.get("email", ""),
        updated=_require(meta, "updated", "site"),
        services=tuple(services.values()),
        locations=tuple(locations.values()),
        offers=tuple(offers),
    )
