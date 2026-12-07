# ratelimit.py - Limita intentos repetidos (fuerza bruta contra el login, spam de registros)
#
# Es un contador en memoria con ventana deslizante: guarda cuando ocurrio cada evento y
# descarta los viejos. Sirve para UNA instancia de la app (Render free corre una sola).
# Si algun dia hay varias instancias, el contador tendria que vivir en Redis.

import math
import time
from collections import deque
from threading import Lock

from fastapi import HTTPException, Request, status

from server.config import settings

MAX_KEYS = 10_000  # tope de claves guardadas, para que la memoria no crezca sin limite


class RateLimiter:
    def __init__(self, max_events: int, window_seconds: int):
        self.max_events = max_events
        self.window = window_seconds
        self._events: dict[str, deque] = {}
        self._lock = Lock()

    def _recent(self, key: str, now: float) -> deque:
        queue = self._events.get(key)
        if queue is None:
            return deque()
        while queue and now - queue[0] >= self.window:
            queue.popleft()
        return queue

    def retry_after(self, key: str) -> int:
        """Segundos que faltan para poder reintentar; 0 si todavia no llego al limite."""
        now = time.monotonic()
        with self._lock:
            queue = self._recent(key, now)
            if len(queue) < self.max_events:
                return 0
            return max(1, math.ceil(self.window - (now - queue[0])))

    def add(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._events) >= MAX_KEYS:
                self._events = {k: q for k, q in self._events.items() if self._recent(k, now)}
            self._events.setdefault(key, deque()).append(now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


# Intentos de login FALLIDOS en 15 minutos:
#   - 20 desde una misma IP (cualquier cuenta)  -> frena a quien prueba muchas cuentas
#   - 5 desde una IP contra una misma cuenta    -> frena adivinar una contrasena
# El segundo se mide por el par IP+cuenta (no solo por cuenta) para que un atacante
# no pueda dejar afuera a otra persona gastando intentos contra su usuario.
login_by_ip = RateLimiter(max_events=20, window_seconds=15 * 60)
login_by_pair = RateLimiter(max_events=5, window_seconds=15 * 60)
# Registros (exitosos o no): 10 por hora desde una misma IP
register_by_ip = RateLimiter(max_events=10, window_seconds=60 * 60)


def reset_all() -> None:
    for limiter in (login_by_ip, login_by_pair, register_by_ip):
        limiter.reset()


def client_ip(request: Request) -> str:
    """IP del cliente.

    1. Si CLIENT_IP_HEADER esta configurada (True-Client-IP en Render), se usa esa cabecera:
       la fija el proxy de la plataforma, no el cliente.
    2. Si no, y hay X-Forwarded-For, el ultimo valor (el que agrego el proxy mas cercano;
       los anteriores los puede inventar quien llama).
    3. Si no, la IP de la conexion."""
    if settings.CLIENT_IP_HEADER:
        configured = request.headers.get(settings.CLIENT_IP_HEADER)
        if configured:
            return configured.split(",")[0].strip()
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "desconocida"


def is_local(request: Request) -> bool:
    """Conexion directa desde la misma maquina (desarrollo, tests E2E): sin limites."""
    if request.headers.get("x-forwarded-for"):
        return False
    if settings.CLIENT_IP_HEADER and request.headers.get(settings.CLIENT_IP_HEADER):
        return False
    return bool(request.client) and request.client.host in ("127.0.0.1", "::1", "localhost")


def raise_if_limited(*checks: tuple[RateLimiter, str]) -> None:
    espera = max((limiter.retry_after(key) for limiter, key in checks), default=0)
    if espera:
        minutos = math.ceil(espera / 60)
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Demasiados intentos. Probá de nuevo en {minutos} min.",
            headers={"Retry-After": str(espera)},
        )
