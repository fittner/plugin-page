"""Verschlüsselte Tickets: der Browser bekommt die Lösungen nie, kann aber Antworten prüfen lassen.

Ein Ticket enthält die vollständige Konfiguration samt Datensatz-Variablen und ist mit dem Server-Schlüssel
verschlüsselt (Fernet = AES + HMAC). Ohne Schlüssel kann es weder gelesen noch verändert werden.
"""

import base64
import hashlib
import json
import logging
import os
import secrets
import time
import zlib
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger("plugin-page.tickets")
TICKET_TTL_SECONDS = int(os.getenv("PLUGIN_TICKET_TTL", str(3 * 24 * 3600)))
MAX_TICKET_BYTES = 900_000


def _load_key() -> bytes:
    secret = os.getenv("PLUGIN_SECRET", "").strip()
    if secret:
        return base64.urlsafe_b64encode(hashlib.sha256(secret.encode("utf-8")).digest())
    data_dir = Path(os.getenv("PLUGIN_DATA_DIR", "/opt/letto/images/pluginpage"))
    key_file = data_dir / "secret.key"
    try:
        if key_file.exists():
            return key_file.read_bytes().strip()
        data_dir.mkdir(parents=True, exist_ok=True)
        key = Fernet.generate_key()
        key_file.write_bytes(key)
        return key
    except OSError as error:
        logger.warning("Schlüssel kann nicht gespeichert werden (%s): Tickets gelten nur bis zum Neustart. "
                       "PLUGIN_SECRET oder PLUGIN_DATA_DIR setzen!", error)
        return Fernet.generate_key()


_fernet = Fernet(_load_key())


class TicketError(ValueError):
    pass


def make_ticket(payload: dict[str, Any]) -> str:
    payload = dict(payload, n=secrets.token_hex(8))
    raw = zlib.compress(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"), 6)
    token = _fernet.encrypt(raw).decode("ascii")
    if len(token) > MAX_TICKET_BYTES:
        raise TicketError("Konfiguration zu groß für ein Ticket")
    return token


def read_ticket(token: str) -> dict[str, Any]:
    if not token or len(token) > MAX_TICKET_BYTES:
        raise TicketError("Ticket fehlt")
    try:
        raw = _fernet.decrypt(token.encode("ascii"), ttl=TICKET_TTL_SECONDS)
        return json.loads(zlib.decompress(raw, 0, 4_000_000).decode("utf-8"))
    except (InvalidToken, zlib.error, ValueError, UnicodeError) as error:
        raise TicketError("Ticket ungültig oder abgelaufen - Seite neu laden") from error


class RateLimiter:
    """Begrenzt Prüf-Anfragen je Client und Aufgabe (Schutz gegen automatisches Durchprobieren)."""

    def __init__(self, per_minute: int = 30, max_attempts_memory: int = 20000):
        self.per_minute = per_minute
        self.hits: dict[str, deque] = defaultdict(deque)
        self.attempts: dict[str, int] = {}
        self.max_memory = max_attempts_memory

    def allow(self, key: str) -> bool:
        now, window = time.monotonic(), self.hits[key]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self.per_minute:
            return False
        window.append(now)
        if len(self.hits) > self.max_memory:
            for stale in [k for k, w in self.hits.items() if not w or now - w[-1] > 60]:
                del self.hits[stale]
        return True

    def count_attempt(self, ticket_nonce: str) -> int:
        if len(self.attempts) > self.max_memory:
            self.attempts.clear()
        self.attempts[ticket_nonce] = self.attempts.get(ticket_nonce, 0) + 1
        return self.attempts[ticket_nonce]
