"""
Public healthcare provider registry & geocoding client.
Fetches REAL provider records from:
1. Google Places API (New) — primary source for local doctors/clinics with ratings, review counts, and coordinates
2. OpenStreetMap Overpass API — free open-source fallback for global clinics/doctors
3. US CMS NPI Registry API v2.1 — official US practitioner credentials
And geocodes patient locations using Open-Meteo Geocoding API (with Nominatim fallback).
Never fabricates doctor profiles, fees, ratings, or reviews.
"""

import logging
import math
import os
from typing import Any, Dict, List, Optional, Tuple
import requests

from django.utils import timezone
from .models import DoctorProfile
from .specializations import SPECIALIZATIONS

logger = logging.getLogger(__name__)

SPECIALTY_SEARCH_TERMS: Dict[str, str] = {
    "Cardiology": "Cardiologist",
    "Dermatology": "Dermatologist",
    "Gastroenterology": "Gastroenterologist",
    "Neurology": "Neurologist",
    "Orthopedics": "Orthopedic doctor",
    "Pulmonology": "Pulmonologist",
    "Endocrinology": "Endocrinologist",
    "Nephrology": "Nephrologist",
    "Urology": "Urologist",
    "ENT / Otolaryngology": "ENT specialist",
    "Ophthalmology": "Ophthalmologist",
    "Psychiatry": "Psychiatrist",
    "Obstetrics & Gynecology": "Gynecologist",
    "Rheumatology": "Rheumatologist",
    "Hematology": "Hematologist",
    "General Medicine": "General physician doctor",
}

HTTP_HEADERS = {
    "User-Agent": "HealthAI-DoctorRecommender/1.0 (clinical-decision-support)",
    "Accept": "application/json",
}

US_STATE_ABBREV = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA",
    "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS",
    "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC",
    "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT",
    "virginia": "VA", "washington": "WA", "west virginia": "WV", "wisconsin": "WI",
    "wyoming": "WY", "district of columbia": "DC",
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def map_taxonomy_to_specialization(raw_text: str) -> str:
    """Normalize raw NPI taxonomy or OSM speciality tag to our clinical specialization catalog."""
    if not raw_text:
        return "General Medicine"
    low = raw_text.lower()
    for spec in SPECIALIZATIONS:
        if spec["name"].lower() in low:
            return spec["name"]
        for alias in spec.get("aliases", []):
            if alias in low:
                return spec["name"]
    return raw_text.strip().title()[:120]


_GEOCODE_CACHE: Dict[str, Optional[Dict[str, Any]]] = {}


def geocode_location(location_query: str) -> Optional[Dict[str, Any]]:
    """
    Resolve a city/region string into real coordinates via Open-Meteo Geocoding API,
    with Nominatim fallback and in-memory caching.
    """
    q = (location_query or "").strip()
    if not q:
        return None
    cache_key = q.lower()
    if cache_key in _GEOCODE_CACHE:
        return _GEOCODE_CACHE[cache_key]

    # Try clean primary city token first if comma-separated (e.g. "Mumbai, India" -> "Mumbai")
    primary_token = q.split(",")[0].strip()

    try:
        resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": primary_token, "count": 5, "language": "en", "format": "json"},
            headers=HTTP_HEADERS,
            timeout=5,
        )
        if resp.status_code == 200:
            results = resp.json().get("results") or []
            if results:
                # Prefer entry matching extra tokens if provided (e.g., state/country)
                best = results[0]
                if "," in q:
                    rest = q.split(",", 1)[1].strip().lower()
                    for cand in results:
                        haystack = f"{cand.get('admin1', '')} {cand.get('country', '')} {cand.get('country_code', '')}".lower()
                        if rest in haystack:
                            best = cand
                            break
                geo_res = {
                    "latitude": float(best["latitude"]),
                    "longitude": float(best["longitude"]),
                    "city": best.get("name", primary_token),
                    "state": best.get("admin1", ""),
                    "country": best.get("country", ""),
                    "country_code": best.get("country_code", ""),
                    "display_name": ", ".join(
                        p for p in [best.get("name"), best.get("admin1"), best.get("country")] if p
                    ),
                    "provider": "open_meteo_geocoding",
                }
                _GEOCODE_CACHE[cache_key] = geo_res
                return geo_res
    except Exception as exc:
        logger.warning("Open-Meteo geocoding failed for '%s': %s", q, exc)

    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": q, "format": "json", "limit": 1, "addressdetails": 1},
            headers=HTTP_HEADERS,
            timeout=3,
        )
        if resp.status_code == 200:
            items = resp.json() or []
            if items:
                item = items[0]
                addr = item.get("address", {})
                geo_res = {
                    "latitude": float(item["lat"]),
                    "longitude": float(item["lon"]),
                    "city": addr.get("city") or addr.get("town") or addr.get("village") or primary_token,
                    "state": addr.get("state", ""),
                    "country": addr.get("country", ""),
                    "country_code": str(addr.get("country_code", "")).upper(),
                    "display_name": item.get("display_name", q),
                    "provider": "osm_nominatim",
                }
                _GEOCODE_CACHE[cache_key] = geo_res
                return geo_res
    except Exception as exc:
        logger.warning("Nominatim geocoding failed for '%s': %s", q, exc)

    return None


