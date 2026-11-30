#!/usr/bin/env bash
# Installiert das Page-Plugin auf einem LeTTo-Linux-Server (Docker-Installation unter /opt/letto/docker):
#   sudo bash install.sh [--dry-run] [compose-verzeichnis] [proxy-verzeichnis]
# Kopiert die Compose-Datei und die Proxy-Konfiguration, zieht das Image, startet den Container, laedt nginx neu.
# Voraussetzung: Image ist auf Docker Hub (PLUGIN_IMAGE in der .env des Servers oder hier als Umgebungsvariable).
set -euo pipefail

dry=false
args=()
for a in "$@"; do [[ "$a" == "--dry-run" ]] && dry=true || args+=("$a"); done
compose_dir="${args[0]:-/opt/letto/docker/compose/letto}"
proxy_dir="${args[1]:-/opt/letto/docker/proxy}"
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
run() { echo "+ $*"; $dry || "$@"; }

run mkdir -p /opt/letto/docker/storage/pluginpage /opt/letto/docker/storage/log/pluginpage
run cp "$root/yml/docker-service-pluginpage.yml" "$compose_dir/docker-service-pluginpage.yml"
run cp "$root/proxy/pluginpage.conf" "$proxy_dir/pluginpage.conf"
run docker compose --project-directory "$compose_dir" -f "$compose_dir/docker-service-pluginpage.yml" pull
run docker compose --project-directory "$compose_dir" -f "$compose_dir/docker-service-pluginpage.yml" up -d
# nginx-Container des LeTTo-Proxys: Konfiguration pruefen und neu laden
proxy_container="$(docker ps --format '{{.Names}}' | grep -i -m1 -E 'proxy|nginx' || true)"
if [[ -n "$proxy_container" ]]; then
    run docker exec "$proxy_container" nginx -t
    run docker exec "$proxy_container" nginx -s reload
else
    echo 'Proxy-Container nicht gefunden: nginx bitte manuell pruefen und neu laden.'
fi
echo 'Fertig. Das Plugin registriert sich selbst am Setup-Service (Typ "Page"); danach LeTTo-Seite neu laden.'
