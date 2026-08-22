"""Routing (OSRM) und Geocoding (Nominatim).

- OSRM: Standardmäßig der öffentliche Demo-Server (rate-limited!). Über
  OSRM_BASE_URL kann ein eigener OSRM-Container auf docker01 eingetragen
  werden, ohne Code zu ändern.
- Nominatim: 1 Request/Sekunde laut Usage Policy, korrekter User-Agent
  ist Pflicht (NOMINATIM_USER_AGENT in .env setzen).
"""

import asyncio
import hashlib
import logging
import math
import os

import httpx
import polyline as polyline_codec

from cache import Cache, TTL_GEOCODING, TTL_ROUTE

logger = logging.getLogger("ev-mcp.routing")

OSRM_BASE_URL = os.environ.get("OSRM_BASE_URL", "https://router.project-osrm.org")
NOMINATIM_BASE_URL = os.environ.get(
    "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
)
NOMINATIM_USER_AGENT = os.environ.get(
    "NOMINATIM_USER_AGENT", "ev-mcp/1.0 (charging-station MCP server)"
)

# OCM akzeptiert die Polyline als URL-Parameter — zu lange URLs schlagen fehl.
# Deshalb wird die Route bei Bedarf in mehrere Teilstücke zerlegt.
MAX_ENCODED_POLYLINE_CHARS = 4000


class RoutingError(Exception):
    """Fehler bei OSRM oder Nominatim."""


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Großkreisdistanz in Kilometern."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def cumulative_km(coords: list[tuple[float, float]]) -> list[float]:
    """Streckenkilometer ab Start für jeden Routenpunkt."""
    out = [0.0]
    for (a, b), (c, d) in zip(coords, coords[1:]):
        out.append(out[-1] + haversine_km(a, b, c, d))
    return out


def sample_route(
    coords: list[tuple[float, float]], step_km: float
) -> list[tuple[float, float]]:
    """Dünnt die Routengeometrie auf ca. einen Punkt pro step_km aus.

    Die volle OSRM-Geometrie hat für 450 km Autobahn tausende Punkte —
    für die OCM-Korridorsuche reicht ein Bruchteil davon.
    """
    if len(coords) < 3:
        return coords
    cum = cumulative_km(coords)
    sampled = [coords[0]]
    next_at = step_km
    for pt, km in zip(coords[1:-1], cum[1:-1]):
        if km >= next_at:
            sampled.append(pt)
            next_at = km + step_km
    sampled.append(coords[-1])
    return sampled


def chunk_polylines(
    coords: list[tuple[float, float]], max_chars: int = MAX_ENCODED_POLYLINE_CHARS
) -> list[str]:
    """Encodiert die Route als eine oder mehrere Polylines unterhalb des URL-Limits.

    Aufeinanderfolgende Teilstücke überlappen um einen Punkt, damit an den
    Schnittstellen keine Lücke im Suchkorridor entsteht.
    """
    chunks: list[str] = []
    start = 0
    while start < len(coords) - 1:
        end = len(coords)
        while True:
            encoded = polyline_codec.encode(coords[start:end])
            if len(encoded) <= max_chars or end - start <= 2:
                break
            end = start + max(2, (end - start) // 2)
        chunks.append(encoded)
        start = end - 1  # Überlappung um einen Punkt
    return chunks


def nearest_route_point(
    lat: float, lon: float, coords: list[tuple[float, float]], cum: list[float]
) -> tuple[float, float]:
    """Liefert (Streckenkilometer, Abstand zur Route in km) für einen Punkt.

    Bewusst punktbasiert statt mit Segmentprojektion — bei der Sampling-
    Auflösung von wenigen km ist der Fehler klein genug für Reichweitenplanung.
    """
    best_km, best_dist = 0.0, float("inf")
    for (rlat, rlon), km in zip(coords, cum):
        d = haversine_km(lat, lon, rlat, rlon)
        if d < best_dist:
            best_dist, best_km = d, km
    return best_km, best_dist


class RoutingClient:
    def __init__(self, cache: Cache):
        self._cache = cache
        self._http = httpx.AsyncClient(timeout=30.0)
        self._nominatim_lock = asyncio.Lock()
        self._last_nominatim_call = 0.0

    async def geocode(self, query: str) -> dict:
        """Adresse → Koordinaten via Nominatim (gecacht, max. 1 req/s)."""
        key = "geo:" + hashlib.sha256(query.strip().lower().encode()).hexdigest()
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        async with self._nominatim_lock:
            # Rate-Limit der Nominatim Usage Policy einhalten (1 req/s)
            loop = asyncio.get_running_loop()
            wait = self._last_nominatim_call + 1.05 - loop.time()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_nominatim_call = loop.time()
            try:
                resp = await self._http.get(
                    f"{NOMINATIM_BASE_URL}/search",
                    params={"q": query, "format": "jsonv2", "limit": 1},
                    headers={"User-Agent": NOMINATIM_USER_AGENT},
                )
                resp.raise_for_status()
                results = resp.json()
            except httpx.HTTPError as exc:
                raise RoutingError(
                    f"Geocoding service (Nominatim) failed: {exc.__class__.__name__}"
                ) from exc
        if not results:
            raise RoutingError(f"Address not found: {query!r}")
        hit = results[0]
        result = {
            "query": query,
            "display_name": hit.get("display_name"),
            "latitude": float(hit["lat"]),
            "longitude": float(hit["lon"]),
        }
        self._cache.set(key, result, TTL_GEOCODING)
        return result

    async def route(
        self, origin: tuple[float, float], destination: tuple[float, float]
    ) -> dict:
        """Route via OSRM; Rückgabe: Koordinatenliste (lat, lon), Distanz, Dauer."""
        key = (
            f"route:{origin[0]:.4f},{origin[1]:.4f}"
            f"->{destination[0]:.4f},{destination[1]:.4f}"
        )
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        url = (
            f"{OSRM_BASE_URL}/route/v1/driving/"
            f"{origin[1]},{origin[0]};{destination[1]},{destination[0]}"
        )
        try:
            resp = await self._http.get(
                url, params={"overview": "full", "geometries": "polyline"}
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:
            raise RoutingError(
                f"Routing service (OSRM) failed: {exc.__class__.__name__}. "
                "The public demo server is rate-limited — retry in a moment."
            ) from exc
        if data.get("code") != "Ok" or not data.get("routes"):
            raise RoutingError(f"OSRM could not find a route (code={data.get('code')}).")
        r = data["routes"][0]
        result = {
            "coords": polyline_codec.decode(r["geometry"]),
            "distance_km": round(r["distance"] / 1000.0, 1),
            "duration_min": round(r["duration"] / 60.0),
        }
        self._cache.set(key, result, TTL_ROUTE)
        return result

    async def close(self):
        await self._http.aclose()