def fetch_npi_registry_providers(
    specialization: Optional[str] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
    postal_code: Optional[str] = None,
    limit: int = 15,
) -> Dict[str, Any]:
    """
    Fetch real individual licensed practitioners (NPI-1) from US CMS NPI Registry API v2.1.
    Returns {reachable, records, error}.
    """
    params: Dict[str, Any] = {
        "version": "2.1",
        "enumeration_type": "NPI-1",
        "limit": min(max(limit, 1), 50),
    }
    if specialization:
        params["taxonomy_description"] = specialization
    if city:
        params["city"] = city
    if state:
        st_clean = state.strip().lower()
        params["state"] = US_STATE_ABBREV.get(st_clean, state.strip()[:2].upper())
    if postal_code:
        params["postal_code"] = postal_code

    try:
        resp = requests.get(
            "https://npiregistry.cms.hhs.gov/api/",
            params=params,
            headers=HTTP_HEADERS,
            timeout=12,
        )
        resp.raise_for_status()
        payload = resp.json()
        raw_results = payload.get("results") or []
        records: List[Dict[str, Any]] = []

        for entry in raw_results:
            npi = str(entry.get("number", "")).strip()
            basic = entry.get("basic") or {}
            first = basic.get("first_name", "").strip()
            last = basic.get("last_name", "").strip()
            cred = basic.get("credential", "").strip()
            full_name = " ".join(p for p in ["Dr.", first, last] if p).strip()
            if not npi or not first or not last:
                continue

            taxonomies = entry.get("taxonomies") or []
            primary_tax = next((t for t in taxonomies if t.get("primary")), taxonomies[0] if taxonomies else {})
            tax_desc = primary_tax.get("desc", "")
            tax_code = primary_tax.get("code", "")
            normalized_spec = map_taxonomy_to_specialization(tax_desc or (specialization or "General Medicine"))

            addresses = entry.get("addresses") or []
            practice_addr = next(
                (a for a in addresses if a.get("address_purpose") == "LOCATION"),
                addresses[0] if addresses else {},
            )
            addr_line = ", ".join(
                p for p in [practice_addr.get("address_1"), practice_addr.get("address_2")] if p
            )

            records.append({
                "external_source": "npi_registry",
                "external_id": f"npi:{npi}",
                "npi_number": npi,
                "name": full_name,
                "credential": cred,
                "specialization": normalized_spec,
                "sub_specialties": [tax_desc] if tax_desc else [],
                "taxonomy_code": tax_code,
                "clinic_name": basic.get("organization_name", ""),
                "address": addr_line,
                "city": practice_addr.get("city", "").title(),
                "state": practice_addr.get("state", ""),
                "country": practice_addr.get("country_name", "United States") or "United States",
                "postal_code": practice_addr.get("postal_code", "")[:10],
                "phone": practice_addr.get("telephone_number", ""),
                "latitude": None,
                "longitude": None,
                "consultation_fee": None,
                "bio": f"Verified US NPI Registry practitioner ({tax_desc or normalized_spec}).",
            })

        return {"reachable": True, "records": records, "error": None}
    except Exception as exc:
        logger.warning("US NPI Registry API request failed: %s", exc)
        return {"reachable": False, "records": [], "error": str(exc)}


