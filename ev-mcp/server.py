"""EV-Charging-MCP-Server.

MCP-Server (FastMCP, Streamable HTTP) für Ladesäulen-Suche (Open Charge Map),
Korridorsuche entlang einer Route (OSRM) und ABRP-Deeplinks.

Tool-Beschreibungen bewusst auf Englisch (bessere Tool-Selection durch Claude),
Kommentare und Logs auf Deutsch.

Auth: bewusst authless — Claude Custom Connectors erlauben das für öffentliche,
schreibfreie Daten (Stand 08/2026, docs.claude.com). Der Server ist strikt
read-only. Upgrade-Pfad auf OAuth: FastMCP-Auth-Provider, siehe README.
"""

import json
import logging
import os
import urllib.parse

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from cache import Cache
from ocm_client import OCMClient, OCMError
from routing import (
    RoutingClient,
    RoutingError,
    chunk_polylines,
    cumulative_km,
    haversine_km,
    nearest_route_point,
    sample_route,
)

# Logging nach stdout, damit `docker logs` funktioniert. Keine Keys loggen!
logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("ev-mcp")

# Default-Fahrzeug: Hyundai IONIQ 5 (77,4 kWh). Der exakte ABRP-Typecode muss
# aus https://api.iternio.com/1/tlm/get_carmodels_list ermittelt und in .env
# eingetragen werden (siehe scripts/find_carmodel.py und README).
ABRP_CAR_MODEL = os.environ.get("ABRP_CAR_MODEL", "")
# Parametername für den Start-SoC im ABRP-Deeplink. Laut Übergabe unverifiziert
# und daher NICHT hartkodiert: erst nach Verifikation gegen
# https://documenter.getpostman.com/view/7396339/TWDTNeds in .env setzen.
ABRP_SOC_PARAM = os.environ.get("ABRP_SOC_PARAM", "")

ABRP_ATTRIBUTION = (
    "Per ABRP terms, when showing this link the link text must credit "
    "ABRP / ABetterRouteplanner.com (e.g. 'Open route in ABRP "
    "(ABetterRouteplanner.com)')."
)

mcp = FastMCP("ev-charging")

cache = Cache()
ocm = OCMClient(cache)
router = RoutingClient(cache)


# ----------------------------------------------------------------------
# Hilfsfunktionen
# ----------------------------------------------------------------------

async def _ref_maps() -> dict:
    """Baut Lookup-Tabellen ID→Titel aus den OCM-Referenzdaten."""
    ref = await ocm.reference_data()

    def to_map(collection: str) -> dict:
        return {e["ID"]: e.get("Title") for e in ref.get(collection, []) or []}

    return {
        "operators": to_map("Operators"),
        "connectiontypes": to_map("ConnectionTypes"),
        "currenttypes": to_map("CurrentTypes"),
        "usagetypes": to_map("UsageTypes"),
        "statustypes": to_map("StatusTypes"),
    }


def _format_station(poi: dict, maps: dict) -> dict:
    """Reduziert eine (kompakte) OCM-POI-Antwort auf das, was Claude braucht."""
    addr = poi.get("AddressInfo") or {}
    connections = []
    for c in poi.get("Connections") or []:
        connections.append(
            {
                "type": maps["connectiontypes"].get(c.get("ConnectionTypeID")),
                "power_kw": c.get("PowerKW"),
                "current": maps["currenttypes"].get(c.get("CurrentTypeID")),
                "quantity": c.get("Quantity"),
                "status": maps["statustypes"].get(c.get("StatusTypeID")),
            }
        )
    station = {
        "ocm_id": poi.get("ID"),
        "name": addr.get("Title"),
        "address": ", ".join(
            filter(None, [addr.get("AddressLine1"), addr.get("Postcode"), addr.get("Town")])
        ),
        "latitude": addr.get("Latitude"),
        "longitude": addr.get("Longitude"),
        "operator": maps["operators"].get(poi.get("OperatorID")),
        "usage": maps["usagetypes"].get(poi.get("UsageTypeID")),
        "status": maps["statustypes"].get(poi.get("StatusTypeID")),
        "number_of_points": poi.get("NumberOfPoints"),
        "connections": connections,
        "access_comments": addr.get("AccessComments"),
        "last_verified": poi.get("DateLastVerified"),
    }
    return station


def _max_power_kw(station: dict) -> float:
    return max((c.get("power_kw") or 0) for c in station["connections"]) if station[
        "connections"
    ] else 0.0


