import httpx

class ApiConnectorError(RuntimeError):
    pass

class JsonApi:
    def __init__(self, base_url: str, headers: dict[str, str], auth: httpx.Auth | None = None):
        self.client = httpx.AsyncClient(base_url=base_url.rstrip("/") + "/", headers=headers,
                                        auth=auth, timeout=httpx.Timeout(30.0))

    async def get(self, path: str, params: dict | None = None) -> dict:
        response = await self.client.get(path.lstrip("/"), params=params)
        if response.status_code == 429 or response.status_code >= 500:
            raise ApiConnectorError(f"Transient upstream error: HTTP {response.status_code}")
        response.raise_for_status()
        return response.json()

    async def close(self):
        await self.client.aclose()
