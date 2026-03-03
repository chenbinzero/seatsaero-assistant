"""Claude tool definitions and execution for Seats.aero API."""

import json
from typing import Any

from .client import SeatsAeroClient

# ── Tool Definitions (JSON schema for Claude) ───────────────────────

TOOLS = [
    {
        "name": "search_award_flights",
        "description": (
            "Search for cached award flight availability between airports. "
            "Returns dates with available award seats, mileage costs, and cabin classes. "
            "Use this as the primary search tool — it's fast and covers all mileage programs. "
            "Cabin codes: Y=economy, W=premium economy, J=business, F=first."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "origin": {
                    "type": "string",
                    "description": "Origin airport code(s), comma-separated. E.g. 'SFO' or 'SFO,LAX'.",
                },
                "destination": {
                    "type": "string",
                    "description": "Destination airport code(s), comma-separated. E.g. 'NRT' or 'NRT,HND'.",
                },
                "start_date": {
                    "type": "string",
                    "description": "Start of date range in YYYY-MM-DD format.",
                },
                "end_date": {
                    "type": "string",
                    "description": "End of date range in YYYY-MM-DD format.",
                },
                "cabin": {
                    "type": "string",
                    "enum": ["economy", "premium", "business", "first"],
                    "description": "Filter by cabin class.",
                },
                "sources": {
                    "type": "string",
                    "description": "Mileage programs to search, comma-separated. E.g. 'aeroplan,lifemiles'.",
                },
                "carriers": {
                    "type": "string",
                    "description": "Filter by operating carriers, comma-separated. E.g. 'NH,JL'.",
                },
                "only_direct": {
                    "type": "boolean",
                    "description": "Only return direct flights.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Max results to return (default 20, max 50).",
                },
            },
            "required": ["origin", "destination"],
        },
    },
    {
        "name": "get_bulk_availability",
        "description": (
            "Get bulk award availability for a specific mileage program. "
            "Useful for browsing what's available across all routes for a program "
            "like Aeroplan, United, Delta, etc. Can filter by cabin, date range, and region."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": (
                        "Mileage program name. Common values: aeroplan, american, alaska, "
                        "delta, united, lifemiles, virginatlantic, qantas, eurobonus, "
                        "aerlingus, copaconnectmiles, emirates, etihad, flyingblue, smiles, "
                        "velocity, asiamiles, krisflyer, trueblue, turkish, avianca, "
                        "aadvantage, connectmiles."
                    ),
                },
                "cabin": {
                    "type": "string",
                    "enum": ["economy", "premium", "business", "first"],
                    "description": "Filter by cabin class.",
                },
                "start_date": {
                    "type": "string",
                    "description": "Start of date range (YYYY-MM-DD).",
                },
                "end_date": {
                    "type": "string",
                    "description": "End of date range (YYYY-MM-DD).",
                },
                "origin_region": {
                    "type": "string",
                    "enum": [
                        "North America", "South America", "Africa",
                        "Asia", "Europe", "Oceania",
                    ],
                    "description": "Filter by origin region.",
                },
                "destination_region": {
                    "type": "string",
                    "enum": [
                        "North America", "South America", "Africa",
                        "Asia", "Europe", "Oceania",
                    ],
                    "description": "Filter by destination region.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Max results to return (default 20, max 50).",
                },
            },
            "required": ["source"],
        },
    },
    {
        "name": "get_trip_details",
        "description": (
            "Get detailed trip/segment information for a specific availability result. "
            "Shows flight numbers, aircraft types, departure/arrival times, layovers, "
            "and booking links. Use the availability ID from a previous search result."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "availability_id": {
                    "type": "string",
                    "description": "The ID of the availability result to get details for.",
                },
            },
            "required": ["availability_id"],
        },
    },
    {
        "name": "get_routes",
        "description": (
            "Get all routes tracked for a specific mileage program. "
            "Shows which airport pairs are monitored and their distances. "
            "Useful to check if a route is tracked before searching."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "Mileage program name (e.g. 'aeroplan', 'united').",
                },
            },
            "required": ["source"],
        },
    },
    {
        "name": "live_search",
        "description": (
            "Perform a real-time search for award availability on a specific date. "
            "Slower than cached search but returns the most current data. "
            "Requires a specific origin, destination, date, and mileage program."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "origin": {
                    "type": "string",
                    "description": "Origin airport code (e.g. 'SFO').",
                },
                "destination": {
                    "type": "string",
                    "description": "Destination airport code (e.g. 'NRT').",
                },
                "departure_date": {
                    "type": "string",
                    "description": "Departure date in YYYY-MM-DD format.",
                },
                "source": {
                    "type": "string",
                    "description": "Mileage program to search (e.g. 'aeroplan').",
                },
                "seat_count": {
                    "type": "integer",
                    "description": "Number of passengers (1-9, default 1).",
                },
            },
            "required": ["origin", "destination", "departure_date", "source"],
        },
    },
]


