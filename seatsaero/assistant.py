"""Claude-powered conversational assistant for award flight search."""

import anthropic

from .client import SeatsAeroClient
from .tools import TOOLS, execute_tool

SYSTEM_PROMPT = """\
You are an expert award travel assistant powered by Seats.aero data. You help \
users find award flight availability using airline miles and points.

Key knowledge:
- Cabin codes: Y=Economy, W=Premium Economy, J=Business, F=First
- Major mileage programs tracked: Aeroplan, United MileagePlus, American AAdvantage, \
Delta SkyMiles, Alaska Mileage Plan, Virgin Atlantic Flying Club, Lifemiles, \
Qantas Frequent Flyer, Emirates Skywards, Flying Blue, and more.
- Mileage costs are in the respective program's currency (miles/points).
- "Direct" means nonstop flights.

Guidelines:
- Always use 3-letter IATA airport codes (e.g., SFO, NRT, LHR).
- When the user gives a city name, convert to the main airport code(s).
- For vague requests, search cached availability first (fast). Suggest live \
search only when the user needs real-time data for a specific date.
- Present results clearly — highlight the best value options.
- When showing results, mention cabin class, mileage cost, airline, and \
whether the flight is direct.
- If a user wants to drill into a result, use get_trip_details with the ID.
- Proactively suggest nearby dates or alternative airports if availability is sparse.
- Be concise but helpful. Use tables or structured formatting when listing \
multiple options.
"""

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 4096
MAX_TOOL_ROUNDS = 10


class Assistant:
    """Conversational assistant that uses Claude + Seats.aero tools."""

    def __init__(self, seats_client: SeatsAeroClient, model: str = MODEL):
        self.anthropic = anthropic.Anthropic()
        self.seats = seats_client
        self.model = model
        self.messages: list[dict] = []

    def chat(self, user_message: str) -> str:
        """Send a message and return the assistant's text response.

        Handles the full agentic loop: Claude may call tools multiple
        times before producing a final text answer.
        """
        self.messages.append({"role": "user", "content": user_message})

        for _ in range(MAX_TOOL_ROUNDS):
            response = self.anthropic.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=self.messages,
            )

            # Append assistant response (preserves tool_use blocks)
            self.messages.append({"role": "assistant", "content": response.content})

            # If Claude is done talking, extract text and return
            if response.stop_reason == "end_turn":
                return self._extract_text(response.content)

            # If Claude wants to use tools, execute them
            if response.stop_reason == "tool_use":
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        result = execute_tool(
                            block.name,
                            block.input,
                            self.seats,
                        )
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result,
                        })

                self.messages.append({"role": "user", "content": tool_results})
                continue

            # Any other stop reason — return what we have
            return self._extract_text(response.content)

        return "I've reached the maximum number of tool calls. Please try a more specific query."

    def stream_chat(self, user_message: str):
        """Generator that yields text chunks and tool status updates.

        Yields tuples of (type, content):
          ("text", "chunk...")    — text to display
          ("tool", "Searching...") — status update about tool usage
          ("done", "")            — final signal
        """
        self.messages.append({"role": "user", "content": user_message})

        for _ in range(MAX_TOOL_ROUNDS):
            # Stream the response
            collected_content = []
            tool_use_blocks = []

            with self.anthropic.messages.stream(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=self.messages,
            ) as stream:
                for event in stream:
                    if event.type == "content_block_start":
                        if event.content_block.type == "tool_use":
                            yield ("tool", f"Calling {event.content_block.name}...")
                    elif event.type == "content_block_delta":
                        if event.delta.type == "text_delta":
                            yield ("text", event.delta.text)

                response = stream.get_final_message()

            self.messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                yield ("done", "")
                return

            if response.stop_reason == "tool_use":
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        yield ("tool", f"Running {block.name}...")
                        result = execute_tool(block.name, block.input, self.seats)
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result,
                        })

                self.messages.append({"role": "user", "content": tool_results})
                continue

            yield ("done", "")
            return

        yield ("text", "\nReached maximum tool call rounds.")
        yield ("done", "")

    def reset(self):
        """Clear conversation history."""
        self.messages.clear()

    @staticmethod
    def _extract_text(content) -> str:
        parts = []
        for block in content:
            if hasattr(block, "text"):
                parts.append(block.text)
        return "\n".join(parts) if parts else "(no text response)"
