"""CLI entry point for the Seats.aero assistant."""

import os
import sys

from dotenv import load_dotenv
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from .assistant import Assistant
from .client import SeatsAeroClient


def main():
    load_dotenv()
    console = Console()

    seats_key = os.environ.get("SEATSAERO_API_KEY")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")

    if not seats_key:
        console.print("[red]Error:[/red] SEATSAERO_API_KEY not set. See .env.example")
        sys.exit(1)
    if not anthropic_key:
        console.print("[red]Error:[/red] ANTHROPIC_API_KEY not set. See .env.example")
        sys.exit(1)

    seats = SeatsAeroClient(seats_key)
    assistant = Assistant(seats)

    console.print(
        Panel(
            "[bold]Seats.aero Award Flight Assistant[/bold]\n\n"
            "Ask me about award flight availability using airline miles.\n"
            "Examples:\n"
            '  • "Find business class awards from SFO to Tokyo in June"\n'
            '  • "What Aeroplan availability is there from US to Europe?"\n'
            '  • "Show me first class seats from LAX to LHR next month"\n\n'
            "Commands: [dim]/reset[/dim] clear history  [dim]/quit[/dim] exit",
            title="✈  Welcome",
            border_style="blue",
        )
    )

    while True:
        try:
            user_input = console.input("\n[bold green]You:[/bold green] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/dim]")
            break

        if not user_input:
            continue
        if user_input.lower() in ("/quit", "/exit", "quit", "exit"):
            console.print("[dim]Goodbye![/dim]")
            break
        if user_input.lower() in ("/reset", "/clear"):
            assistant.reset()
            console.print("[dim]Conversation cleared.[/dim]")
            continue

        console.print()

        # Stream the response
        full_text = []
        with Live(Text("Thinking...", style="dim"), console=console, refresh_per_second=12) as live:
            for msg_type, content in assistant.stream_chat(user_input):
                if msg_type == "tool":
                    live.update(Text(f"⏳ {content}", style="yellow"))
                elif msg_type == "text":
                    full_text.append(content)
                    live.update(Markdown("".join(full_text)))
                elif msg_type == "done":
                    if full_text:
                        live.update(Markdown("".join(full_text)))

    seats.close()


if __name__ == "__main__":
    main()