async def _resolve_place(value: str) -> tuple[float, float, str]:
    """Akzeptiert "lat,lon" oder eine Adresse; liefert (lat, lon, Anzeigename)."""
    parts = value.split(",")
    if len(parts) == 2:
        try:
            return float(parts[0]), float(parts[1]), value
        except ValueError:
            pass
    hit = await router.geocode(value)
    return hit["latitude"], hit["longitude"], hit["display_name"]


def _error(exc: Exception) -> dict:
    """Einheitliches Fehlerformat, damit Claude API-Ausfall von "nichts
    gefunden" unterscheiden kann."""
    logger.error("Tool-Fehler: %s", exc)
    return {"error": str(exc)}


# ----------------------------------------------------------------------
# Tools
# ----------------------------------------------------------------------

@mcp.tool
async def search_charging_stations(
    latitude: float,
    longitude: float,
    radius_km: float = 25,
    min_power_kw: float | None = None,
    connector_types: list[str] | None = None,
    operator: str | None = None,
    max_results: int = 10,
) -> dict:
    """Search EV charging stations around a location (data: Open Charge Map).

    Results are ranked by relevance (charging power weighted against distance),
    not by distance alone — a 350 kW HPC site 8 km away ranks above a 22 kW AC
    post next door. Each station includes per-connector plug type, power in kW,
    AC/DC, operator, access conditions and the last OCM verification date.
    connector_types accepts plain names like "CCS", "Type2", "CHAdeMO".
    """
    try:
        ct_ids = (
            await ocm.resolve_connection_types(connector_types) if connector_types else None
        )
        if connector_types and not ct_ids:
            return {"error": f"Unknown connector type(s): {connector_types}"}
        op_ids = await ocm.resolve_operators(operator) if operator else None
        if operator and not op_ids:
            return {"error": f"No Open Charge Map operator matches {operator!r}."}
        pois = await ocm.search_radius(
            latitude,
            longitude,
            radius_km,
            min_power_kw=min_power_kw,
            connectiontype_ids=ct_ids,
            operator_ids=op_ids,
            maxresults=max(50, max_results * 3),  # mehr holen, dann nach Relevanz kürzen
        )
        maps = await _ref_maps()
    except OCMError as exc:
        return _error(exc)

    stations = []
    for poi in pois:
        s = _format_station(poi, maps)
        if s["latitude"] is None:
            continue
        s["distance_km"] = round(
            haversine_km(latitude, longitude, s["latitude"], s["longitude"]), 1
        )
        # Relevanz: Leistung gegen Nähe abwägen (+5 km Sockel, damit
        # unmittelbare Nähe schwache AC-Lader nicht nach oben spült)
        s["_score"] = _max_power_kw(s) / (s["distance_km"] + 5)
        stations.append(s)
    stations.sort(key=lambda s: s.pop("_score"), reverse=True)
    return {"count": len(stations[:max_results]), "stations": stations[:max_results]}


@mcp.tool
async def get_station_details(ocm_id: int) -> dict:
    """Get full details for one charging station by its Open Charge Map ID,
    including user comments and fault reports. The comments are OCM's only
    availability/reliability proxy — read them to judge whether the site
    actually works.
    """
    try:
        poi = await ocm.poi_details(ocm_id)
        maps = await _ref_maps()
    except OCMError as exc:
        return _error(exc)
    station = _format_station(poi, maps)
    comments = []
    for c in poi.get("UserComments") or []:
        comments.append(
            {
                "date": c.get("DateCreated"),
                "user": c.get("UserName"),
                "type_id": c.get("CommentTypeID"),
                "rating": c.get("Rating"),
                "comment": c.get("Comment"),
            }
        )
    station["user_comments"] = comments
    station["media_count"] = len(poi.get("MediaItems") or [])
    return station


