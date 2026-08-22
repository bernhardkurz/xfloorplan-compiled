"""SQLite-Cache mit TTL für API-Antworten.

OCM hat Rate-Limits und die Stammdaten ändern sich langsam — deshalb werden
alle API-Antworten (OCM, OSRM, Nominatim) hier zwischengespeichert.
Der Pfad zur DB kommt aus der Umgebung (CACHE_DB_PATH), damit die Datei
in einem Named Volume liegen kann.
"""

import json
import logging
import os
import sqlite3
import threading
import time

logger = logging.getLogger("ev-mcp.cache")

# TTLs in Sekunden (siehe Vorgaben: 24 h Stammdaten, 1 h Kommentare)
TTL_STAMMDATEN = 24 * 3600
TTL_KOMMENTARE = 1 * 3600
TTL_REFERENZDATEN = 24 * 3600
TTL_GEOCODING = 30 * 24 * 3600  # Adressen ändern sich praktisch nie
TTL_ROUTE = 24 * 3600


class Cache:
    """Einfacher Key/Value-Cache auf SQLite-Basis mit Ablaufzeit pro Eintrag."""

    def __init__(self, db_path: str | None = None):
        self._db_path = db_path or os.environ.get("CACHE_DB_PATH", "/data/cache.db")
        parent = os.path.dirname(self._db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        # check_same_thread=False + eigenes Lock, weil der MCP-Server
        # Anfragen aus verschiedenen Threads/Tasks bedienen kann.
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS cache ("
                " key TEXT PRIMARY KEY,"
                " value TEXT NOT NULL,"
                " expires_at REAL NOT NULL)"
            )
            self._conn.commit()

    def get(self, key: str):
        """Liefert den gecachten Wert oder None, wenn abgelaufen/nicht vorhanden."""
        with self._lock:
            row = self._conn.execute(
                "SELECT value, expires_at FROM cache WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return None
        value, expires_at = row
        if expires_at < time.time():
            with self._lock:
                self._conn.execute("DELETE FROM cache WHERE key = ?", (key,))
                self._conn.commit()
            return None
        return json.loads(value)

    def set(self, key: str, value, ttl_seconds: float) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO cache (key, value, expires_at) VALUES (?, ?, ?)",
                (key, json.dumps(value), time.time() + ttl_seconds),
            )
            self._conn.commit()

    def cleanup(self) -> int:
        """Entfernt abgelaufene Einträge; Rückgabe = Anzahl gelöschter Zeilen."""
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM cache WHERE expires_at < ?", (time.time(),)
            )
            self._conn.commit()
            if cur.rowcount:
                logger.info("Cache-Cleanup: %d abgelaufene Einträge entfernt", cur.rowcount)
            return cur.rowcount
