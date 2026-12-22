"""Small HTTP SDK for RAG/agent applications."""
from __future__ import annotations

from copy import deepcopy
from time import monotonic
from urllib.parse import quote

import httpx


class PromptRegistryClient:
    def __init__(self, base_url: str, token: str, ttl: float = 30,
                 max_stale: float = 300, timeout: float = 5.0,
                 http_client: httpx.Client | None = None, trust_env: bool = False):
        if ttl < 0 or max_stale < 0:
            raise ValueError("Cache lifetimes cannot be negative")
        self.ttl = ttl
        self.max_stale = max_stale
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"}
        self.cache = {}
        self._owns_client = http_client is None
        self.http = http_client or httpx.Client(timeout=timeout, trust_env=trust_env)

    def close(self):
        if self._owns_client:
            self.http.close()

    def get_prompt(self, name: str, *, alias: str | None = None,
                   version: int | None = None, refresh: bool = False) -> dict:
        if alias is not None and version is not None:
            raise ValueError("Select an alias or an explicit version, not both")
        if alias is None and version is None:
            alias = "production"
        key = (name, "versions" if version is not None else "aliases",
               str(version if version is not None else alias))
        cached = self.cache.get(key)
        current = monotonic()
        if cached and not refresh and current - cached[0] < self.ttl:
            return {**deepcopy(cached[1]), "cache_status": "fresh_cache"}
        path = "/v1/prompts/" + "/".join(quote(part, safe="") for part in key)
        try:
            response = self.http.get(self.base_url + path, headers=self.headers)
            response.raise_for_status()
            record = response.json()
            if record.get("status") != "approved":
                self.cache.pop(key, None)
                raise ValueError("Runtime client refuses unapproved prompts")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in (500, 502, 503, 504):
                # Never mask unauthorized access, absence, or other client errors.
                self.cache.pop(key, None)
                raise
            return self._fallback(cached, exc)
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            return self._fallback(cached, exc)
        self.cache[key] = (monotonic(), record)
        return {**deepcopy(record), "cache_status": "registry"}

    def _fallback(self, cached, exc):
        if (cached and self.max_stale > 0 and
                monotonic() - cached[0] <= self.ttl + self.max_stale):
            return {**deepcopy(cached[1]), "cache_status": "stale_fallback"}
        raise exc

    @staticmethod
    def render(record: dict, **variables: str) -> list[dict]:
        required = set(record["input_variables"])
        actual = set(variables)
        if required != actual:
            raise ValueError(f"Missing: {sorted(required - actual)}; "
                             f"unexpected: {sorted(actual - required)}")
        if any(not isinstance(value, str) for value in variables.values()):
            raise TypeError("Prompt variables must be strings")
        return [
            {"role": "system", "content": record["system_template"].format_map(variables)},
            {"role": "user", "content": record["user_template"].format_map(variables)},
        ]
