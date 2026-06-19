"""
Custom actions for the Eco-Travel Advisor (Assignment Task 4).

Responsibilities implemented here:
  * action_calculate_carbon   -> queries the Climatiq API for real-time carbon
                                 emission calculations per transport mode, with a
                                 mock-database fallback when no key / API failure.
  * action_trip_recommendation-> fetches hotels (Amadeus sandbox API when keys are
                                 present, otherwise curated mock DB), ranks them with
                                 a WEIGHTED SCORING FUNCTION combining carbon impact,
                                 price and the user's stated sustainability preference,
                                 and returns colour-coded result cards (green/amber/red).
  * action_human_handover     -> packages the FULL conversation context and signals a
                                 handover to a human travel advisor.
  * action_default_fallback   -> two-stage clarification flow: first a plain re-prompt,
                                 then constrained quick-reply buttons, then escalation.
  * validate_trip_intake_form -> validates / normalises slots collected by the form.

Every external call is wrapped in error handling with graceful fallback messaging,
as required by the brief.
"""

import json
import os
import logging
import math
import re
import difflib
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Text

try:
    from dateutil import parser as _dateparser
    from dateutil.relativedelta import relativedelta as _relativedelta
    _HAS_DATEUTIL = True
except ImportError:
    _HAS_DATEUTIL = False

import requests
from urllib.parse import quote

# Load the project .env into this process on import, so the action server always
# has the API keys/tokens regardless of how it was launched. (rasa run actions
# does NOT auto-load .env, which is why fares could be missing if the shell
# hadn't sourced it.) Done before the os.getenv() reads further down.
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

from rasa_sdk import Action, FormValidationAction, Tracker
from rasa_sdk.events import SlotSet, FollowupAction
from rasa_sdk.executor import CollectingDispatcher

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration & helpers
# ---------------------------------------------------------------------------
CLIMATIQ_API_KEY = os.getenv("CLIMATIQ_API_KEY", "")
CLIMATIQ_DATA_VERSION = os.getenv("CLIMATIQ_DATA_VERSION", "^6")
CLIMATIQ_URL = "https://api.climatiq.io/data/v1/estimate"

AMADEUS_API_KEY = os.getenv("AMADEUS_API_KEY", "")
AMADEUS_API_SECRET = os.getenv("AMADEUS_API_SECRET", "")

# ---------------------------------------------------------------------------
# LLM configuration (OpenAI-compatible: works with Groq, Ollama, OpenAI, etc.)
# The bot stays fully functional without a key (rule-based responses are used).
# ---------------------------------------------------------------------------
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "llama-3.1-8b-instant")

ADVISOR_SYSTEM_PROMPT = (
    "You are Wander Leaf, a friendly, knowledgeable Eco-Travel Advisor for sustainable, "
    "low-carbon travel planning. Give concise, practical, accurate advice in 2-5 sentences. "
    "Promote eco-friendly choices (rail over flights, eco-certified stays, offsets, local "
    "community experiences). Be transparent that environmental figures are approximate and "
    "avoid greenwashing. Use any trip context and data provided. If asked to book or pay, "
    "explain you can connect the traveller to a human travel specialist."
)

DB_PATH = Path(__file__).parent.parent / "data" / "mock_db.json"

# Indicative emission factors (kg CO2e per passenger-km) used as a fallback
# when the Climatiq API is unavailable. Sources should be cited in the report.
FALLBACK_EMISSION_FACTORS = {
    "flight": 0.255,
    "domestic flight": 0.255,
    "train": 0.041,
    "tram": 0.035,
    "metro": 0.029,
    "bus": 0.105,
    "bicycle": 0.0,
    "shared shuttle": 0.068,
    "car": 0.171,
}


# City coordinates (lat, lon) for real great-circle distance carbon estimates.
# Covers curated destinations plus common origin hubs the user may name.
CITY_COORDS = {
    "Lisbon": (38.72, -9.14), "Copenhagen": (55.68, 12.57), "Kyoto": (35.01, 135.77),
    "Costa Rica": (9.93, -84.08), "Barcelona": (41.39, 2.17), "Amsterdam": (52.37, 4.90),
    "Rome": (41.90, 12.50), "Reykjavik": (64.15, -21.94), "Bangkok": (13.76, 100.50),
    "Bali": (-8.65, 115.22), "Vienna": (48.21, 16.37), "Vancouver": (49.28, -123.12),
    "Stockholm": (59.33, 18.07), "Cape Town": (-33.92, 18.42),
    # Common origins / other queried cities
    "London": (51.51, -0.13), "Tokyo": (35.68, 139.69), "Paris": (48.86, 2.35),
    "Berlin": (52.52, 13.40), "Madrid": (40.42, -3.70), "New York": (40.71, -74.01),
    "Singapore": (1.35, 103.82), "Dubai": (25.20, 55.27), "Sydney": (-33.87, 151.21),
    "Oslo": (59.91, 10.75), "Dublin": (53.35, -6.26), "Helsinki": (60.17, 24.94),
    "Porto": (41.15, -8.61), "Los Angeles": (34.05, -118.24), "Toronto": (43.65, -79.38),
    "Delhi": (28.61, 77.21), "Mumbai": (19.08, 72.88), "Hong Kong": (22.32, 114.17),
    "Munich": (48.14, 11.58), "Edinburgh": (55.95, -3.19),
}


_GEOCODE_CACHE: Dict[str, Any] = {}


def geocode_place(place: Text):
    """
    Resolve ANY real place name to (lat, lon) using the free OpenStreetMap
    Nominatim service. Cached per process; returns None on failure so callers
    fall back gracefully. No API key required.
    """
    if not place:
        return None
    key = place.strip().lower()
    if key in _GEOCODE_CACHE:
        return _GEOCODE_CACHE[key]
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": place, "format": "json", "limit": 1},
            headers={"User-Agent": "WanderLeaf-EcoTravelAdvisor/1.0"},
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
        coords = (float(data[0]["lat"]), float(data[0]["lon"])) if data else None
    except (requests.RequestException, KeyError, ValueError, IndexError) as exc:
        logger.warning("Geocoding failed for %s: %s", place, exc)
        coords = None
    _GEOCODE_CACHE[key] = coords
    return coords