def fetch_osm_overpass_providers(
    latitude: float,
    longitude: float,
    radius_km: float = 15.0,
    city_fallback: str = "",
    country_fallback: str = "",
    limit: int = 20,
) -> Dict[str, Any]:
    """
    Fetch real clinics and doctors around (latitude, longitude) using OpenStreetMap Overpass API.
    """
    radius_m = int(min(max(radius_km, 2.0), 40.0) * 1000)
    query = (
        f"[out:json][timeout:18];"
        f"("
        f'node["amenity"="doctors"](around:{radius_m},{latitude},{longitude});'
        f'way["amenity"="doctors"](around:{radius_m},{latitude},{longitude});'
        f'node["healthcare"="doctor"](around:{radius_m},{latitude},{longitude});'
        f'node["amenity"="clinic"](around:{radius_m},{latitude},{longitude});'
        f");"
        f"out center {min(max(limit, 5), 40)};"
    )

    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    ]

    last_error = None
    for endpoint in endpoints:
        try:
            resp = requests.post(
                endpoint,
                data=query.encode("utf-8"),
                headers={
                    "User-Agent": HTTP_HEADERS["User-Agent"],
                    "Content-Type": "text/plain; charset=utf-8",
                    "Accept": "application/json",
                },
                timeout=20,
            )
            if resp.status_code != 200 or not resp.text.strip().startswith("{"):
                last_error = f"HTTP {resp.status_code} non-JSON response from {endpoint}"
                continue

            elements = resp.json().get("elements") or []
            records: List[Dict[str, Any]] = []
            for el in elements:
                tags = el.get("tags") or {}
                name = (tags.get("name") or "").strip()
                if not name:
                    continue

                center = el.get("center") or {}
                el_lat = el.get("lat") if el.get("lat") is not None else center.get("lat")
                el_lon = el.get("lon") if el.get("lon") is not None else center.get("lon")

                raw_spec = (
                    tags.get("healthcare:speciality")
                    or tags.get("speciality")
                    or tags.get("medical_specialty")
                    or ""
                )
                spec_name = map_taxonomy_to_specialization(raw_spec)
                addr_parts = [
                    tags.get("addr:housenumber", ""),
                    tags.get("addr:street", ""),
                    tags.get("addr:suburb", ""),
                ]
                addr = " ".join(p for p in addr_parts if p).strip() or tags.get("addr:full", "")

                records.append({
                    "external_source": "osm_overpass",
                    "external_id": f"osm:{el.get('type', 'node')}:{el.get('id')}",
                    "npi_number": "",
                    "name": name,
                    "credential": tags.get("operator", ""),
                    "specialization": spec_name,
                    "sub_specialties": [s.strip() for s in raw_spec.replace(";", ",").split(",") if s.strip()],
                    "taxonomy_code": "",
                    "clinic_name": name if tags.get("amenity") == "clinic" else "",
                    "address": addr,
                    "city": tags.get("addr:city") or city_fallback,
                    "state": tags.get("addr:state", ""),
                    "country": tags.get("addr:country") or country_fallback,
                    "postal_code": tags.get("addr:postcode", ""),
                    "phone": tags.get("phone") or tags.get("contact:phone") or "",
                    "latitude": float(el_lat) if el_lat is not None else None,
                    "longitude": float(el_lon) if el_lon is not None else None,
                    "consultation_fee": None,
                    "bio": f"Verified OpenStreetMap medical facility/practitioner ({raw_spec or spec_name}).",
                })

            return {"reachable": True, "records": records, "error": None}
        except Exception as exc:
            last_error = str(exc)
            logger.warning("Overpass endpoint %s failed: %s", endpoint, exc)

    return {"reachable": False, "records": [], "error": last_error or "Overpass unreachable"}


