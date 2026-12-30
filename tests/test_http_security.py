import pytest

from app.connectors.http import ApiConnectorError, JsonApi


def test_json_api_accepts_same_origin_pagination_url():
    api = JsonApi("https://tenant.example.com", {"Authorization": "Bearer test"})
    try:
        assert api._safe_path("https://tenant.example.com/api/next?page=2") == "api/next?page=2"
    finally:
        # The client is not used by this synchronous unit test.
        import asyncio

        asyncio.run(api.close())


@pytest.mark.parametrize(
    "url",
    [
        "https://attacker.example/steal",
        "http://tenant.example.com/api/next",
        "//attacker.example/steal",
        "https://user:pass@tenant.example.com/api/next",
    ],
)
def test_json_api_rejects_untrusted_pagination_urls(url):
    api = JsonApi("https://tenant.example.com", {"Authorization": "Bearer test"})
    try:
        with pytest.raises(ApiConnectorError):
            api._safe_path(url)
    finally:
        import asyncio

        asyncio.run(api.close())


def test_json_api_accepts_relative_paths():
    api = JsonApi("https://tenant.example.com", {})
    try:
        assert api._safe_path("/users") == "users"
    finally:
        import asyncio

        asyncio.run(api.close())