def _coords(place: Text):
    """Look up coordinates: curated list first, then live geocoding for any place."""
    if not place:
        return None
    return (CITY_COORDS.get(place)
            or CITY_COORDS.get(place.title())
            or geocode_place(place))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in kilometres."""
    radius = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (math.sin(d_lat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2)
    return 2 * radius * math.asin(math.sqrt(a))


def estimate_distance_km(origin: Text, destination: Text) -> float:
    """
    Real distance between origin and destination when both are known; defaults the
    origin to a London hub, and falls back to 1500 km if the destination is unknown.
    """
    o = _coords(origin) or _coords("London")
    d = _coords(destination)
    if o and d:
        return round(haversine_km(o[0], o[1], d[0], d[1]), 0)
    return 1500.0


def load_db() -> Dict[str, Any]:
    """Load the curated mock database with error handling."""
    try:
        with open(DB_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        logger.error("Could not load mock DB: %s", exc)
        return {"destinations": {}}


# ---------------------------------------------------------------------------
# Travel-date parsing & validation.
# Understands relative phrases ("next month", "next week"), month names,
# day-month ranges ("12-18 August") and explicit dates ("2026-08-15").
# Returns the intended *departure* date so we can (a) reject past/invalid dates
# and (b) fetch live flight fares for the user's actual month/day.
# ---------------------------------------------------------------------------
_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9, "october": 10,
    "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}


def parse_travel_date(text: Text) -> Optional[date]:
    """Best-effort parse of a free-form travel date into a departure date.
    Returns None if nothing date-like can be understood."""
    if not text:
        return None
    t = str(text).strip().lower()
    today = date.today()

    # 1) Relative phrases.
    if "today" in t:
        return today
    if "tomorrow" in t:
        return today + timedelta(days=1)
    if "next week" in t:
        return today + timedelta(days=7)
    if "next month" in t:
        if _HAS_DATEUTIL:
            return (today.replace(day=1) + _relativedelta(months=1))
        m, y = (today.month % 12) + 1, today.year + (1 if today.month == 12 else 0)
        return date(y, m, 1)
    if "this weekend" in t or "weekend" in t:
        return today + timedelta(days=(5 - today.weekday()) % 7)

    # 2) Month name (+ optional day, e.g. "12-18 August" or "August").
    month = next((num for name, num in _MONTHS.items() if re.search(rf"\b{name}\b", t)), None)
    if month:
        year_match = re.search(r"\b(20\d{2})\b", t)
        day_match = re.search(r"\b([0-3]?\d)\b", t)
        day = int(day_match.group(1)) if day_match else 1
        if not (1 <= day <= 31):
            day = 1
        # If the user gave an explicit year, honour it (so a past year is caught).
        if year_match:
            try:
                return date(int(year_match.group(1)), month, day)
            except ValueError:
                return None
        # Otherwise pick the next future occurrence of that month/day.
        for year in (today.year, today.year + 1):
            try:
                cand = date(year, month, day)
            except ValueError:
                return None
            if cand >= today:
                return cand
        return None

    # 3) Explicit / fuzzy dates via dateutil ("2026-08-15", "15/08/2026").
    if _HAS_DATEUTIL:
        try:
            base = datetime(today.year, today.month, today.day)
            parsed = _dateparser.parse(str(text), fuzzy=True, default=base)
            return parsed.date()
        except (ValueError, OverflowError, TypeError):
            return None
    return None


def departure_param_from_slot(travel_dates: Text) -> Optional[Text]:
    """Convert the travel_dates slot into a Travelpayouts 'departure_at' value
    (YYYY-MM-DD) so live fares match the user's chosen date; None if unparseable."""
    parsed = parse_travel_date(travel_dates)
    return parsed.strftime("%Y-%m-%d") if parsed else None


def supported_destinations() -> List[str]:
    """The canonical list of destinations Wander Leaf currently plans trips for
    (the keys of the curated eco-certified database)."""
    return list(load_db().get("destinations", {}).keys())


def match_destination(name: Text):
    """Case-insensitive (and typo-tolerant) match of a single place string to a
    supported destination. Returns the canonical key (e.g. 'Costa Rica') or None."""
    if not name:
        return None
    cleaned = name.strip().lower()
    dests = supported_destinations()
    # 1) Exact, case-insensitive.
    for dest in dests:
        if dest.lower() == cleaned:
            return dest
    # 2) Fuzzy (handles typos like 'barelona' -> 'Barcelona').
    names_lower = [d.lower() for d in dests]
    close = difflib.get_close_matches(cleaned, names_lower, n=1, cutoff=0.82)
    if close:
        return dests[names_lower.index(close[0])]
    return None


def find_destination_in_text(text: Text):
    """Scan a free-form message for ANY supported destination, regardless of
    sentence length, with fuzzy matching for typos. Returns the canonical key
    or None. This makes routing robust even when NLU misses the place."""
    if not text:
        return None
    t = text.strip().lower()
    dests = supported_destinations()
    # 1) Direct word-boundary mention ("i want to go to barcelona please").
    for dest in dests:
        if re.search(rf"\b{re.escape(dest.lower())}\b", t):
            return dest
    # 2) Fuzzy match on individual words (typos / misspellings).
    names_lower = [d.lower() for d in dests]
    first_tokens = {d.lower().split()[0]: d for d in dests}
    for w in (w for w in re.findall(r"[a-z]+", t) if len(w) >= 4):
        hit = difflib.get_close_matches(w, list(first_tokens.keys()), n=1, cutoff=0.82)
        if hit:
            return first_tokens[hit[0]]
        hit = difflib.get_close_matches(w, names_lower, n=1, cutoff=0.82)
        if hit:
            return dests[names_lower.index(hit[0])]
    return None


# Leading filler phrases (longest first) we strip to isolate a place name.
_PLACE_FILLERS = [
    "i would like to travel to", "i would like to go to", "i would like to visit",
    "i would like to", "i want to travel to", "i want to go to", "i want to visit",
    "i wanna go to", "i'd like to travel to", "i'd like to go to", "i'd like to visit",
    "i'd like to", "i want to", "i wanna", "i'm thinking of", "thinking of",
    "looking to go to", "looking to", "take me to", "plan a sustainable trip to",
    "plan a trip to", "plan my trip to", "travelling to", "traveling to",
    "heading to", "off to", "going to", "lets go to", "let's go to",
    "travel to", "go to", "go", "visit", "to",
]


def strip_to_place(text: Text) -> Text:
    """Remove leading travel filler so we can test the remainder as a place name.
    e.g. 'i want to malta' -> 'malta', 'plan a trip to oslo' -> 'oslo'."""
    if not text:
        return ""
    t = text.strip().strip(" .!?")
    low = t.lower()
    for filler in _PLACE_FILLERS:
        if low.startswith(filler + " "):
            return t[len(filler):].strip(" .!?")
        if low == filler:
            return ""
    return t


