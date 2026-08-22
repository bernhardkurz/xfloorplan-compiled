#!/usr/bin/env python3
"""Sucht den ABRP-Typecode für ein Fahrzeug.

Fragt die öffentliche Iternio-API ab (kein API-Key nötig) und filtert nach
einem Suchbegriff. Den passenden Code (77,4-kWh-IONIQ-5) dann als
ABRP_CAR_MODEL in .env eintragen.

Aufruf:  python scripts/find_carmodel.py ioniq
"""

import json
import sys
import urllib.request

URL = "https://api.iternio.com/1/tlm/get_carmodels_list"


def main() -> None:
    needle = (sys.argv[1] if len(sys.argv) > 1 else "").lower()
    with urllib.request.urlopen(URL, timeout=30) as resp:
        data = json.load(resp)
    # Antwortformat: {"status": "ok", "result": {"<typecode>": {...}, ...}}
    # bzw. je nach API-Version eine Liste — beides abdecken.
    result = data.get("result", data)
    if isinstance(result, dict):
        items = result.items()
    else:
        items = ((e.get("model"), e) for e in result)
    hits = 0
    for code, info in items:
        text = f"{code} {json.dumps(info, ensure_ascii=False)}"
        if needle in text.lower():
            name = info.get("name", info) if isinstance(info, dict) else info
            print(f"{code}\t{name}")
            hits += 1
    if not hits:
        print(f"Keine Treffer für {needle!r}.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
