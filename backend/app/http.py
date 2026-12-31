"""The HTTP clients of the services: kept open, so a new request does not wait for a handshake."""

import httpx

# httpx closes idle connections after 5 seconds, less than the time between two questions.
KEEP_ALIVE_SECONDS = 120


def new_http_client(timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        limits=httpx.Limits(keepalive_expiry=KEEP_ALIVE_SECONDS),
    )