def fetch_google_places_providers(
    specialization: Optional[str] = None,
    location: str = "",
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    radius_km: float = 25.0,
    city_fallback: str = "",
    state_fallback: str = "",
    country_fallback: str = "",
    limit: int = 15,
) -> Dict[str, Any]:
    """
    Fetch real local doctors, clinics, and hospitals from Google Places API (New)
    Text Search endpoint with minimal FieldMask to control API cost.
    Returns {reachable, records, error}.
    """
    api_key = (
        os.environ.get("GOOGLE_PLACES_API_KEY")
        or os.environ.get("GOOGLE_MAPS_API_KEY")
        or ""
    ).strip()
    if not api_key or api_key == "your_google_places_api_key_here":
        return {
            "reachable": False,
            "records": [],
            "error": "GOOGLE_PLACES_API_KEY is not configured in .env.",
        }

    spec_norm = map_taxonomy_to_specialization(specialization or "") if specialization else "General Medicine"
    search_term = SPECIALTY_SEARCH_TERMS.get(spec_norm, specialization or "Doctor clinic")
    if location.strip():
        text_query = f"{search_term} near {location.strip()}"
    elif city_fallback:
        loc_label = ", ".join(p for p in [city_fallback, state_fallback, country_fallback] if p)
        text_query = f"{search_term} near {loc_label}"
    else:
        text_query = f"{search_term} clinic"

    body: Dict[str, Any] = {
        "textQuery": text_query,
        "maxResultCount": min(max(int(limit), 1), 20),
    }
    if latitude is not None and longitude is not None:
        body["locationBias"] = {
            "circle": {
                "center": {
                    "latitude": float(latitude),
                    "longitude": float(longitude),
                },
                "radius": float(min(max(radius_km, 1.0), 50.0) * 1000.0),
            }
        }

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "places.id,places.displayName,places.formattedAddress,"
            "places.rating,places.userRatingCount,places.location,places.types"
        ),
    }

    try:
        resp = requests.post(
            "https://places.googleapis.com/v1/places:searchText",
            json=body,
            headers=headers,
            timeout=12,
        )
        if resp.status_code != 200:
            err_msg = resp.text[:220]
            try:
                err_msg = resp.json().get("error", {}).get("message", err_msg)
            except Exception:
                pass
            return {
                "reachable": False,
                "records": [],
                "error": f"Google Places HTTP {resp.status_code}: {err_msg}",
            }

        places = resp.json().get("places") or []
        records: List[Dict[str, Any]] = []
        for place in places:
            place_id = str(place.get("id", "")).strip()
            display_name = ((place.get("displayName") or {}).get("text") or "").strip()
            if not display_name:
                continue

            formatted_addr = (place.get("formattedAddress") or "").strip()
            loc = place.get("location") or {}
            p_lat = loc.get("latitude")
            p_lon = loc.get("longitude")
            rating = place.get("rating")
            review_count = place.get("userRatingCount")
            place_types = [t for t in (place.get("types") or []) if isinstance(t, str)]

            records.append({
                "external_source": "google_places",
                "external_id": f"gplaces:{place_id}" if place_id else "",
                "npi_number": "",
                "name": display_name,
                "credential": "",
                "specialization": spec_norm,
                "sub_specialties": [t.replace("_", " ").title() for t in place_types[:4]],
                "taxonomy_code": "",
                "clinic_name": display_name if any(k in place_types for k in ("hospital", "medical_clinic", "health")) else "",
                "address": formatted_addr,
                "city": city_fallback,
                "state": state_fallback,
                "country": country_fallback,
                "postal_code": "",
                "phone": "",
                "latitude": float(p_lat) if p_lat is not None else None,
                "longitude": float(p_lon) if p_lon is not None else None,
                "consultation_fee": None,
                "external_rating": float(rating) if rating is not None else None,
                "external_review_count": int(review_count) if review_count is not None else None,
                "place_url": f"https://www.google.com/maps/place/?q=place_id:{place_id}" if place_id else "",
                "bio": f"Verified Google Places medical listing for {spec_norm} ({formatted_addr}).",
            })

        return {"reachable": True, "records": records, "error": None}
    except Exception as exc:
        logger.warning("Google Places API (New) request failed: %s", exc)
        return {"reachable": False, "records": [], "error": str(exc)}


def upsert_provider_records(records: List[Dict[str, Any]], fallback_coords: Optional[Tuple[float, float]] = None) -> int:
    """Upsert fetched real providers into DoctorProfile without fabricating fees or reviews."""
    now = timezone.now()
    upserted = 0
    for rec in records:
        ext_source = rec.get("external_source", "clinic_registration")
        ext_id = rec.get("external_id", "")
        lat = rec.get("latitude")
        lon = rec.get("longitude")
        if (lat is None or lon is None) and fallback_coords:
            lat, lon = fallback_coords

        defaults = {
            "npi_number": rec.get("npi_number", ""),
            "name": rec["name"][:255],
            "credential": rec.get("credential", "")[:64],
            "specialization": rec.get("specialization", "General Medicine")[:128],
            "sub_specialties": rec.get("sub_specialties", []),
            "taxonomy_code": rec.get("taxonomy_code", "")[:64],
            "clinic_name": rec.get("clinic_name", "")[:255],
            "address": rec.get("address", "")[:500],
            "city": rec.get("city", "")[:128],
            "state": rec.get("state", "")[:128],
            "country": rec.get("country", "")[:128],
            "postal_code": rec.get("postal_code", "")[:32],
            "latitude": lat,
            "longitude": lon,
            "phone": rec.get("phone", "")[:64],
            "external_rating": rec.get("external_rating"),
            "external_review_count": rec.get("external_review_count"),
            "place_url": rec.get("place_url", "")[:500],
            "bio": rec.get("bio", ""),
            "is_verified_provider": True,
            "last_synced_at": now,
        }
        if ext_id:
            DoctorProfile.objects.update_or_create(
                external_source=ext_source,
                external_id=ext_id,
                defaults=defaults,
            )
        else:
            DoctorProfile.objects.update_or_create(
                name=defaults["name"],
                specialization=defaults["specialization"],
                city=defaults["city"],
                defaults={**defaults, "external_source": ext_source, "external_id": ""},
            )
        upserted += 1
    return upserted


