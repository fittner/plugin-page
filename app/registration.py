"""Registrierung des Plugins am LeTTo-Setup-Service (analog zum Plugin 'Python')."""

import asyncio
import logging
import os
import platform
import socket
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from app import settings as S

logger = logging.getLogger("plugin-page.registration")
TIMEZONE = ZoneInfo(os.getenv("TZ", "Europe/Berlin"))
# LeTTo-DateInteger: Sekunden seit 0000-01-01
EPOCH_OFFSET = 62_167_219_200
SERVICE_START_TIME = int(time.time()) + EPOCH_OFFSET


def _system_info() -> dict:
    ip = ""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
    except OSError:
        pass
    finally:
        sock.close()
    return {"bs": f"{platform.system()} {platform.version()}", "ip": ip}


def _payload(info: dict) -> dict:
    now = int(time.time()) + EPOCH_OFFSET
    fmt = "%d.%m.%Y %H:%M:%S"
    return {
        "name": S.CONF_PLUGIN_NAME, "version": S.CONF_VERSION, "author": S.CONF_PLUGIN_AUTHOR,
        "license": S.CONF_PLUGIN_LICENSE, "bs": info.get("bs", ""), "ip": info.get("ip", ""),
        "encoding": "UTF-8", "programmingLanguage": "python",
        "nwLettoAddress": S.NW_LETTO_ADDRESS, "dockerName": S.DOCKER_CONTAINER_NAME,
        "uriIntern": S.LETTO_PLUGIN_URI_INTERN + "/open", "extern": False, "uriExtern": S.LETTO_PLUGIN_URI_EXTERN,
        "plugin": True, "scalable": False, "stateless": True, "username": "", "password": "",
        "usePluginToken": False, "serviceStartTime": SERVICE_START_TIME, "lastRegistrationTime": now,
        "params": {},
        "htmlServiceStartTime": datetime.fromtimestamp(SERVICE_START_TIME - EPOCH_OFFSET, TIMEZONE).strftime(fmt),
        "htmlLastRegistrationTime": datetime.now(TIMEZONE).strftime(fmt),
    }


async def _wait_until_ready() -> None:
    base = S.LETTO_PLUGIN_URI_INTERN.rstrip("/")
    async with httpx.AsyncClient(timeout=3.0) as client:
        for attempt in range(1, S.PLUGIN_REGISTER_RETRIES + 1):
            try:
                ok = (await client.get(f"{base}/ping")).status_code == 200 and \
                     (await client.get(f"{base}/open/pluginlist")).status_code == 200 and \
                     (await client.post(f"{base}/open/generalinfo", json=S.CONF_PLUGIN)).status_code == 200
                if ok:
                    return
            except httpx.HTTPError as error:
                logger.info("Service noch nicht bereit (%s/%s): %s", attempt, S.PLUGIN_REGISTER_RETRIES, error)
            await asyncio.sleep(S.PLUGIN_REGISTER_DELAY_SECONDS)
    raise RuntimeError("Service wurde vor der Registrierung nicht rechtzeitig erreichbar")


async def register_plugin_in_setup() -> None:
    if not S.PLUGIN_REGISTER_ON_READY or not S.LETTO_SETUP_URI:
        logger.info("Registrierung am Setup-Service übersprungen")
        return
    await _wait_until_ready()
    url = f"{S.LETTO_SETUP_URI}{S.SETUP_ENDPOINT_REGISTER}"
    auth = httpx.BasicAuth(S.LETTO_SETUP_USER, S.LETTO_SETUP_PASSWORD)
    payload = _payload(_system_info())
    async with httpx.AsyncClient(timeout=10.0, auth=auth) as client:
        for attempt in range(1, S.PLUGIN_REGISTER_RETRIES + 1):
            try:
                response = await client.post(url, json=payload)
                if 200 <= response.status_code < 300:
                    logger.info("Plugin am Setup registriert: %s", url)
                    return
                logger.warning("Registrierung fehlgeschlagen (%s/%s): HTTP %s", attempt,
                               S.PLUGIN_REGISTER_RETRIES, response.status_code)
            except httpx.HTTPError as error:
                logger.warning("Fehler bei Registrierung (%s/%s): %s", attempt, S.PLUGIN_REGISTER_RETRIES, error)
            await asyncio.sleep(S.PLUGIN_REGISTER_DELAY_SECONDS)
    raise RuntimeError("Plugin konnte nicht am Setup registriert werden")
