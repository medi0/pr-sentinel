import time
from urllib.parse import quote

import httpx
import jwt


def retry_delay(r: httpx.Response) -> float | None:
    """Seconds to wait if GitHub rate limited the request, otherwise None."""
    if r.status_code not in (403, 429):
        return None
    if "retry-after" in r.headers:
        return float(r.headers["retry-after"])
    if r.headers.get("x-ratelimit-remaining") == "0":
        return max(float(r.headers.get("x-ratelimit-reset", 0)) - time.time(), 1)
    if r.status_code == 429 or "secondary rate limit" in r.text.lower():
        return 60
    return None


class GitHub:
    def __init__(self, app_id: str, private_key: str, installation: int,
                 transport: httpx.BaseTransport | None = None):
        now = int(time.time())
        token = jwt.encode({"iat": now - 60, "exp": now + 540, "iss": app_id},
                           private_key, algorithm="RS256")
        self.http = httpx.Client(base_url="https://api.github.com", timeout=30, transport=transport,
                                 headers={"Accept": "application/vnd.github+json"})
        auth = self._send("POST", f"/app/installations/{installation}/access_tokens",
                          headers={"Authorization": f"Bearer {token}"})
        self.http.headers["Authorization"] = f"Bearer {auth.json()['token']}"

    def _send(self, method: str, url: str, **kwargs) -> httpx.Response:
        r = self.http.request(method, url, **kwargs)
        delay = retry_delay(r)
        if delay is not None and delay <= 60:  # longer waits are left to the job queue
            time.sleep(delay)
            r = self.http.request(method, url, **kwargs)
        r.raise_for_status()
        return r

    def reviewed(self, repo: str, pr: int, marker: str) -> bool:
        url, params = f"/repos/{repo}/pulls/{pr}/reviews", {"per_page": 100}
        while url:
            r = self._send("GET", url, params=params)
            if any(x["user"]["type"] == "Bot" and marker in (x["body"] or "")
                   for x in r.json() if x["user"]):
                return True
            url, params = r.links.get("next", {}).get("url"), None
        return False

    def files(self, repo: str, pr: int) -> list[dict]:
        items: list[dict] = []
        for page in range(1, 4):  # cap: 300 files
            r = self._send("GET", f"/repos/{repo}/pulls/{pr}/files",
                           params={"per_page": 100, "page": page})
            items += r.json()
            if len(r.json()) < 100:
                break
        return items

    def content(self, repo: str, path: str, sha: str) -> str:
        r = self._send("GET", f"/repos/{repo}/contents/{quote(path)}", params={"ref": sha},
                       headers={"Accept": "application/vnd.github.raw+json"})
        return r.text

    def review(self, repo: str, pr: int, sha: str, body: str, comments: list[dict]) -> None:
        self._send("POST", f"/repos/{repo}/pulls/{pr}/reviews", json={
            "commit_id": sha, "event": "COMMENT", "body": body, "comments": comments})
