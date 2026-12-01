from functools import partial

import httpx
import pytest


@pytest.mark.parametrize(
    ("host", "expected_url"),
    [
        ("127.0.0.1:1920", "http://127.0.0.1:1920"),
        ("http://127.0.0.1:1920", "http://127.0.0.1:1920"),
        ("https://example.com", "https://example.com"),
        ("192.168.1.100:8080", "http://192.168.1.100:8080"),
        ("localhost", "http://localhost"),
        ("https://secure.example.com:443", "https://secure.example.com:443"),
        ("http://localhost:8080", "http://localhost:8080"),
        ("https://api.example.com", "https://api.example.com"),
        ("192.168.0.1", "http://192.168.0.1"),
    ],
)
def test_client_normalizes_url(host: str, expected_url: str):
    from nonebot_plugin_peek.service import PeekAPIClient

    assert PeekAPIClient(host=host).base_url == expected_url


def test_client_uses_configured_options():
    from nonebot_plugin_peek.service import PeekAPIClient

    client = PeekAPIClient(
        host="192.168.1.100:1920", key="test_key", timeout=30.0, retries=3
    )
    assert client.base_url == "http://192.168.1.100:1920"
    assert client.key == "test_key"
    assert client.timeout == 30.0
    assert client.retries == 3


def test_client_defaults():
    from nonebot_plugin_peek.service import PeekAPIClient

    client = PeekAPIClient(host="localhost:1920")
    assert client.key is None
    assert client.timeout == 15.0
    assert client.retries == 1


@pytest.mark.parametrize(
    ("status_code", "retries", "expected_attempts", "expected_status"),
    [
        (200, 3, 1, "OK"),
        (401, 3, 1, "UNAUTHORIZED"),
        (403, 3, 1, "FORBIDDEN"),
        (500, 0, 1, "ERROR"),
        (500, 1, 2, "ERROR"),
        (500, 3, 4, "ERROR"),
    ],
)
async def test_recording_response_and_retries(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
    retries: int,
    expected_attempts: int,
    expected_status: str,
):
    from nonebot_plugin_peek.service import PeekAPIClient, StatusCode

    requests: list[httpx.Request] = []
    body = b"response body"

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status_code, content=body)

    transport = httpx.MockTransport(handle_request)
    monkeypatch.setattr(
        httpx, "AsyncClient", partial(httpx.AsyncClient, transport=transport)
    )

    response = await PeekAPIClient(
        host="localhost:1920", retries=retries
    ).get_recording()

    assert len(requests) == expected_attempts
    assert all(
        str(request.url) == "http://localhost:1920/record" for request in requests
    )
    assert response.status is StatusCode[expected_status]
    assert response.status == status_code
    assert response.content == (None if status_code == 500 else body)
