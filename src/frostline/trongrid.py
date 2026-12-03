"""A small TronGrid client with the quota guard of plan 7.2.

At most one call a second on average, retries with backoff on refusals and
network errors, and the member's own key from .env when there is one.
"""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from typing import Any

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

BASE_URL = "https://api.trongrid.io"


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return False


class TronGrid:
    def __init__(self, api_key: str | None = None, min_interval: float = 1.05, timeout: float = 40):
        key = api_key if api_key is not None else os.environ.get("TRONGRID_API_KEY", "")
        headers = {"Accept": "application/json", "User-Agent": "frostline/0.1"}
        if key:
            headers["TRON-PRO-API-KEY"] = key
        self.has_key = bool(key)
        self.min_interval = min_interval
        self.calls = 0
        self._last = 0.0
        self._http = httpx.Client(base_url=BASE_URL, headers=headers, timeout=timeout)

    def _pace(self) -> None:
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    @retry(
        retry=retry_if_exception(_retryable),
        wait=wait_exponential(multiplier=2, min=2, max=60),
        stop=stop_after_attempt(7),
        reraise=True,
    )
    def _request(self, method: str, url: str, **kwargs: Any) -> Any:
        self._pace()
        self.calls += 1
        response = self._http.request(method, url, **kwargs)
        response.raise_for_status()
        return response.json()

    def events(
        self,
        contract: str,
        event_name: str | None,
        min_ts: int = 0,
        max_ts: int | None = None,
        max_pages: int | None = None,
    ) -> Iterator[dict]:
        """All confirmed events of one kind (every kind when event_name is None), oldest first,
        following TronGrid's pages, at most max_pages of them when given."""
        params: dict[str, Any] | None = {
            "limit": 200,
            "order_by": "block_timestamp,asc",
            "only_confirmed": "true",
            "min_block_timestamp": min_ts,
        }
        if event_name is not None:
            params["event_name"] = event_name
        if max_ts is not None:
            params["max_block_timestamp"] = max_ts
        url: str | None = f"/v1/contracts/{contract}/events"
        pages = 0
        while url and (max_pages is None or pages < max_pages):
            page = self._request("GET", url, params=params)
            pages += 1
            yield from page.get("data", [])
            url = ((page.get("meta") or {}).get("links") or {}).get("next")
            params = None

    def account_trc20_pages(
        self, address: str, contract: str, min_ts: int, max_ts: int
    ) -> Iterator[tuple[list[dict], bool]]:
        """One account's TRC-20 records of one contract between min_ts and max_ts (milliseconds),
        newest first, one page of up to 200 at a time, with whether another page follows
        (GET /v1/accounts/{address}/transactions/trc20, developers.tron.network). A page is
        fetched only when the caller asks for it, so the caller can stop before a call it has no
        quota for. Records can be Transfer or Approval, and carry no log index."""
        url: str | None = f"/v1/accounts/{address}/transactions/trc20"
        params: dict[str, Any] | None = {
            "only_confirmed": "true",
            "limit": 200,
            "order_by": "block_timestamp,desc",
            "min_timestamp": min_ts,
            "max_timestamp": max_ts,
            "contract_address": contract,
        }
        while url:
            page = self._request("GET", url, params=params)
            url = ((page.get("meta") or {}).get("links") or {}).get("next")
            params = None
            yield page.get("data", []), url is not None

    def transaction_events(self, txid: str) -> list[dict]:
        """Every event of one transaction, following pages (the P3 spot check, plan 2.8)."""
        url: str | None = f"/v1/transactions/{txid}/events"
        params: dict[str, Any] | None = {"limit": 200}
        found: list[dict] = []
        while url:
            page = self._request("GET", url, params=params)
            found.extend(page.get("data", []))
            url = ((page.get("meta") or {}).get("links") or {}).get("next")
            params = None
        return found

    def transaction(self, txid: str) -> dict:
        return self._request(
            "POST", "/wallet/gettransactionbyid", json={"value": txid, "visible": True}
        )
