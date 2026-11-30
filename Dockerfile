FROM python:3.14.8-slim-trixie
ARG PLUGIN_BUILD_HASH=unknown
LABEL maintainer="LeTTo Plugin Page"
LABEL description="PagePlugin - frei gestaltbare interaktive Lernseiten fuer LeTTo"
LABEL org.opencontainers.image.revision="${PLUGIN_BUILD_HASH}"

ENV PLUGIN_BUILD_HASH=${PLUGIN_BUILD_HASH} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SERVICEPATH=/pluginpage \
    RESOURCE_DIR=/app/resources \
    PLUGIN_DATA_DIR=/data

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl dos2unix \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check

COPY app ./app
COPY resources ./resources
COPY scripts/*.sh /scripts/
RUN dos2unix /scripts/*.sh && chmod 755 /scripts/*.sh && mkdir -p /log /data

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 CMD bash /scripts/healthcheck.sh

EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips", "*"]