# ── Tool Execution ──────────────────────────────────────────────────

def _format_availability(data: dict) -> str:
    """Format availability response into a readable summary."""
    results = data.get("data", [])
    count = data.get("count", 0)
    has_more = data.get("hasMore", False)

    if not results:
        return "No award availability found for this search."

    lines = [f"Found {count} result(s){' (more available)' if has_more else ''}:\n"]

    for r in results:
        route = r.get("Route", {})
        origin = route.get("OriginAirport", "???")
        dest = route.get("DestinationAirport", "???")
        date = r.get("Date", "???")
        source = r.get("Source", "")

        cabins = []
        for code, label in [("Y", "Economy"), ("W", "Premium"), ("J", "Business"), ("F", "First")]:
            if r.get(f"{code}Available"):
                cost = r.get(f"{code}MileageCost", "?")
                seats = r.get(f"{code}RemainingSeats", 0)
                direct = " (direct)" if r.get(f"{code}Direct") else ""
                airlines = r.get(f"{code}Airlines", "")
                airline_str = f" on {airlines}" if airlines else ""
                cabins.append(f"  {label}: {cost} miles, {seats} seat(s){airline_str}{direct}")

        if cabins:
            lines.append(f"{'─'*50}")
            lines.append(f"{origin} → {dest} | {date} | via {source}")
            lines.append(f"  ID: {r.get('ID', 'N/A')}")
            lines.extend(cabins)

    return "\n".join(lines)


def _format_trips(data: dict) -> str:
    """Format trip details into a readable summary."""
    trips = data.get("data", [])
    booking_links = data.get("booking_links", [])

    if not trips:
        return "No trip details found."

    lines = []
    for t in trips:
        cabin = t.get("Cabin", "?")
        cost = t.get("MileageCost", "?")
        taxes = t.get("TotalTaxes", 0)
        duration = t.get("TotalDuration", 0)
        stops = t.get("Stops", 0)
        seats = t.get("RemainingSeats", 0)
        carriers = t.get("Carriers", "")

        hours, mins = divmod(duration, 60)
        lines.append(f"{'─'*50}")
        lines.append(
            f"{cabin.title()} | {cost} miles + ${taxes/100:.0f} tax | "
            f"{hours}h{mins}m | {stops} stop(s) | {seats} seat(s) | {carriers}"
        )

        for seg in t.get("AvailabilitySegments", []):
            flight = seg.get("FlightNumber", "?")
            orig = seg.get("OriginAirport", "?")
            dest_seg = seg.get("DestinationAirport", "?")
            departs = seg.get("DepartsAt", "?")
            arrives = seg.get("ArrivesAt", "?")
            aircraft = seg.get("AircraftCode", "?")
            lines.append(f"  {flight}: {orig} → {dest_seg} | {departs} → {arrives} | {aircraft}")

    if booking_links:
        lines.append(f"\n{'─'*50}")
        lines.append("Booking links:")
        for link in booking_links:
            label = link.get("label", "Book")
            url = link.get("link", "")
            primary = " ★" if link.get("primary") else ""
            lines.append(f"  {label}{primary}: {url}")

    return "\n".join(lines)


