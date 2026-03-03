"""MCP server exposing Seats.aero tools for use in Claude Code."""

import os

from mcp.server.fastmcp import FastMCP

from .client import SeatsAeroClient
from .tools import (
    _format_availability,
    _format_live,
    _format_routes,
    _format_trips,
)

mcp = FastMCP(
    "seats-aero",
    instructions=(
        "Award flight search tools powered by Seats.aero. "
        "Use these to find airline award availability using miles/points. "
        "Cabin codes: Y=economy, W=premium economy, J=business, F=first. "
        "Always use 3-letter IATA airport codes (SFO, NRT, LHR, etc.). "
        "Prefer search_award_flights (cached, fast) over live_search (slow, real-time). "
        "Use get_trip_details to drill into a specific result's flights and booking links."
    ),
)

_client: SeatsAeroClient | None = None


def _get_client() -> SeatsAeroClient:
    global _client
    if _client is None:
        api_key = os.environ.get("SEATSAERO_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "SEATSAERO_API_KEY environment variable is not set. "
                "Get your API key from https://seats.aero settings page."
            )
        _client = SeatsAeroClient(api_key)
    return _client


@mcp.tool()
def search_award_flights(
    origin: str,
    destination: str,
    start_date: str = "",
    end_date: str = "",
    cabin: str = "",
    sources: str = "",
    carriers: str = "",
    only_direct: bool = False,
    max_results: int = 20,
) -> str:
    """Search cached award flight availability between airports.

    This is the primary search tool — fast and covers all mileage programs.
    Returns dates with available award seats, mileage costs per cabin class.

    Args:
        origin: Origin airport code(s), comma-separated. E.g. 'SFO' or 'SFO,LAX'.
        destination: Destination airport code(s), comma-separated. E.g. 'NRT' or 'NRT,HND'.
        start_date: Start of date range (YYYY-MM-DD). Optional.
        end_date: End of date range (YYYY-MM-DD). Optional.
        cabin: Filter by cabin: economy, premium, business, or first. Optional.
        sources: Mileage programs, comma-separated (e.g. 'aeroplan,lifemiles'). Optional.
        carriers: Operating carriers, comma-separated (e.g. 'NH,JL'). Optional.
        only_direct: Only return direct/nonstop flights.
        max_results: Max results (default 20, max 50).
    """
    data = _get_client().search(
        origin=origin,
        destination=destination,
        start_date=start_date or None,
        end_date=end_date or None,
        cabin=cabin or None,
        sources=sources or None,
        carriers=carriers or None,
        only_direct=only_direct,
        take=min(max_results, 50),
    )
    return _format_availability(data)


@mcp.tool()
def get_bulk_availability(
    source: str,
    cabin: str = "",
    start_date: str = "",
    end_date: str = "",
    origin_region: str = "",
    destination_region: str = "",
    max_results: int = 20,
) -> str:
    """Get bulk award availability for a mileage program across all routes.

    Useful for browsing what's available for a program like Aeroplan, United, etc.
    Can filter by cabin, date range, and region.

    Args:
        source: Mileage program (e.g. aeroplan, american, alaska, delta, united,
                lifemiles, virginatlantic, qantas, eurobonus, flyingblue, emirates,
                etihad, smiles, krisflyer, turkish, asiamiles).
        cabin: Filter by cabin: economy, premium, business, or first. Optional.
        start_date: Start of date range (YYYY-MM-DD). Optional.
        end_date: End of date range (YYYY-MM-DD). Optional.
        origin_region: Filter origin: North America, South America, Africa, Asia, Europe, Oceania.
        destination_region: Filter destination: same options as origin_region.
        max_results: Max results (default 20, max 50).
    """
    data = _get_client().availability(
        source=source,
        cabin=cabin or None,
        start_date=start_date or None,
        end_date=end_date or None,
        origin_region=origin_region or None,
        destination_region=destination_region or None,
        take=min(max_results, 50),
    )
    return _format_availability(data)


@mcp.tool()
def get_trip_details(availability_id: str) -> str:
    """Get detailed trip info for a specific availability result.

    Shows flight numbers, aircraft types, departure/arrival times, layovers,
    and booking links. Use the availability ID from a previous search result.

    Args:
        availability_id: The ID from a search result (e.g. from search_award_flights).
    """
    data = _get_client().trips(availability_id)
    return _format_trips(data)


@mcp.tool()
def get_routes(source: str) -> str:
    """Get all routes tracked for a mileage program.

    Shows which airport pairs are monitored and their distances.
    Useful to check if a route is tracked before searching.

    Args:
        source: Mileage program name (e.g. 'aeroplan', 'united', 'delta').
    """
    data = _get_client().routes(source)
    return _format_routes(data)


@mcp.tool()
def live_search(
    origin: str,
    destination: str,
    departure_date: str,
    source: str,
    seat_count: int = 1,
) -> str:
    """Real-time search for award availability on a specific date.

    Slower than cached search but returns the most current data.
    Use only when you need real-time results for a specific date and program.

    Args:
        origin: Origin airport code (e.g. 'SFO').
        destination: Destination airport code (e.g. 'NRT').
        departure_date: Departure date (YYYY-MM-DD).
        source: Mileage program to search (e.g. 'aeroplan', 'united').
        seat_count: Number of passengers (1-9, default 1).
    """
    data = _get_client().live_search(
        origin=origin,
        destination=destination,
        departure_date=departure_date,
        source=source,
        seat_count=seat_count,
    )
    return _format_live(data)