@mcp.tool
async def find_stations_along_route(
    origin: str,
    destination: str,
    corridor_km: float = 5,
    min_power_kw: float = 50,
    max_results: int = 15,
) -> dict:
    """Find EV charging stations along the driving route between two places.

    origin/destination accept an address ("Ischgl") or "lat,lon". Returns
    stations sorted by route position, each with route_km (distance from the
    start along the route — use this for range planning) and detour_km
    (offset from the route). Route comes from OSRM, stations from Open
    Charge Map within corridor_km of the route.
    """
    try:
        olat, olon, oname = await _resolve_place(origin)
        dlat, dlon, dname = await _resolve_place(destination)
        route = await router.route((olat, olon), (dlat, dlon))
    except RoutingError as exc:
        return _error(exc)

    coords = route["coords"]
    cum = cumulative_km(coords)
    # Geometrie ausdünnen: Auflösung an die Korridorbreite koppeln, damit
    # keine Station durchs Sampling-Raster fällt.
    sampled = sample_route(coords, step_km=max(2.0, corridor_km / 2))

    seen: dict[int, dict] = {}
    try:
        for encoded in chunk_polylines(sampled):
            pois = await ocm.search_polyline(
                encoded, corridor_km, min_power_kw=min_power_kw, maxresults=200
            )
            for poi in pois:
                if poi.get("ID") not in seen:
                    seen[poi["ID"]] = poi
        maps = await _ref_maps()
    except OCMError as exc:
        return _error(exc)

    stations = []
    for poi in seen.values():
        s = _format_station(poi, maps)
        if s["latitude"] is None:
            continue
        route_km, detour_km = nearest_route_point(
            s["latitude"], s["longitude"], sampled, cumulative_km(sampled)
        )
        s["route_km"] = round(route_km, 1)
        s["detour_km"] = round(detour_km, 1)
        stations.append(s)
    stations.sort(key=lambda s: s["route_km"])
    return {
        "origin": oname,
        "destination": dname,
        "route_distance_km": route["distance_km"],
        "route_duration_min": route["duration_min"],
        "count": len(stations[:max_results]),
        "stations": stations[:max_results],
    }


@mcp.tool
async def build_abrp_link(
    origin: str,
    destination: str,
    car_model: str | None = None,
    initial_soc_percent: float | None = None,
    via: list[str] | None = None,
) -> dict:
    """Build an ABRP (ABetterRouteplanner.com) deep-link URL for an EV route
    plan. origin/destination/via accept an address or "lat,lon". Returns a URL
    the user can tap to open the exact consumption-based plan in ABRP.

    IMPORTANT: when presenting the link, the visible link text MUST credit
    ABRP / ABetterRouteplanner.com — this is required by ABRP's terms for free
    deep-link usage.
    """
    destinations = []
    try:
        for place in [origin, *(via or []), destination]:
            parts = place.split(",")
            if len(parts) == 2:
                try:
                    destinations.append(
                        {"lat": float(parts[0]), "lon": float(parts[1])}
                    )
                    continue
                except ValueError:
                    pass
            destinations.append({"address": place})
    except RoutingError as exc:
        return _error(exc)

    model = car_model or ABRP_CAR_MODEL
    params: list[tuple[str, str]] = []
    if model:
        params.append(("car_model", model))
    params.append(("destinations", json.dumps(destinations, separators=(",", ":"), ensure_ascii=False)))

    result: dict = {}
    if initial_soc_percent is not None:
        if ABRP_SOC_PARAM:
            params.append((ABRP_SOC_PARAM, str(initial_soc_percent)))
        else:
            # Der SoC-Parametername ist gegen die ABRP-Doku noch nicht
            # verifiziert (siehe README) — lieber weglassen als raten.
            result["note"] = (
                "initial_soc_percent was ignored: the ABRP deep-link parameter "
                "name for start SoC is not verified/configured on this server "
                "(ABRP_SOC_PARAM). Set the SoC manually in ABRP."
            )
    if not model:
        result.setdefault("note", "")
        result["note"] = (
            result.get("note", "")
            + " No car model configured (ABRP_CAR_MODEL) or given — ABRP will "
            "use the user's own default vehicle."
        ).strip()

    query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    result["url"] = f"https://abetterrouteplanner.com/?{query}"
    result["attribution"] = ABRP_ATTRIBUTION
    return result


@mcp.tool
async def geocode(query: str) -> dict:
    """Geocode an address or place name to coordinates (OpenStreetMap
    Nominatim). Use this to feed lat/lon into the other tools."""
    try:
        return await router.geocode(query)
    except RoutingError as exc:
        return _error(exc)


# ----------------------------------------------------------------------
# Healthcheck für Docker Compose
# ----------------------------------------------------------------------

@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "ev-mcp"})


if __name__ == "__main__":
    port = int(os.environ.get("MCP_PORT", "8000"))
    cache.cleanup()
    logger.info("Starte EV-Charging-MCP auf Port %d (Streamable HTTP, /mcp)", port)
    # Streamable HTTP — das von Claude Custom Connectors bevorzugte Transport-
    # Verfahren (SSE ist deprecated). Endpoint: http://<host>:<port>/mcp
    mcp.run(transport="http", host="0.0.0.0", port=port)
