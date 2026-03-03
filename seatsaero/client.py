"""Seats.aero Partner API client."""

import httpx
from typing import Any

BASE_URL = "https://seats.aero/partnerapi"


class SeatsAeroClient:
    """Thin wrapper around the Seats.aero Partner API."""

    def __init__(self, api_key: str):
        self._client = httpx.Client(
            base_url=BASE_URL,
            headers={"Partner-Authorization": api_key},
            timeout=30.0,
        )

    # ── Cached Search ────────────────────────────────────────────────
    def search(
        self,
        origin: str,
        destination: str,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        cabin: str | None = None,
        sources: str | None = None,
        carriers: str | None = None,
        only_direct: bool = False,
        take: int = 20,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "origin_airport": origin,
            "destination_airport": destination,
            "take": take,
        }
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        if cabin:
            params["cabins"] = cabin
        if sources:
            params["sources"] = sources
        if carriers:
            params["carriers"] = carriers
        if only_direct:
            params["only_direct_flights"] = True
        resp = self._client.get("/search", params=params)
        resp.raise_for_status()
        return resp.json()

    # ── Bulk Availability ────────────────────────────────────────────
    def availability(
        self,
        source: str,
        *,
        cabin: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        origin_region: str | None = None,
        destination_region: str | None = None,
        take: int = 20,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"source": source, "take": take}
        if cabin:
            params["cabin"] = cabin
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        if origin_region:
            params["origin_region"] = origin_region
        if destination_region:
            params["destination_region"] = destination_region
        resp = self._client.get("/availability", params=params)
        resp.raise_for_status()
        return resp.json()

    # ── Trip Details ─────────────────────────────────────────────────
    def trips(self, availability_id: str) -> dict[str, Any]:
        resp = self._client.get(f"/trips/{availability_id}")
        resp.raise_for_status()
        return resp.json()

    # ── Routes ───────────────────────────────────────────────────────
    def routes(self, source: str) -> list[dict[str, Any]]:
        resp = self._client.get("/routes", params={"source": source})
        resp.raise_for_status()
        return resp.json()

    # ── Live Search ──────────────────────────────────────────────────
    def live_search(
        self,
        origin: str,
        destination: str,
        departure_date: str,
        source: str,
        *,
        seat_count: int = 1,
    ) -> dict[str, Any]:
        body = {
            "origin_airport": origin,
            "destination_airport": destination,
            "departure_date": departure_date,
            "source": source,
            "seat_count": seat_count,
        }
        resp = self._client.post("/live", json=body)
        resp.raise_for_status()
        return resp.json()

    def close(self):
        self._client.close()
