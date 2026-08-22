# EV-Charging-MCP — schlankes Python-Image, läuft als Non-Root-User.
# Secrets kommen ausschließlich zur Laufzeit über .env / Compose-Umgebung,
# niemals ins Image.
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py ocm_client.py routing.py cache.py ./

# Non-Root-User; /data gehört ihm (SQLite-Cache, Named Volume)
RUN useradd --create-home mcp && mkdir -p /data && chown mcp:mcp /data
USER mcp

ENV MCP_PORT=8000 \
    CACHE_DB_PATH=/data/cache.db

EXPOSE 8000

# Healthcheck ohne curl (nicht im slim-Image): Python-Einzeiler
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"MCP_PORT\"]}/health', timeout=4)" || exit 1

CMD ["python", "server.py"]
