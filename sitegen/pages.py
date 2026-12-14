"""Turn the data model into pages. Every page states its own title, description and schema."""

from __future__ import annotations

from dataclasses import dataclass, field
from html import escape

from . import schema
from .model import Location, Offer, Service, Site


@dataclass
class Page:
    path: str  # always starts and ends with "/", except /404.html
    title: str
    description: str
    h1: str
    body: str
    trail: list[tuple[str, str]] = field(default_factory=list)
    schemas: list[dict] = field(default_factory=list)
    indexable: bool = True


def _money(site: Site, amount: int) -> str:
    symbol = {"EUR": "€", "USD": "$", "GBP": "£", "BRL": "R$ "}.get(site.currency, site.currency + " ")
    return f"{symbol}{amount}"


def _paragraphs(items) -> str:
    return "\n".join(f"<p>{escape(text)}</p>" for text in items)


def _faq(pairs) -> str:
    if not pairs:
        return ""
    rows = "\n".join(
        f"<details><summary>{escape(q)}</summary><p>{escape(a)}</p></details>" for q, a in pairs
    )
    return f'<section aria-labelledby="faq"><h2 id="faq">Common questions</h2>\n{rows}</section>'


def _offer_table(site: Site, offers: list[Offer], first_column: str) -> str:
    if not offers:
        return ""
    rows = []
    for offer in offers:
        if first_column == "location":
            label, href = offer.location.city, f"/{offer.service.slug}/{offer.location.slug}/"
        else:
            label, href = offer.service.name, f"/{offer.service.slug}/{offer.location.slug}/"
        rows.append(
            f'<tr><th scope="row"><a href="{href}">{escape(label)}</a></th>'
            f"<td>{offer.minutes} min</td><td>from {_money(site, offer.price_from)}</td>"
            f"<td>{escape(offer.lead)}</td></tr>"
        )
    heading = "Clinic" if first_column == "location" else "Service"
    return (
        f'<table><caption>Prices checked on {escape(site.updated)}</caption>'
        f'<thead><tr><th scope="col">{heading}</th><th scope="col">Session</th>'
        f'<th scope="col">Price</th><th scope="col">Lead physiotherapist</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def home(site: Site) -> Page:
    services = "\n".join(
        f'<li><a href="/{item.slug}/">{escape(item.name)}</a><p>{escape(item.summary)}</p></li>'
        for item in site.services
    )
    clinics = "\n".join(
        f'<li><a href="/locations/{place.slug}/">{escape(place.city)}</a>'
        f"<p>{escape(place.address)}. {escape(place.hours)}.</p></li>"
        for place in site.locations
    )
    body = (
        f'<p class="lead">{escape(site.description)}</p>\n'
        f'<section aria-labelledby="services"><h2 id="services">What we treat</h2>'
        f'<ul class="cards">{services}</ul></section>\n'
        f'<section aria-labelledby="clinics"><h2 id="clinics">Clinics</h2>'
        f'<ul class="cards">{clinics}</ul></section>\n'
        f'<p><a href="/contact/">Book a first appointment</a></p>'
    )
    return Page(
        path="/",
        title=f"{site.name}: physiotherapy in {_cities(site)}",
        description=site.description,
        h1=site.tagline,
        body=body,
        schemas=[schema.organization(site), schema.website(site)],
    )


def _cities(site: Site) -> str:
    names = [place.city for place in site.locations]
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]


def service_page(site: Site, item: Service) -> Page:
    offers = site.offers_for_service(item)
    where = ", ".join(offer.location.city for offer in offers)
    body = (
        f'<p class="lead">{escape(item.summary)}</p>\n{_paragraphs(item.body)}\n'
        f'<section aria-labelledby="where"><h2 id="where">Where and how much</h2>'
        f"{_offer_table(site, offers, 'location')}</section>\n{_faq(item.faq)}"
    )
    schemas = [schema.service(site, item, offers)]
    if item.faq:
        schemas.append(schema.faq_page(item.faq))
    return Page(
        path=f"/{item.slug}/",
        title=f"{item.name} | {site.name}",
        description=f"{item.summary} Available in {where}.",
        h1=item.name,
        body=body,
        trail=[("Home", "/"), (item.name, f"/{item.slug}/")],
        schemas=schemas,
    )


