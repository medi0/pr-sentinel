import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.github import GitHub
from app.pipeline import publish, quiet

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption()).decode()


def client(*responses):
    queue = [httpx.Response(201, json={"token": "t"}), *responses]
    return GitHub("1", KEY, 2, httpx.MockTransport(lambda request: queue.pop(0)))


def test_short_rate_limit_is_retried(monkeypatch):
    waits = []
    monkeypatch.setattr("time.sleep", waits.append)
    gh = client(httpx.Response(429, headers={"retry-after": "2"}), httpx.Response(200, json=[]))
    assert gh.files("me/demo", 1) == [] and waits == [2]


@pytest.mark.parametrize("response", [
    httpx.Response(429, headers={"retry-after": "3600"}),
    httpx.Response(403),
    httpx.Response(500),
])
def test_errors_are_raised(response):
    with pytest.raises(httpx.HTTPStatusError):
        client(response).files("me/demo", 1)


@pytest.mark.parametrize(("author", "expected"), [("Bot", True), ("User", False)])
def test_only_bot_markers_count(author, expected):
    review = {"body": "marker", "user": {"type": author}}
    assert client(httpx.Response(200, json=[review])).reviewed("me/demo", 1, "marker") is expected


def test_rejected_inline_comments_fall_back_to_summary():
    ok = httpx.Response(200, json=[])
    gh = client(ok, httpx.Response(422), httpx.Response(200, json={}))
    publish(gh, "me/demo", 1, "abc", "body", [{"path": "a.py", "line": 1, "body": "x"}])


def test_mentions_are_neutralized():
    assert "@team" not in quiet("ping @team")
