from urllib.parse import urlsplit

import httpx


class ApiConnectorError(RuntimeError):
    pass


class JsonApi:
    """Small JSON client that prevents pagination links from leaking credentials cross-origin."""

    def __init__(self, base_url: str, headers: dict[str, str], auth: httpx.Auth | None = None):
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Connector base URL must be an absolute HTTP(S) URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Connector base URL must not contain credentials, query or fragment")
        self._origin = (parsed.scheme.lower(), parsed.hostname.lower(), parsed.port)
        self.client = httpx.AsyncClient(
            base_url=base_url.rstrip("/") + "/",
            headers=headers,
            auth=auth,
            timeout=httpx.Timeout(30.0),
        )

    def _safe_path(self, path: str) -> str:
        """Return a same-origin request target; reject untrusted absolute next links."""
        parsed = urlsplit(path)
        if parsed.scheme or parsed.netloc:
            origin = (parsed.scheme.lower(), (parsed.hostname or "").lower(), parsed.port)
            if origin != self._origin or parsed.username or parsed.password:
                raise ApiConnectorError("Rejected cross-origin connector pagination URL")
            if parsed.fragment:
                raise ApiConnectorError("Connector pagination URL must not contain a fragment")
            return parsed.path.lstrip("/") + (f"?{parsed.query}" if parsed.query else "")
        if path.startswith("//"):
            raise ApiConnectorError("Protocol-relative connector URLs are not allowed")
        if parsed.fragment:
            raise ApiConnectorError("Connector request path must not contain a fragment")
        return path.lstrip("/")

    async def get(self, path: str, params: dict | None = None) -> dict:
        response = await self.client.get(self._safe_path(path), params=params)
        if response.status_code == 429 or response.status_code >= 500:
            raise ApiConnectorError(f"Transient upstream error: HTTP {response.status_code}")
        response.raise_for_status()
        return response.json()

    async def close(self):
        await self.client.aclose()
