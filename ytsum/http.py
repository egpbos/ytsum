"""Shared HTTP helper: POST JSON, read JSON."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

USER_AGENT = "yt-summarize/0.1"


class BackendError(RuntimeError):
    """The model server failed or returned something unusable."""


class QuotaExceeded(BackendError):
    def __init__(self, retry_after: float):
        self.retry_after = retry_after
        super().__init__(f"quota exceeded, retry in {retry_after:.0f}s")


def post_json(url: str, payload: dict, timeout: float = 60.0, headers: dict | None = None) -> dict:
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST")
    request.add_header("Content-Type", "application/json")
    request.add_header("User-Agent", USER_AGENT)
    for name, value in (headers or {}).items():
        request.add_header(name, value)

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        if exc.code == 429:
            import re

            match = re.search(r"retry in ([\d.]+)s", body)
            raise QuotaExceeded(float(match.group(1)) if match else 60.0) from exc
        raise BackendError(f"{url} failed ({exc.code}): {body[:300]}") from exc
    except urllib.error.URLError as exc:
        raise BackendError(f"Could not reach {url}: {exc.reason}") from exc