def location_page(site: Site, place: Location) -> Page:
    offers = site.offers_at(place)
    body = (
        f'<p class="lead">{escape(place.intro)}</p>\n'
        f"<dl><dt>Address</dt><dd>{escape(place.address)}, {escape(place.postal_code)}</dd>"
        f"<dt>Opening hours</dt><dd>{escape(place.hours)}</dd>"
        f'<dt>Phone</dt><dd><a href="tel:{escape(site.phone.replace(" ", ""))}">{escape(site.phone)}</a></dd></dl>\n'
        f'<section aria-labelledby="treatments"><h2 id="treatments">Treatments at this clinic</h2>'
        f"{_offer_table(site, offers, 'service')}</section>"
    )
    return Page(
        path=f"/locations/{place.slug}/",
        title=f"Physiotherapy in {place.city} | {site.name}",
        description=f"{site.name} {place.city}: {place.address}. {place.hours}. {len(offers)} treatments with prices.",
        h1=f"Physiotherapy in {place.city}",
        body=body,
        trail=[("Home", "/"), ("Clinics", "/locations/"), (place.city, f"/locations/{place.slug}/")],
        schemas=[schema.local_business(site, place)],
    )


def locations_index(site: Site) -> Page:
    items = "\n".join(
        f'<li><a href="/locations/{place.slug}/">{escape(place.city)}</a>'
        f"<p>{escape(place.intro)}</p></li>"
        for place in site.locations
    )
    return Page(
        path="/locations/",
        title=f"Clinics in {_cities(site)} | {site.name}",
        description=f"Addresses, opening hours and treatments at the {site.name} clinics in {_cities(site)}.",
        h1="Our clinics",
        body=f'<ul class="cards">{items}</ul>',
        trail=[("Home", "/"), ("Clinics", "/locations/")],
    )


def offer_page(site: Site, offer: Offer) -> Page:
    item, place = offer.service, offer.location
    others = [o for o in site.offers_for_service(item) if o is not offer]
    also = ""
    if others:
        links = ", ".join(
            f'<a href="/{o.service.slug}/{o.location.slug}/">{escape(o.location.city)}</a>' for o in others
        )
        also = f"<p>Also available in {links}.</p>"
    body = (
        f'<p class="lead">{escape(offer.note)}</p>\n'
        f"<dl><dt>Lead physiotherapist</dt><dd>{escape(offer.lead)}</dd>"
        f"<dt>First session</dt><dd>{offer.minutes} minutes, from {_money(site, offer.price_from)}</dd>"
        f"<dt>Clinic</dt><dd>{escape(place.address)}, {escape(place.postal_code)}</dd>"
        f"<dt>Opening hours</dt><dd>{escape(place.hours)}</dd></dl>\n"
        f'<p>{escape(item.summary)} <a href="/{item.slug}/">How {escape(item.name.lower())} works</a>.</p>\n'
        f'<p><a href="/locations/{place.slug}/">More about the {escape(place.city)} clinic</a>.</p>\n{also}'
    )
    return Page(
        path=f"/{item.slug}/{place.slug}/",
        title=f"{item.name} in {place.city} | {site.name}",
        description=(
            f"{item.name} in {place.city} with {offer.lead}. {offer.minutes}-minute sessions "
            f"from {_money(site, offer.price_from)} at {place.address}."
        ),
        h1=f"{item.name} in {place.city}",
        body=body,
        trail=[("Home", "/"), (item.name, f"/{item.slug}/"), (place.city, f"/{item.slug}/{place.slug}/")],
        schemas=[schema.local_service(site, offer)],
    )


def contact(site: Site) -> Page:
    body = (
        f'<p class="lead">Call <a href="tel:{escape(site.phone.replace(" ", ""))}">{escape(site.phone)}</a> '
        f'or write to <a href="mailto:{escape(site.email)}">{escape(site.email)}</a>. '
        f"We reply within one working day.</p>\n"
        f'<p>Choose a clinic to see its address and hours: '
        + ", ".join(f'<a href="/locations/{p.slug}/">{escape(p.city)}</a>' for p in site.locations)
        + ".</p>"
    )
    return Page(
        path="/contact/",
        title=f"Book an appointment | {site.name}",
        description=f"Book physiotherapy at {site.name} by phone or email. Clinics in {_cities(site)}.",
        h1="Book an appointment",
        body=body,
        trail=[("Home", "/"), ("Contact", "/contact/")],
    )


def not_found(site: Site) -> Page:
    return Page(
        path="/404.html",
        title=f"Page not found | {site.name}",
        description="This page does not exist.",
        h1="Page not found",
        body='<p>The address may have changed. <a href="/">Go to the home page</a>.</p>',
        indexable=False,
    )


def build_pages(site: Site) -> list[Page]:
    pages = [home(site), locations_index(site), contact(site)]
    pages += [service_page(site, item) for item in site.services]
    pages += [location_page(site, place) for place in site.locations]
    pages += [offer_page(site, offer) for offer in site.offers]
    pages.append(not_found(site))
    return pages
