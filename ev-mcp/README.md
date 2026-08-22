# EV-Charging-MCP

MCP-Server für E-Auto-Ladeinfrastruktur und Routenplanung. Läuft auf `docker01`
und wird über Cloudflare Tunnel als **Remote-MCP-Connector** für Claude
(Web/Mobile) bereitgestellt.

Datenquellen: [Open Charge Map](https://openchargemap.org) (Ladepunkte),
OSRM (Routing), Nominatim/OSM (Geocoding), ABRP-Deeplinks für die exakte
Verbrauchsrechnung.

Der Server ist **strikt read-only** — keine schreibenden Operationen.

## Tools

| Tool | Zweck |
| --- | --- |
| `search_charging_stations` | Ladepunkte im Umkreis, sortiert nach Relevanz (Leistung × Nähe) |
| `get_station_details` | Volldetails zu einer OCM-ID inkl. User-Comments (Verfügbarkeits-Proxy) |
| `find_stations_along_route` | Ladepunkte im Korridor entlang einer Route, mit **Streckenkilometer ab Start** |
| `build_abrp_link` | ABRP-Deeplink aus Start/Ziel/Fahrzeug |
| `geocode` | Adresse → Koordinaten (Nominatim) |

## Architektur-Entscheidungen (Rechercheergebnis)

* **Transport: Streamable HTTP.** Claude Custom Connectors bevorzugen
  Streamable HTTP; HTTP+SSE ist deprecated. FastMCP 2.x kann das nativ
  (`mcp.run(transport="http")`), Endpoint ist `/mcp`.
* **Auth: authless.** Claude erlaubt authless Custom Connectors ausdrücklich
  für öffentliche Daten; dieser Server liefert nur öffentliche, schreibfreie
  Daten. Ein statisches Bearer-Token ist im Connector-UI von Claude nicht
  vorgesehen (nur OAuth-Client-ID/-Secret) — die Alternative wäre OAuth 2.1
  mit Dynamic Client Registration, was FastMCP mittlerweile über seine
  Auth-Provider (u. a. OAuth-Proxy) nativ unterstützt. Für v1 unnötige
  Komplexität; Upgrade-Pfad ist dokumentiert im FastMCP-Auth-Guide.
* **ABRP-Deeplink:** Verifiziert sind `car_model`, `destinations`
  (JSON-Array mit `address`/`lat`/`lon`), `plan_uuid`, `charger_id`,
  `embedded`. Der Parametername für den **Start-SoC ließ sich nicht
  verifizieren** (die Postman-Doku ist JS-gerendert und war aus der
  Build-Umgebung nicht erreichbar) — er ist deshalb **nicht hartkodiert**,
  sondern wird erst nach Prüfung als `ABRP_SOC_PARAM` in `.env` gesetzt.
  Solange er leer ist, lässt `build_abrp_link` den SoC weg und sagt das im
  Tool-Ergebnis. Prüfen unter:
  <https://documenter.getpostman.com/view/7396339/TWDTNeds>
* **OCM:** `/v3/poi` unterstützt u. a. `polyline` + `distance`
  (Korridorsuche!), `minpowerkw`, `connectiontypeid`, `operatorid`,
  `includecomments`, `compact`. Key als `X-API-Key`-Header. Referenzdaten
  (`/v3/referencedata`) werden einmal geladen und 24 h gecacht.
* **Routing:** Default ist der öffentliche OSRM-Demo-Server (rate-limited,
  durch den 24-h-Routencache aber gut abgefedert). Über `OSRM_BASE_URL`
  lässt sich jederzeit ein eigener OSRM-Container auf docker01 einhängen —
  der braucht allerdings ein vorprozessiertes OSM-Extract (für DACH mehrere
  GB RAM/Disk), deshalb nicht Teil des v1-Stacks.

## Setup auf docker01

### 1. OCM-API-Key registrieren (kostenlos)

1. Auf <https://openchargemap.org> registrieren/anmelden.
2. Profilmenü → **my apps** → **Register An Application**.
3. Key in `.env` als `OCM_API_KEY` eintragen.

### 2. ABRP-Typecode ermitteln

```bash
python scripts/find_carmodel.py ioniq
```

Den Code der 77,4-kWh-Variante des IONIQ 5 heraussuchen und als
`ABRP_CAR_MODEL` in `.env` eintragen.

### 3. `.env` anlegen

```bash
cp .env.example .env
# … Werte eintragen. .env ist NICHT im Repo und gehört nicht ins Image.
```

### 4. Cloudflare Tunnel einrichten

1. Zero-Trust-Dashboard → **Networks → Tunnels → Create a tunnel**
   (Connector-Typ `cloudflared`).
2. Den angezeigten Docker-Token als `CLOUDFLARE_TUNNEL_TOKEN` in `.env`.
3. Im Tunnel unter **Public Hostname** eintragen:
   Subdomain `ev-mcp.<domain>` (mit Bernhard abstimmen) →
   Service `http://ev-mcp:8000`.
4. Kein Portforwarding, keine offenen Ports am Router — cloudflared baut die
   Verbindung von innen auf.

Alternative ohne Dashboard-Ingress: `cloudflared/config.yml` (Beispiel im
Repo) mounten und das `command` in `docker-compose.yml` umstellen.

### 5. Starten

```bash
docker compose up -d --build
docker logs -f ev-mcp        # Log geht nach stdout, keine Keys im Log
curl -s http://<docker01>:… # intern: Healthcheck läuft im Container selbst
```

Der MCP-Endpoint ist dann öffentlich: `https://ev-mcp.<domain>/mcp`

### 6. Connector in Claude eintragen

1. claude.ai → **Settings → Connectors → Add custom connector**.
2. URL: `https://ev-mcp.<domain>/mcp` — keine OAuth-Felder ausfüllen
   (authless).
3. Im Chat prüfen, dass die fünf Tools gelistet werden.

## Betrieb

* **Cache:** SQLite unter `/data/cache.db` im Named Volume `ev-mcp-data`.
  TTLs: Stammdaten/Routen 24 h, Kommentare 1 h, Geocoding 30 Tage. Eine
  zweite identische Abfrage kommt ohne OCM-Request zurück (im Log als
  „Cache-Treffer" sichtbar).
* **Backup:** Das Volume regelmäßig sichern, z. B.
  `docker run --rm -v ev-mcp-data:/data -v $PWD:/backup alpine tar czf /backup/ev-mcp-data.tgz /data`
  — der Cache ist zwar reproduzierbar, das Backup erspart aber nach einem
  Umzug/Restore das Neu-Aufwärmen gegen die rate-limitierten APIs.
* **Umzug auf anderen Host:** Repo-Verzeichnis + `.env` + Volume-Backup
  mitnehmen, `docker compose up -d --build` — keine hartkodierten Pfade.
* **Fehlerbild:** API-Ausfälle kommen als `{"error": "…"}` beim Tool an,
  nie als stillschweigend leere Liste — Claude kann so „keine Säule da"
  von „API kaputt" unterscheiden.

## Nicht in v1 (bewusst)

* Bluelink-Integration (Live-SoC) — erst nach Klärung der Credential-Ablage.
* ABRP Planning API (kostenpflichtig, kein Self-Service).
* Schreibende Operationen jeder Art.