def sync_live_providers(
    location: str = "",
    specialization: str = "",
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    radius_km: float = 25.0,
    source: str = "auto",
    limit: int = 15,
) -> Dict[str, Any]:
    """
    Sync real healthcare providers with Google Places API (New) as primary source,
    falling back to OpenStreetMap Overpass and US NPI Registry when needed.
    Returns transparent reachability, counts, and geocoded location details.
    """
    geo = geocode_location(location) if location and (latitude is None or longitude is None) else None
    lat = latitude if latitude is not None else (geo["latitude"] if geo else None)
    lon = longitude if longitude is not None else (geo["longitude"] if geo else None)
    city = geo["city"] if geo else (location.split(",")[0].strip() if location else "")
    state = geo["state"] if geo else ""
    country = geo["country"] if geo else ""
    country_code = (geo.get("country_code", "") if geo else "").upper()

    sources_attempted: List[Dict[str, Any]] = []
    total_fetched = 0
    total_upserted = 0

    try_google = source in ("auto", "google_places", "all")
    google_succeeded = False

    if try_google:
        gp_res = fetch_google_places_providers(
            specialization=specialization or None,
            location=location,
            latitude=lat,
            longitude=lon,
            radius_km=radius_km,
            city_fallback=city,
            state_fallback=state,
            country_fallback=country,
            limit=limit,
        )
        upserted = upsert_provider_records(
            gp_res["records"],
            fallback_coords=(lat, lon) if lat is not None and lon is not None else None,
        )
        total_fetched += len(gp_res["records"])
        total_upserted += upserted
        google_succeeded = gp_res["reachable"] and len(gp_res["records"]) > 0
        sources_attempted.append({
            "source": "google_places",
            "reachable": gp_res["reachable"],
            "fetched": len(gp_res["records"]),
            "upserted": upserted,
            "error": gp_res["error"],
        })

    # In 'auto' mode, fall back to OSM/NPI if Google Places is unconfigured, unreachable, or returned 0 results
    run_fallbacks = source in ("npi", "osm", "both", "all") or (source == "auto" and not google_succeeded)
    try_npi = run_fallbacks and (source in ("npi", "both", "all") or (source == "auto" and country_code in ("US", "")))
    try_osm = run_fallbacks and (source in ("osm", "both", "all", "auto"))

    if try_npi:
        npi_res = fetch_npi_registry_providers(
            specialization=specialization or None,
            city=city or None,
            state=state or None,
            limit=limit,
        )
        upserted = upsert_provider_records(
            npi_res["records"],
            fallback_coords=(lat, lon) if lat is not None and lon is not None else None,
        )
        total_fetched += len(npi_res["records"])
        total_upserted += upserted
        sources_attempted.append({
            "source": "npi_registry",
            "reachable": npi_res["reachable"],
            "fetched": len(npi_res["records"]),
            "upserted": upserted,
            "error": npi_res["error"],
        })

    if try_osm and lat is not None and lon is not None:
        osm_res = fetch_osm_overpass_providers(
            latitude=lat,
            longitude=lon,
            radius_km=radius_km,
            city_fallback=city,
            country_fallback=country,
            limit=limit,
        )
        upserted = upsert_provider_records(osm_res["records"])
        total_fetched += len(osm_res["records"])
        total_upserted += upserted
        sources_attempted.append({
            "source": "osm_overpass",
            "reachable": osm_res["reachable"],
            "fetched": len(osm_res["records"]),
            "upserted": upserted,
            "error": osm_res["error"],
        })

    return {
        "geocoded_location": geo,
        "total_fetched": total_fetched,
        "total_upserted": total_upserted,
        "sources": sources_attempted,
    }