def looks_like_real_place(candidate: Text) -> bool:
    """True if the candidate resolves to real coordinates or live listings."""
    if not candidate or len(candidate.split()) > 3:
        return False
    cand = candidate.title()
    if _coords(cand) is not None:
        return True
    if TRAVELPAYOUTS_TOKEN and fetch_tp_hotels(cand, limit=1):
        return True
    return False


def destination_buttons() -> List[Dict[Text, Any]]:
    """Quick-reply buttons for every supported destination."""
    return [
        {"title": city, "payload": '/provide_trip_details{"destination":"%s"}' % city}
        for city in supported_destinations()
    ]


def unsupported_destination_message() -> Text:
    """Polite message shown when a user names a place we don't support yet."""
    dests = supported_destinations()
    listed = ", ".join(dests[:-1]) + " and " + dests[-1] if len(dests) > 1 else (dests[0] if dests else "")
    return (
        f"Sorry — right now Wander Leaf only plans trips to these "
        f"{len(dests)} eco-certified destinations: {listed}. "
        "Please pick one of them below."
    )


# ---------------------------------------------------------------------------
# Amadeus for Developers sandbox client (Task 4 requirement).
# Maps each curated destination to its Amadeus city (IATA) code, fetches live
# hotel availability, and degrades gracefully to the curated DB on any failure.
# ---------------------------------------------------------------------------
AMADEUS_TOKEN_URL = "https://test.api.amadeus.com/v1/security/oauth2/token"
AMADEUS_HOTELS_URL = "https://test.api.amadeus.com/v1/reference-data/locations/hotels/by-city"
AMADEUS_FLIGHTS_URL = "https://test.api.amadeus.com/v2/shopping/flight-offers"

# IATA (city) codes for ALL 14 supported destinations, so live flight fares
# can be resolved for every route the bot offers.
CITY_CODES = {
    "Lisbon": "LIS",
    "Copenhagen": "CPH",
    "Kyoto": "OSA",        # nearest city code (Osaka serves Kyoto)
    "Costa Rica": "SJO",   # San Jose
    "Barcelona": "BCN",
    "Amsterdam": "AMS",
    "Rome": "ROM",
    "Reykjavik": "REK",
    "Bangkok": "BKK",
    "Bali": "DPS",         # Denpasar
    "Vienna": "VIE",
    "Vancouver": "YVR",
    "Stockholm": "STO",
    "Cape Town": "CPT",
}

# Common origin cities -> IATA codes. resolve_code falls back to CITY_CODES, so
# any supported destination also works as an origin.
ORIGIN_CODES = {
    "London": "LON", "Berlin": "BER", "Paris": "PAR", "Madrid": "MAD",
    "Amsterdam": "AMS", "Rome": "ROM", "Dublin": "DUB", "Oslo": "OSL",
    "Stockholm": "STO", "Vienna": "VIE", "Lisbon": "LIS", "Copenhagen": "CPH",
    "Delhi": "DEL", "Mumbai": "BOM", "New Delhi": "DEL", "Bangalore": "BLR",
    "New York": "NYC", "Singapore": "SIN", "Dubai": "DXB", "Tokyo": "TYO",
    "Sydney": "SYD", "Toronto": "YTO", "Munich": "MUC", "Frankfurt": "FRA",
    "Bangkok": "BKK", "Barcelona": "BCN", "Cape Town": "CPT", "Vancouver": "YVR",
}


# Free, token-free Travelpayouts autocomplete: resolves ANY city/airport the
# user types to a real IATA code so we can fetch live fares for arbitrary origins.
TP_AUTOCOMPLETE_URL = "https://autocomplete.travelpayouts.com/places2"
_PLACE_CACHE: Dict[str, tuple] = {}


