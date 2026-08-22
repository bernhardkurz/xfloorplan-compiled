"""Client für die Open-Charge-Map-API (https://api.openchargemap.io/v3).

Verifizierte Parameter des /poi-Endpoints (Quelle: ocm-openapi-spec.yaml und
POIManager.cs im openchargemap/ocm-system-Repo): latitude, longitude, distance,
distanceunit, maxresults, connectiontypeid, operatorid, minpowerkw, polyline,
includecomments, compact, verbose, client, key bzw. X-API-Key-Header.

Alle Antworten laufen durch den SQLite-Cache. Fehler werden als OCMError
geworfen, damit die Tools klar zwischen "keine Ladesäule gefunden" und
"API kaputt" unterscheiden können.
"""

import hashlib
import json
import logging
import os

import httpx

from cache import Cache, TTL_KOMMENTARE, TTL_REFERENZDATEN, TTL_STAMMDATEN

logger = logging.getLogger("ev-mcp.ocm")

OCM_BASE_URL = os.environ.get("OCM_BASE_URL", "https://api.openchargemap.io/v3")
CLIENT_NAME = "ev-mcp"


class OCMError(Exception):
    """Fehler bei der Kommunikation mit Open Charge Map (Timeout, HTTP-Fehler …)."""


def _cache_key(prefix: str, params: dict) -> str:
    blob = json.dumps(params, sort_keys=True)
    return f"{prefix}:{hashlib.sha256(blob.encode()).hexdigest()}"


class OCMClient:
    def __init__(self, cache: Cache):
        self._cache = cache
        api_key = os.environ.get("OCM_API_KEY", "")
        if not api_key:
            logger.warning("OCM_API_KEY ist nicht gesetzt — OCM drosselt Anfragen ohne Key stark.")
        headers = {"User-Agent": CLIENT_NAME}
        if api_key:
            # Key nur im Header, nie in der URL — so landet er nicht in Logs.
            headers["X-API-Key"] = api_key
        self._http = httpx.AsyncClient(
            base_url=OCM_BASE_URL, headers=headers, timeout=30.0
        )
        # Referenzdaten werden beim ersten Zugriff geladen und im Prozess gehalten.
        self._refdata: dict | None = None

    async def _get(self, path: str, params: dict, cache_prefix: str, ttl: float):
        key = _cache_key(cache_prefix, params)
        cached = self._cache.get(key)
        if cached is not None:
            logger.info("Cache-Treffer für %s", cache_prefix)
            return cached
        try:
            resp = await self._http.get(path, params={**params, "client": CLIENT_NAME})
            resp.raise_for_status()
            data = resp.json()
        except httpx.TimeoutException as exc:
            raise OCMError(f"Open Charge Map timed out ({path}). Try again later.") from exc
        except httpx.HTTPStatusError as exc:
            raise OCMError(
                f"Open Charge Map returned HTTP {exc.response.status_code} for {path}."
            ) from exc
        except httpx.HTTPError as exc:
            raise OCMError(f"Open Charge Map request failed: {exc.__class__.__name__}") from exc
        self._cache.set(key, data, ttl)
        return data

    # ------------------------------------------------------------------
    # Referenzdaten (ConnectionTypes, Operators) — einmal laden, cachen
    # ------------------------------------------------------------------

    async def reference_data(self) -> dict:
        if self._refdata is None:
            self._refdata = await self._get(
                "/referencedata", {}, "ocm:refdata", TTL_REFERENZDATEN
            )
        return self._refdata

    async def resolve_connection_types(self, names: list[str]) -> list[int]:
        """Übersetzt Klartext-Steckertypen ("CCS", "Type2", "CHAdeMO") in OCM-IDs.

        Es wird per Substring gegen die Titel der Referenzdaten gematcht, damit
        z. B. "CCS" sowohl "CCS (Type 1)" als auch "CCS (Type 2)" trifft.
        """
        ref = await self.reference_data()
        ids: list[int] = []
        for name in names:
            needle = name.lower().replace(" ", "").replace("-", "")
            for ct in ref.get("ConnectionTypes", []):
                title = (ct.get("Title") or "").lower().replace(" ", "").replace("-", "")
                formal = (ct.get("FormalName") or "").lower().replace(" ", "").replace("-", "")
                if needle in title or needle in formal:
                    ids.append(ct["ID"])
        return sorted(set(ids))

    async def resolve_operators(self, name: str) -> list[int]:
        """Übersetzt einen Betreibernamen (Substring) in OCM-Operator-IDs."""
        ref = await self.reference_data()
        needle = name.lower()
        return sorted(
            op["ID"]
            for op in ref.get("Operators", [])
            if needle in (op.get("Title") or "").lower()
        )

    async def operator_title(self, operator_id: int | None) -> str | None:
        if operator_id is None:
            return None
        ref = await self.reference_data()
        for op in ref.get("Operators", []):
            if op["ID"] == operator_id:
                return op.get("Title")
        return None

    async def connection_type_title(self, ct_id: int | None) -> str | None:
        if ct_id is None:
            return None
        ref = await self.reference_data()
        for ct in ref.get("ConnectionTypes", []):
            if ct["ID"] == ct_id:
                return ct.get("Title")
        return None

    # ------------------------------------------------------------------
    # POI-Abfragen
    # ------------------------------------------------------------------

    async def search_radius(
        self,
        latitude: float,
        longitude: float,
        radius_km: float,
        min_power_kw: float | None = None,
        connectiontype_ids: list[int] | None = None,
        operator_ids: list[int] | None = None,
        maxresults: int = 50,
    ) -> list[dict]:
        params: dict = {
            "output": "json",
            "latitude": round(latitude, 5),
            "longitude": round(longitude, 5),
            "distance": radius_km,
            "distanceunit": "km",
            "maxresults": maxresults,
            "compact": "true",
            "verbose": "false",
        }
        if min_power_kw:
            params["minpowerkw"] = min_power_kw
        if connectiontype_ids:
            params["connectiontypeid"] = ",".join(map(str, connectiontype_ids))
        if operator_ids:
            params["operatorid"] = ",".join(map(str, operator_ids))
        return await self._get("/poi", params, "ocm:poi", TTL_STAMMDATEN)

    async def search_polyline(
        self,
        encoded_polyline: str,
        corridor_km: float,
        min_power_kw: float | None = None,
        maxresults: int = 100,
    ) -> list[dict]:
        """Sucht Ladepunkte entlang einer encodierten Polyline (Korridorsuche)."""
        params: dict = {
            "output": "json",
            "polyline": encoded_polyline,
            "distance": corridor_km,
            "distanceunit": "km",
            "maxresults": maxresults,
            "compact": "true",
            "verbose": "false",
        }
        if min_power_kw:
            params["minpowerkw"] = min_power_kw
        return await self._get("/poi", params, "ocm:poi-line", TTL_STAMMDATEN)

    async def poi_details(self, ocm_id: int) -> dict:
        """Volle Details inkl. User-Comments; Kommentare cachen nur 1 h."""
        params = {
            "output": "json",
            "chargepointid": ocm_id,
            "includecomments": "true",
            "compact": "true",
            "verbose": "false",
        }
        data = await self._get("/poi", params, "ocm:detail", TTL_KOMMENTARE)
        if not data:
            raise OCMError(f"No station found on Open Charge Map with id {ocm_id}.")
        return data[0]

    async def close(self):
        await self._http.aclose()
