"""Interactive REPL — standalone entry point for the data agent.

Run: uv run cli.py
"""

from __future__ import annotations

import sys
import uuid

from config import settings
import db


def _print_banner() -> None:
    """Print startup info."""
    print("=" * 60)
    print("  omni — data-query agent")
    print(f"  Provider: {settings.llm_provider} | Model: {settings.llm_model}")
    print(f"  Database: {settings.duckdb_path}")
    print("=" * 60)
    print()
    try:
        print(db.list_tables())
    except FileNotFoundError as e:
        print(f"Error: {e}")
        sys.exit(1)
    print()
    print("Type a question, or /help for commands. /quit to exit.")
    print()


def _handle_command(cmd: str, agent, thread_id: str) -> str | None:
    """Handle slash commands. Returns new thread_id if reset, else None."""
    parts = cmd.strip().split()
    command = parts[0].lower()

    if command == "/help":
        print(
            "Commands:\n"
            "  /tables  — list available tables\n"
            "  /reset   — reset conversation memory\n"
            "  /model   — show current provider and model\n"
            "  /help    — show this help\n"
            "  /quit    — exit"
        )
    elif command == "/tables":
        print(db.list_tables())
    elif command == "/reset":
        new_id = str(uuid.uuid4())
        print("Conversation memory reset.")
        return new_id
    elif command == "/model":
        print(f"Provider: {settings.llm_provider} | Model: {settings.llm_model}")
    elif command in ("/quit", "/exit", "/q"):
        print("Goodbye!")
        sys.exit(0)
    else:
        print(f"Unknown command: {command}. Type /help for available commands.")

    return None


def main() -> None:
    _print_banner()

    # Build agent (validates API key, etc.)
    try:
        from agent import build_agent, stream_turn
        agent = build_agent()
    except RuntimeError as e:
        print(f"Error: {e}")
        sys.exit(1)

    thread_id = str(uuid.uuid4())

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input.startswith("/"):
            result = _handle_command(user_input, agent, thread_id)
            if result is not None:
                thread_id = result
            print()
            continue

        # Stream the agent's response
        print()
        try:
            for event in stream_turn(agent, user_input, thread_id):
                if event["type"] == "tool_call":
                    print(f"  -> Calling {event['name']}({event['args']})")
                elif event["type"] == "tool_result":
                    print(f"  <- {event['name']}: {event['content']}")
                elif event["type"] == "final":
                    if event["content"]:
                        print(f"\nAgent: {event['content']}")
        except RuntimeError as e:
            print(f"Error: {e}")
        except KeyboardInterrupt:
            print("\n(Interrupted)")

        print()


if __name__ == "__main__":
    main()