def resolve_place(place: Text) -> tuple:
    """Resolve a free-text place to (iata_code, kind).
    kind is one of 'city', 'airport', 'country' or '' (unresolved).
    Static maps are tried first (fast, offline); then the Travelpayouts
    autocomplete API handles any other real city. Results are cached."""
    if not place:
        return ("", "")
    p = place.strip()
    # 1) Static maps (treated as cities).
    code = (ORIGIN_CODES.get(p) or ORIGIN_CODES.get(p.title())
            or CITY_CODES.get(p) or CITY_CODES.get(p.title()))
    if code:
        return (code, "city")
    # 2) Live autocomplete lookup, cached.
    key = p.lower()
    if key in _PLACE_CACHE:
        return _PLACE_CACHE[key]
    result = ("", "")
    try:
        resp = requests.get(
            TP_AUTOCOMPLETE_URL,
            params={"term": p, "locale": "en"},
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json() or []
        if data:
            top = data[0]
            kind = top.get("type", "")
            if kind == "country":
                result = ("", "country")      # a country isn't a single airport
            elif top.get("code"):
                result = (top["code"], kind or "city")
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Place autocomplete failed for %r: %s", place, exc)
    _PLACE_CACHE[key] = result
    return result


def resolve_code(place: Text) -> Text:
    """Resolve a city name to an IATA code (static maps + live autocomplete)."""
    return resolve_place(place)[0]


# Common country names caught instantly (offline) so we can always tell the user
# to enter a city. The autocomplete API (resolve_place) is the broader fallback.
_COUNTRY_NAMES = {
    "afghanistan", "argentina", "australia", "austria", "bangladesh", "belgium",
    "bhutan", "brazil", "canada", "china", "colombia", "denmark", "egypt",
    "england", "finland", "france", "germany", "greece", "iceland", "india",
    "indonesia", "iran", "iraq", "ireland", "italy", "japan", "kenya", "malaysia",
    "mexico", "morocco", "nepal", "netherlands", "new zealand", "nigeria",
    "norway", "pakistan", "peru", "philippines", "poland", "portugal", "qatar",
    "russia", "saudi arabia", "scotland", "singapore", "south africa",
    "south korea", "korea", "spain", "sri lanka", "sweden", "switzerland",
    "thailand", "turkey", "uae", "uk", "united kingdom", "united states", "usa",
    "america", "united arab emirates", "vietnam", "wales",
}


def is_country(place: Text) -> bool:
    """True if the place is a country (no single airport). Static list first,
    then the autocomplete 'country' type as a fallback."""
    if not place:
        return False
    if place.strip().lower() in _COUNTRY_NAMES:
        return True
    return resolve_place(place)[1] == "country"


# Standard guidance shown whenever someone enters a country instead of a city.
def city_not_country_message(place: Text) -> Text:
    return (f"'{str(place).strip().title()}' is a country — please enter a "
            "specific city (with an airport), like 'Berlin', 'Delhi' or "
            "'Toronto', so I can find real fares.")


class AmadeusClient:
    """Minimal Amadeus sandbox client with OAuth token caching."""

    _token = None

    def _get_token(self) -> Text:
        if self._token:
            return self._token
        resp = requests.post(
            AMADEUS_TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": AMADEUS_API_KEY,
                "client_secret": AMADEUS_API_SECRET,
            },
            timeout=8,
        )
        resp.raise_for_status()
        AmadeusClient._token = resp.json()["access_token"]
        return self._token

    def hotels_by_city(self, city_code: Text) -> List[Dict[str, Any]]:
        """Return live hotel records for a city, or raise on failure."""
        headers = {"Authorization": f"Bearer {self._get_token()}"}
        resp = requests.get(
            AMADEUS_HOTELS_URL,
            params={"cityCode": city_code},
            headers=headers,
            timeout=8,
        )
        resp.raise_for_status()
        return resp.json().get("data", [])

    def flight_offers(
        self, origin_code: Text, dest_code: Text, departure_date: Text
    ) -> List[Dict[str, Any]]:
        """Return flight offers for a route/date, or raise on failure."""
        headers = {"Authorization": f"Bearer {self._get_token()}"}
        resp = requests.get(
            AMADEUS_FLIGHTS_URL,
            params={
                "originLocationCode": origin_code,
                "destinationLocationCode": dest_code,
                "departureDate": departure_date,
                "adults": 1,
                "max": 5,
                "currencyCode": "EUR",
            },
            headers=headers,
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json().get("data", [])


def fetch_live_hotels(destination: Text) -> List[Dict[str, Any]]:
    """
    Attempt a live Amadeus hotel lookup. Returns [] (and logs) on any problem so
    the recommendation logic can fall back to the curated eco-database.
    """
    city_code = CITY_CODES.get(destination)
    if not (AMADEUS_API_KEY and AMADEUS_API_SECRET and city_code):
        return []
    try:
        hotels = AmadeusClient().hotels_by_city(city_code)
        return hotels[:5]
    except (requests.RequestException, KeyError, ValueError) as exc:
        logger.warning("Amadeus lookup failed for %s, using curated DB: %s", destination, exc)
        return []


def _derive_departure_date(travel_dates: Text) -> Text:
    """
    Amadeus requires a concrete future date (YYYY-MM-DD). Free-text dates like
    'next month' are unreliable to parse, so we default to ~30 days out. This
    simplification should be noted in the report's limitations section.
    """
    return (date.today() + timedelta(days=30)).isoformat()


def fetch_live_flights(
    origin: Text, destination: Text, travel_dates: Text
) -> Optional[Dict[str, Any]]:
    """
    Attempt a live Amadeus flight-offers search (origin -> destination).
    Returns {price, currency, carrier, date} for the cheapest offer, or None on
    any problem (missing keys/origin, no offers, API error) so the bot degrades
    gracefully.
    """
    o_code = resolve_code(origin)
    d_code = resolve_code(destination)
    if not (AMADEUS_API_KEY and AMADEUS_API_SECRET and o_code and d_code):
        return None
    departure = _derive_departure_date(travel_dates)
    try:
        offers = AmadeusClient().flight_offers(o_code, d_code, departure)
        if not offers:
            return None
        cheapest = min(offers, key=lambda o: float(o["price"]["total"]))
        carriers = cheapest.get("validatingAirlineCodes", [])
        return {
            "price": cheapest["price"]["total"],
            "currency": cheapest["price"].get("currency", "EUR"),
            "carrier": carriers[0] if carriers else "n/a",
            "date": departure,
        }
    except (requests.RequestException, KeyError, ValueError) as exc:
        logger.warning("Amadeus flight search failed (%s->%s): %s", origin, destination, exc)
        return None


# ---------------------------------------------------------------------------
# Travelpayouts (free, REAL data): Aviasales flight prices + Hotellook hotels.
# This is the active live source (Amadeus' free portal closed in 2026).
# Both functions degrade gracefully to [] / None without a token or on error.
# ---------------------------------------------------------------------------
TRAVELPAYOUTS_TOKEN = os.getenv("TRAVELPAYOUTS_TOKEN", "")
TRAVELPAYOUTS_MARKER = os.getenv("TRAVELPAYOUTS_MARKER", "")  # affiliate id (optional)
TP_FLIGHTS_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
TP_HOTELS_URL = "https://engine.hotellook.com/api/v2/lookup.json"


def hotel_booking_url(city: Text, hotel_name: Text = "") -> Text:
    """Hotellook search deep-link. Includes the hotel name as a search hint so the
    partner site surfaces the closest match, falling back to a city-level search."""
    query = (f"{hotel_name} {city}".strip()) if hotel_name else (city or "")
    url = f"https://search.hotellook.com/?destination={quote(query)}"
    return url + (f"&marker={TRAVELPAYOUTS_MARKER}" if TRAVELPAYOUTS_MARKER else "")


def flight_booking_url(origin: Text, destination: Text) -> Text:
    """Real Aviasales booking/search deep-link for a route."""
    o, d = resolve_code(origin) or "", resolve_code(destination) or ""
    url = f"https://www.aviasales.com/search/{o}{d}1"
    return url + (f"?marker={TRAVELPAYOUTS_MARKER}" if TRAVELPAYOUTS_MARKER else "")


def _tp_flight_query(o_code: Text, d_code: Text,
                     depart: Optional[Text]) -> List[Dict[str, Any]]:
    """Single Travelpayouts prices_for_dates call. `depart` may be a specific
    'YYYY-MM-DD', a 'YYYY-MM' month, or None (cheapest across all cached dates)."""
    params = {"origin": o_code, "destination": d_code, "currency": "eur",
              "sorting": "price", "limit": 5, "one_way": "true",
              "token": TRAVELPAYOUTS_TOKEN}
    if depart:
        params["departure_at"] = depart
    resp = requests.get(TP_FLIGHTS_URL, params=params, timeout=10)
    resp.raise_for_status()
    return resp.json().get("data", []) or []


def fetch_tp_flight(origin: Text, destination: Text,
                    depart: Optional[Text] = None) -> Optional[Dict[str, Any]]:
    """Cheapest real flight price for the route from Travelpayouts/Aviasales.
    The free 'prices_for_dates' endpoint only returns CACHED prices, so we try a
    series of progressively broader queries to maximise the chance of a hit:
      1) the user's exact date (YYYY-MM-DD)
      2) that month (YYYY-MM)
      3) ~30 days out (YYYY-MM)
      4) any cached date (no departure filter)."""
    o_code, d_code = resolve_code(origin), resolve_code(destination)
    if not (TRAVELPAYOUTS_TOKEN and o_code and d_code):
        return None

    attempts: List[Optional[Text]] = []
    if depart:
        attempts.append(depart)                 # exact day
        attempts.append(depart[:7])             # that month
    attempts.append((date.today() + timedelta(days=30)).strftime("%Y-%m"))
    attempts.append(None)                       # any cached date
    seen = set()

    for dep_at in attempts:
        if dep_at in seen:
            continue
        seen.add(dep_at)
        try:
            data = _tp_flight_query(o_code, d_code, dep_at)
        except (requests.RequestException, KeyError, ValueError) as exc:
            logger.warning("Travelpayouts flight failed (%s->%s, %s): %s",
                           origin, destination, dep_at, exc)
            continue
        if data:
            cheapest = min(data, key=lambda x: x.get("price", 1e12))
            return {
                "price": cheapest.get("price"),
                "currency": "EUR",
                "airline": cheapest.get("airline", "n/a"),
                "depart": str(cheapest.get("departure_at", ""))[:10],
            }
    return None


def fetch_tp_hotels(city: Text, limit: int = 4) -> List[Dict[str, Any]]:
    """Real hotel listings + 'price from' for a city via Travelpayouts/Hotellook."""
    if not (TRAVELPAYOUTS_TOKEN and city):
        return []
    try:
        resp = requests.get(
            TP_HOTELS_URL,
            params={"query": city, "lang": "en", "lookFor": "hotel",
                    "limit": limit, "token": TRAVELPAYOUTS_TOKEN},
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json().get("results", {})
        hotels = []
        for h in results.get("hotels", []):
            hotels.append({
                "name": h.get("label", "Hotel"),
                "price": round(h.get("priceFrom", 0) or 0),
                "stars": h.get("stars", 0),
            })
        return hotels[:limit]
    except (requests.RequestException, KeyError, ValueError) as exc:
        logger.warning("Travelpayouts hotels failed (%s): %s", city, exc)
        return []


def llm_chat(system_prompt: Text, user_prompt: Text, max_tokens: int = 400) -> Optional[Text]:
    """
    Call an OpenAI-compatible chat endpoint (Groq / Ollama / OpenAI). Returns the
    reply text, or None if no key is set or the call fails (so callers fall back).
    """
    if not LLM_API_KEY:
        return None
    try:
        resp = requests.post(
            f"{LLM_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": LLM_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.4,
                "max_tokens": max_tokens,
            },
            timeout=12,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, KeyError, ValueError, IndexError) as exc:
        logger.warning("LLM call failed: %s", exc)
        return None


def build_advisor_context(tracker: Tracker) -> Text:
    """Assemble grounding context (current slots + known destination data) for the LLM."""
    keys = ["destination", "origin", "travel_dates", "budget", "sustainability_level", "transport_mode"]
    known = {k: tracker.get_slot(k) for k in keys if tracker.get_slot(k)}
    ctx = "Current trip context: " + (
        ", ".join(f"{k}={v}" for k, v in known.items()) if known else "none yet") + ".\n"
    dest = tracker.get_slot("destination")
    data = load_db().get("destinations", {}).get(dest) if dest else None
    if data:
        hotels = "; ".join(
            f"{h['name']} ({h['certification']}, €{h['price_per_night_eur']}/night, "
            f"{h['carbon_per_night_kg']}kg CO2e/night)" for h in data.get("hotels", []))
        transport = ", ".join(
            f"{t['mode']} {t['carbon_per_km_kg']}kg CO2e/km" for t in data.get("transport_options", []))
        ctx += f"Verified eco-hotels in {dest}: {hotels}.\nTransport options: {transport}.\n"
    return ctx


def carbon_band(score_kg: float) -> Text:
    """Colour band for per-NIGHT hotel emissions (Task 3 / Frontend)."""
    if score_kg <= 5.0:
        return "green"
    if score_kg <= 10.0:
        return "amber"
    return "red"


def trip_carbon_band(total_kg: float) -> Text:
    """Colour band for a whole-TRIP transport footprint (hundreds of kg CO2e)."""
    if total_kg <= 50.0:
        return "green"
    if total_kg <= 150.0:
        return "amber"
    return "red"


# ---------------------------------------------------------------------------
# Form validation
# ---------------------------------------------------------------------------
class ValidateTripIntakeForm(FormValidationAction):
    def name(self) -> Text:
        return "validate_trip_intake_form"

    def validate_destination(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> Dict[Text, Any]:
        """Accept only supported destinations; otherwise re-ask with the options."""
        canonical = match_destination(str(slot_value)) or find_destination_in_text(str(slot_value))
        if canonical:
            return {"destination": canonical}
        dispatcher.utter_message(
            text=unsupported_destination_message(),
            buttons=destination_buttons(),
        )
        return {"destination": None}

    def validate_origin(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> Dict[Text, Any]:
        """Resolve the origin to a real city/airport so live fares work.
        Reject a country (no single airport) and ask for a specific city."""
        raw = str(slot_value).strip()
        if is_country(raw):
            dispatcher.utter_message(text=city_not_country_message(raw))
            return {"origin": None}
        # Accept any resolvable city/airport, or fall through gracefully if the
        # lookup is unavailable (carbon still works via geocoding; fares may not).
        return {"origin": raw.title()}

    def validate_travel_dates(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> Dict[Text, Any]:
        """Reject dates we can't understand or that fall in the past, and ask again."""
        parsed = parse_travel_date(str(slot_value))
        if parsed is None:
            dispatcher.utter_message(
                text=("I couldn't read that as a date. Try something like "
                      "'next month', '12 August', or '2026-08-15'.")
            )
            return {"travel_dates": None}
        if parsed < date.today():
            dispatcher.utter_message(
                text=(f"That date ({parsed.strftime('%d %b %Y')}) is in the past. "
                      "Please give a future travel date.")
            )
            return {"travel_dates": None}
        # Keep the user's wording for display; the live fare uses the parsed date.
        return {"travel_dates": str(slot_value)}

    def validate_sustainability_level(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> Dict[Text, Any]:
        value = str(slot_value).lower()
        mapping = {
            "very important": "high",
            "a lot": "high",
            "high": "high",
            "somewhat": "medium",
            "medium": "medium",
            "not a priority": "low",
            "low": "low",
        }
        normalised = mapping.get(value, value)
        if normalised in {"low", "medium", "high"}:
            return {"sustainability_level": normalised}
        dispatcher.utter_message(
            text="Please tell me whether sustainability is a high, medium or low priority."
        )
        return {"sustainability_level": None}

    def validate_budget(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> Dict[Text, Any]:
        value = str(slot_value).lower()
        mapping = {"budget": "low", "mid-range": "medium", "premium": "high"}
        return {"budget": mapping.get(value, value)}


# ---------------------------------------------------------------------------
# Carbon footprint calculation (Climatiq + fallback)
# ---------------------------------------------------------------------------
class ActionCalculateCarbon(Action):
    def name(self) -> Text:
        return "action_calculate_carbon"

    def _climatiq_estimate(self, transport_mode: Text, distance_km: float) -> float:
        """Call the Climatiq API; raise on any problem so caller can fall back."""
        # Confirmed-valid BEIS activity IDs (Climatiq data_version ^6).
        # 'flight' is verified live; other modes fall back gracefully if unmatched.
        activity_map = {
            "flight": "passenger_flight-route_type_domestic-aircraft_type_na-distance_na-class_na-rf_included-distance_uplift_included",
            "domestic flight": "passenger_flight-route_type_domestic-aircraft_type_na-distance_na-class_na-rf_included-distance_uplift_included",
            "train": "passenger_train-route_type_national_rail-fuel_source_na",
            "bus": "passenger_vehicle-vehicle_type_bus-fuel_source_na-distance_na-engine_size_na",
            "car": "passenger_vehicle-vehicle_type_car-fuel_source_na-distance_na-engine_size_na",
        }
        activity_id = activity_map.get(transport_mode, activity_map["flight"])
        headers = {"Authorization": f"Bearer {CLIMATIQ_API_KEY}"}
        payload = {
            "emission_factor": {
                "activity_id": activity_id,
                "data_version": CLIMATIQ_DATA_VERSION,  # required by Climatiq API
            },
            "parameters": {"distance": distance_km, "distance_unit": "km"},
        }
        resp = requests.post(CLIMATIQ_URL, json=payload, headers=headers, timeout=8)
        resp.raise_for_status()
        return float(resp.json()["co2e"])

    def run(self, dispatcher, tracker, domain) -> List[Dict[Text, Any]]:
        transport_mode = (tracker.get_slot("transport_mode") or "flight").lower()
        origin = tracker.get_slot("origin")
        destination = tracker.get_slot("destination") or ""
        if not origin:
            dispatcher.utter_message(text=(
                "To estimate the carbon footprint accurately, which city would you "
                "be flying from? (e.g. 'from London')"
            ))
            return []
        # Real great-circle distance between origin and destination.
        distance_km = estimate_distance_km(origin, destination)

        co2e = None
        source = "Climatiq API"
        if CLIMATIQ_API_KEY:
            try:
                co2e = self._climatiq_estimate(transport_mode, distance_km)
            except (requests.RequestException, KeyError, ValueError) as exc:
                logger.warning("Climatiq call failed, using fallback: %s", exc)

        if co2e is None:
            factor = FALLBACK_EMISSION_FACTORS.get(transport_mode, 0.171)
            co2e = round(factor * distance_km, 1)
            source = "standard emission factors (DEFRA/IPCC methodology)"

        band = trip_carbon_band(co2e)  # realistic whole-trip banding
        emoji = {"green": "🟢", "amber": "🟠", "red": "🔴"}[band]

        # Comparison across transport modes, anchored to the headline figure so the
        # selected mode's bar matches the card exactly and the others scale
        # proportionally (keeps the chart consistent with the live Climatiq value).
        base_factor = FALLBACK_EMISSION_FACTORS.get(transport_mode, 0.171)
        compare = []
        for m in ["flight", "car", "bus", "train"]:
            f = FALLBACK_EMISSION_FACTORS.get(m, 0.171)
            if base_factor > 0:
                kg = round(co2e * (f / base_factor), 1)
            else:
                kg = round(f * distance_km, 1)
            compare.append({"mode": m, "co2e_kg": kg, "band": trip_carbon_band(kg)})
        dispatcher.utter_message(
            json_message={"type": "carbon_compare", "distance_km": distance_km, "modes": compare}
        )

        route = f"{origin} → {destination}" if destination else f"a {int(distance_km)} km"
        dispatcher.utter_message(
            json_message={
                "type": "carbon_card",
                "transport_mode": transport_mode,
                "origin": origin,
                "destination": destination,
                "distance_km": distance_km,
                "co2e_kg": round(co2e, 1),
                "band": band,
                "source": source,
            }
        )
        dispatcher.utter_message(
            text=(
                f"{emoji} Estimated carbon footprint for the {route} journey "
                f"(~{int(distance_km)} km) by {transport_mode}: "
                f"**{round(co2e,1)} kg CO2e** ({band.upper()} impact). "
                f"Source: {source}.\n\n"
                "Tip: switching to rail or offsetting via a Gold Standard programme "
                "can substantially reduce this."
            )
        )
        return []


# ---------------------------------------------------------------------------
# Trip recommendation with weighted scoring
# ---------------------------------------------------------------------------
class ActionTripRecommendation(Action):
    def name(self) -> Text:
        return "action_trip_recommendation"

    @staticmethod
    def _weighted_score(hotel: Dict[str, Any], pref: Text) -> float:
        """
        Weighted scoring function (Task 4): combines carbon impact, price and the
        user's stated sustainability preference. Lower score = better.
        Weights shift towards carbon when the user prioritises sustainability.
        """
        weights = {
            "high": {"carbon": 0.6, "price": 0.2, "cert": 0.2},
            "medium": {"carbon": 0.4, "price": 0.4, "cert": 0.2},
            "low": {"carbon": 0.2, "price": 0.6, "cert": 0.2},
        }.get(pref, {"carbon": 0.4, "price": 0.4, "cert": 0.2})

        price_norm = hotel.get("price_per_night_eur", 100) / 250.0
        carbon_norm = hotel.get("carbon_per_night_kg", 8) / 12.0
        cert_bonus = 0.0 if hotel.get("certification") else 1.0
        return (
            weights["carbon"] * carbon_norm
            + weights["price"] * price_norm
            + weights["cert"] * cert_bonus
        )

    def run(self, dispatcher, tracker, domain) -> List[Dict[Text, Any]]:
        destination = tracker.get_slot("destination") or ""
        pref = tracker.get_slot("sustainability_level") or "medium"
        db = load_db()
        dest_data = db.get("destinations", {}).get(destination)

        if not dest_data:
            # Safety net: destination isn't one of our supported, eco-certified
            # destinations. Politely decline and show the supported options.
            dispatcher.utter_message(
                text=unsupported_destination_message(),
                buttons=destination_buttons(),
            )
            return []

        hotels = sorted(
            dest_data.get("hotels", []),
            key=lambda h: self._weighted_score(h, pref),
        )

        # Emit a structured payload the frontend turns into colour-coded cards
        cards = []
        for h in hotels[:3]:
            band = carbon_band(h.get("carbon_per_night_kg", 8))
            cards.append({**h, "band": band, "booking_url": hotel_booking_url(destination, h.get("name", ""))})

        transport = sorted(
            dest_data.get("transport_options", []),
            key=lambda t: t.get("carbon_per_km_kg", 1),
        )
        activities = dest_data.get("cultural_experiences", [])

        dispatcher.utter_message(
            json_message={
                "type": "hotel_cards",
                "destination": destination,
                "cards": cards,
                "transport": transport,
                "activities": activities,
            }
        )

        # Hotels are shown as the carousel above (json_message). The text below
        # adds the intro plus transport, activities and offsets.
        lines = [f"Here are the top sustainable stays in {destination}, "
                 f"ranked for your '{pref}' sustainability priority "
                 f"(swipe the cards above to compare):"]
        # Live, REAL prices from Travelpayouts (free). The eco-ranking above stays on
        # the curated DB because no free API exposes carbon / eco-certification data.
        tp_hotels = fetch_tp_hotels(destination)
        if tp_hotels:
            cheapest = min(tp_hotels, key=lambda h: h["price"] or 1e9)
            lines.append(
                f"\n🏨 Live hotel prices (Travelpayouts): {len(tp_hotels)} options in "
                f"{destination}, from €{cheapest['price']} (e.g. {cheapest['name']}). "
                "The eco-ranking above uses our verified sustainability database."
            )

        origin = tracker.get_slot("origin")
        dep = departure_param_from_slot(tracker.get_slot("travel_dates"))
        tp_flight = fetch_tp_flight(origin, destination, dep)
        if tp_flight and tp_flight.get("price"):
            lines.append(
                f"\n✈️ Live flight price (Travelpayouts): {origin} → {destination} "
                f"from €{tp_flight['price']} ({tp_flight['airline']}, dep "
                f"{tp_flight['depart']}). Rail is lower-carbon where available."
            )

        if transport:
            lines.append("\n🚆 Low-carbon transport options:")
            for t in transport[:3]:
                lines.append(
                    f"  • {t['mode']} — {t['carbon_per_km_kg']} kg CO2e/km ({t['notes']})"
                )

        if activities:
            lines.append("\n🎭 Local experiences that support communities:")
            for a in activities:
                tag = " (supports local community)" if a.get("supports_community") else ""
                lines.append(f"  • {a['name']}{tag}")

        offsets = dest_data.get("offset_programmes", [])
        if offsets:
            o = offsets[0]
            lines.append(
                f"\n♻️ Offset option: {o['name']} (~€{o['price_per_tonne_eur']}/tonne, "
                f"verified by {o['verified_by']})."
            )
        dispatcher.utter_message(text="\n".join(lines))
        return []


# ---------------------------------------------------------------------------
# Human handover with full context packaging
# ---------------------------------------------------------------------------
class ActionHumanHandover(Action):
    def name(self) -> Text:
        return "action_human_handover"

    def run(self, dispatcher, tracker, domain) -> List[Dict[Text, Any]]:
        # Package FULL conversation context for the human advisor (Task 4).
        context = {
            "conversation_id": tracker.sender_id,
            "collected_slots": {
                "destination": tracker.get_slot("destination"),
                "origin": tracker.get_slot("origin"),
                "travel_dates": tracker.get_slot("travel_dates"),
                "budget": tracker.get_slot("budget"),
                "sustainability_level": tracker.get_slot("sustainability_level"),
                "transport_mode": tracker.get_slot("transport_mode"),
            },
            "recent_user_messages": [
                e.get("text")
                for e in tracker.events
                if e.get("event") == "user" and e.get("text")
            ][-10:],
        }
        logger.info("HANDOVER PACKAGE: %s", json.dumps(context))

        # Signal to the frontend that a handover has occurred (handover indicator)
        dispatcher.utter_message(
            json_message={"type": "handover", "status": "escalated", "context": context}
        )
        dispatcher.utter_message(
            text=(
                "🤝 I'm connecting you with a human travel specialist and have shared "
                "your full trip context with them so you won't need to repeat yourself. "
                "They'll be in touch shortly."
            )
        )
        return []


# ---------------------------------------------------------------------------
# Two-stage fallback (Task 4 requirement)
# ---------------------------------------------------------------------------
class ActionDefaultFallback(Action):
    def name(self) -> Text:
        return "action_default_fallback"

    def run(self, dispatcher, tracker, domain) -> List[Dict[Text, Any]]:
        # Helpful shortcut: if the user simply typed a place name (e.g. "Lisbon",
        # "Bali", "Paris"), treat it as the start of trip planning rather than an
        # error. We accept any short message that matches a known destination, a
        # known city coordinate, or a Travelpayouts live-data lookup.
        user_msg = (tracker.latest_message.get("text") or "").strip()
        in_form = (tracker.active_loop or {}).get("name") is not None
        if user_msg and not in_form:
            words = user_msg.split()
            lowered = user_msg.lower()
            travel_intent = any(k in lowered for k in (
                "plan", "trip", "travel to", "go to", "go ", "want to go",
                "wanna go", "visit", "holiday", "vacation", "getaway",
                "fly to", "flight to", "take me to"))
            # Scan for a supported destination (typo-tolerant, any length).
            canonical = find_destination_in_text(user_msg)
            if canonical:
                # Start planning ONLY for a short place mention or a clear travel
                # request. A longer info question that merely names the place
                # (e.g. "other tourist attractions in amsterdam") should be
                # answered by the advisor, not restart the form.
                if len(words) <= 4 or travel_intent:
                    dispatcher.utter_message(
                        text=f"Great — let's plan a sustainable trip to {canonical}."
                    )
                    return [SlotSet("destination", canonical),
                            FollowupAction("trip_intake_form")]
                return [FollowupAction("action_llm_advisor")]

            # No supported destination matched. Extract a candidate place (after
            # stripping filler like "i want to ...") and, if it's a real place
            # or the user clearly expressed travel intent, decline politely with
            # the 14 supported options BEFORE any fallback/handover.
            candidate = strip_to_place(user_msg)
            if travel_intent or looks_like_real_place(candidate) \
                    or looks_like_real_place(user_msg):
                dispatcher.utter_message(
                    text=unsupported_destination_message(),
                    buttons=destination_buttons(),
                )
                return []

        # Count how many fallbacks have happened in a row.
        fallback_count = 0
        for event in reversed(tracker.events):
            if event.get("event") == "action" and event.get("name") == "action_default_fallback":
                fallback_count += 1
            elif event.get("event") == "user":
                break

        if fallback_count <= 1:
            # Stage 1: clear error-recovery re-prompt (deterministic, not the LLM,
            # so genuine gibberish gets a proper clarification rather than a guess).
            dispatcher.utter_message(response="utter_default")
            return []
        elif fallback_count == 2:
            # Stage 2: constrained quick-reply options
            dispatcher.utter_message(response="utter_ask_rephrase")
            return []
        else:
            # Stage 3: escalate to human handover
            dispatcher.utter_message(
                text="I'm having trouble understanding. Let me bring in a human advisor."
            )
            return [FollowupAction("action_human_handover")]


# ---------------------------------------------------------------------------
# LLM-powered advisor for open-ended / free-form sustainable-travel questions
# ---------------------------------------------------------------------------
class ActionBookFlight(Action):
    """Real flight booking: live fare (Travelpayouts) + Aviasales booking deep-link.
    Asks for origin/destination first if they're missing (never assumes them)."""
    def name(self) -> Text:
        return "action_book_flight"

    def run(self, dispatcher, tracker, domain) -> List[Dict[Text, Any]]:
        origin = tracker.get_slot("origin")
        destination = tracker.get_slot("destination") or ""
        if not destination:
            dispatcher.utter_message(text="Which city would you like to fly to?")
            return []
        if not origin:
            dispatcher.utter_message(text=(
                f"Sure — which city would you be flying from to reach {destination}? "
                "(e.g. 'from Delhi')"
            ))
            return []

        # Live fares need a city/airport, not a country. Guide the user if needed.
        if is_country(origin):
            dispatcher.utter_message(text=city_not_country_message(origin))
            return [SlotSet("origin", None)]

        dep = departure_param_from_slot(tracker.get_slot("travel_dates"))
        flight = fetch_tp_flight(origin, destination, dep)
        url = flight_booking_url(origin, destination)
        if flight and flight.get("price"):
            summary = (f"Cheapest fare from €{flight['price']} "
                       f"({flight.get('airline', 'n/a')}, dep {flight.get('depart', '')}).")
        else:
            summary = "Live fares and booking are available on Aviasales."

        dispatcher.utter_message(json_message={
            "type": "flight_card",
            "origin": origin, "destination": destination,
            "price": (flight or {}).get("price"),
            "airline": (flight or {}).get("airline"),
            "depart": (flight or {}).get("depart"),
            "booking_url": url,
        })
        dispatcher.utter_message(text=(
            f"✈️ {origin} → {destination}. {summary}\n"
            "Tip: rail is far lower-carbon where available."
        ))
        return []


class ActionStartTrip(Action):
    """Start trip planning from a free-form travel request, capturing whatever
    destination the user named (entity, or by stripping filler words) and then
    handing over to the intake form."""
    def name(self) -> Text:
        return "action_start_trip"

    def run(self, dispatcher, tracker, domain) -> List[Dict[Text, Any]]:
        dest = None
        # 1) Use an extracted destination entity if present.
        for ent in tracker.latest_message.get("entities", []):
            if ent.get("entity") == "destination":
                dest = ent.get("value")
                break
        # 2) Otherwise strip common filler from the raw message.
        if not dest:
            text = (tracker.latest_message.get("text") or "").strip()
            lowered = text.lower()
            for filler in ["i would like to travel to", "i would like to travel",
                           "i want to travel to", "i want to travel", "i want to go to",
                           "i would like to go to", "i'd like to visit", "i want to visit",
                           "take me to", "plan a trip to", "plan a sustainable trip to",
                           "travel to", "go to", "visit"]:
                if filler in lowered:
                    dest = text[lowered.index(filler) + len(filler):].strip(" .!?")
                    break
            if not dest and 1 <= len(text.split()) <= 3:
                dest = text  # short message that is probably just the place

        # Proceed only for a supported destination (typo-tolerant; also scans the
        # whole message in case entity/filler extraction was imperfect).
        canonical = (match_destination(dest) if dest else None) \
            or find_destination_in_text(tracker.latest_message.get("text", ""))
        if canonical:
            return [SlotSet("destination", canonical),
                    FollowupAction("trip_intake_form")]
        if dest:
            # Named something, but it isn't supported: politely decline + options.
            dispatcher.utter_message(
                text=unsupported_destination_message(),
                buttons=destination_buttons(),
            )
            return [SlotSet("destination", None)]
        dispatcher.utter_message(
            text="Sounds good — which destination would you like to plan for?",
            buttons=destination_buttons(),
        )
        return []


class ActionAskDestination(Action):
    """
    Dynamically builds the destination quick-reply buttons from the database
    (so all curated destinations appear automatically) and invites free text for
    any other city. Used by the form when requesting the 'destination' slot.
    """
    def name(self) -> Text:
        return "action_ask_destination"

    def run(self, dispatcher, tracker, domain) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(
            text=(
                "Which destination are you considering? We currently plan trips to "
                f"{len(supported_destinations())} eco-certified destinations — "
                "tap one of the options below to get started."
            ),
            buttons=destination_buttons(),
        )
        return []


class ActionLLMAdvisor(Action):
    def name(self) -> Text:
        return "action_llm_advisor"

    def run(self, dispatcher, tracker, domain) -> List[Dict[Text, Any]]:
        user_msg = tracker.latest_message.get("text", "")
        answer = llm_chat(
            ADVISOR_SYSTEM_PROMPT,
            build_advisor_context(tracker) + "\nUser question: " + user_msg,
        )
        if answer:
            dispatcher.utter_message(text=answer)
        else:
            dispatcher.utter_message(
                text=(
                    "I can help with sustainable trip planning, carbon footprints, "
                    "eco-certified hotels and low-carbon transport. Could you rephrase, "
                    "or would you like me to connect you to a human advisor?"
                )
            )
        return []
