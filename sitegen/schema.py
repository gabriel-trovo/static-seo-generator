"""schema.org JSON-LD builders. Each returns a plain dict; render.py serialises them."""

from __future__ import annotations

from .model import Location, Offer, Service, Site


def organization(site: Site) -> dict:
    return {
        "@type": "Organization",
        "@id": site.url("/#org"),
        "name": site.name,
        "url": site.url("/"),
        "description": site.description,
        "telephone": site.phone,
        "email": site.email,
    }


def website(site: Site) -> dict:
    return {
        "@type": "WebSite",
        "@id": site.url("/#site"),
        "url": site.url("/"),
        "name": site.name,
        "inLanguage": site.language,
        "publisher": {"@id": site.url("/#org")},
    }


def local_business(site: Site, location: Location) -> dict:
    return {
        "@type": "LocalBusiness",
        "@id": site.url(f"/locations/{location.slug}/#place"),
        "name": f"{site.name} {location.city}",
        "url": site.url(f"/locations/{location.slug}/"),
        "telephone": site.phone,
        "parentOrganization": {"@id": site.url("/#org")},
        "address": {
            "@type": "PostalAddress",
            "streetAddress": location.address,
            "addressLocality": location.city,
            "postalCode": location.postal_code,
        },
        "geo": {
            "@type": "GeoCoordinates",
            "latitude": location.geo[0],
            "longitude": location.geo[1],
        },
        "openingHours": location.hours,
    }


def service(site: Site, item: Service, offers: list[Offer]) -> dict:
    data = {
        "@type": "Service",
        "name": item.name,
        "description": item.summary,
        "provider": {"@id": site.url("/#org")},
        "areaServed": [offer.location.city for offer in offers],
    }
    if offers:
        data["offers"] = {
            "@type": "AggregateOffer",
            "priceCurrency": site.currency,
            "lowPrice": min(offer.price_from for offer in offers),
            "offerCount": len(offers),
        }
    return data


def local_service(site: Site, offer: Offer) -> dict:
    return {
        "@type": "Service",
        "name": f"{offer.service.name} in {offer.location.city}",
        "description": offer.service.summary,
        "provider": {"@id": site.url(f"/locations/{offer.location.slug}/#place")},
        "areaServed": offer.location.city,
        "offers": {
            "@type": "Offer",
            "priceCurrency": site.currency,
            "price": offer.price_from,
        },
    }


def faq_page(pairs: tuple[tuple[str, str], ...]) -> dict:
    return {
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in pairs
        ],
    }


def breadcrumbs(site: Site, trail: list[tuple[str, str]]) -> dict:
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": index, "name": name, "item": site.url(path)}
            for index, (name, path) in enumerate(trail, start=1)
        ],
    }