def _format_routes(routes: list) -> str:
    """Format routes list into a readable summary."""
    if not routes:
        return "No routes found for this program."

    # Summarize rather than dump all routes
    total = len(routes)
    origins = sorted(set(r.get("OriginAirport", "?") for r in routes))
    destinations = sorted(set(r.get("DestinationAirport", "?") for r in routes))

    lines = [
        f"Total routes tracked: {total}",
        f"Origin airports ({len(origins)}): {', '.join(origins[:30])}{'...' if len(origins) > 30 else ''}",
        f"Destination airports ({len(destinations)}): {', '.join(destinations[:30])}{'...' if len(destinations) > 30 else ''}",
    ]

    # Show a sample of routes
    lines.append(f"\nSample routes (first 10):")
    for r in routes[:10]:
        orig = r.get("OriginAirport", "?")
        dest = r.get("DestinationAirport", "?")
        dist = r.get("Distance", 0)
        days = r.get("NumDaysOut", 0)
        lines.append(f"  {orig} → {dest} ({dist} mi, {days} days out)")

    return "\n".join(lines)


def _format_live(data: dict) -> str:
    """Format live search results."""
    results = data.get("results", [])
    if not results:
        return "No live results found."

    lines = [f"Found {len(results)} live result(s):\n"]
    for r in results:
        flight = r.get("FlightNumbers", "?")
        cabin = r.get("Cabin", "?")
        cost = r.get("MileageCost", "?")
        taxes = r.get("TotalTaxes", 0)
        currency = r.get("TaxesCurrency", "USD")
        stops = r.get("Stops", 0)
        seats = r.get("RemainingSeats", 0)
        departs = r.get("DepartsAt", "?")
        arrives = r.get("ArrivesAt", "?")

        lines.append(f"{'─'*50}")
        lines.append(
            f"{flight} | {cabin} | {cost} miles + {taxes} {currency} tax | "
            f"{stops} stop(s) | {seats} seat(s)"
        )
        lines.append(f"  Depart: {departs}  Arrive: {arrives}")

    return "\n".join(lines)


def execute_tool(
    tool_name: str,
    tool_input: dict[str, Any],
    client: SeatsAeroClient,
) -> str:
    """Execute a tool call and return the formatted result string."""
    try:
        match tool_name:
            case "search_award_flights":
                data = client.search(
                    origin=tool_input["origin"],
                    destination=tool_input["destination"],
                    start_date=tool_input.get("start_date"),
                    end_date=tool_input.get("end_date"),
                    cabin=tool_input.get("cabin"),
                    sources=tool_input.get("sources"),
                    carriers=tool_input.get("carriers"),
                    only_direct=tool_input.get("only_direct", False),
                    take=min(tool_input.get("max_results", 20), 50),
                )
                return _format_availability(data)

            case "get_bulk_availability":
                data = client.availability(
                    source=tool_input["source"],
                    cabin=tool_input.get("cabin"),
                    start_date=tool_input.get("start_date"),
                    end_date=tool_input.get("end_date"),
                    origin_region=tool_input.get("origin_region"),
                    destination_region=tool_input.get("destination_region"),
                    take=min(tool_input.get("max_results", 20), 50),
                )
                return _format_availability(data)

            case "get_trip_details":
                data = client.trips(tool_input["availability_id"])
                return _format_trips(data)

            case "get_routes":
                data = client.routes(tool_input["source"])
                return _format_routes(data)

            case "live_search":
                data = client.live_search(
                    origin=tool_input["origin"],
                    destination=tool_input["destination"],
                    departure_date=tool_input["departure_date"],
                    source=tool_input["source"],
                    seat_count=tool_input.get("seat_count", 1),
                )
                return _format_live(data)

            case _:
                return f"Unknown tool: {tool_name}"

    except Exception as e:
        return f"Error calling {tool_name}: {e}"
