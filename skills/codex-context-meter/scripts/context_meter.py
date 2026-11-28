"""Inspect a local Codex session or serve a temporary, single-chat meter."""

import argparse
from contextlib import nullcontext
from functools import lru_cache
import json
import os
from pathlib import Path
import sys
from uuid import UUID

from active_codex import ActiveCodexChat
from meter_panel import WAITING, measurement, print_usage, serve, start_meter, stop_meter, utf8_console
from meter_popup import TEXT, Windows, close_popup, show_popup, start_popup


TAIL_BYTES = 4 * 1024 * 1024


def codex_directory():
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))


def session_file(thread):
    if not thread:
        raise ValueError("Current chat ID unavailable. Set CODEX_THREAD_ID or pass --thread.")
    thread = str(UUID(thread))
    matches = list((codex_directory() / "sessions").rglob(f"rollout-*-{thread}.jsonl"))
    if len(matches) != 1:
        raise ValueError("Expected one local session transcript for this chat.")

    path = matches[0]
    with path.open("rb") as handle:
        header = json.loads(handle.readline())
    if header.get("type") != "session_meta" or header.get("payload", {}).get("id") != thread:
        raise ValueError("The transcript does not identify the selected chat.")
    return path


@lru_cache(maxsize=1)
def read_usage(path, size, modified_ns):
    """Cache by file revision and ignore a write that is still in progress."""
    measured = WAITING
    offset = max(0, size - TAIL_BYTES)
    with path.open("rb") as handle:
        if offset:
            handle.seek(offset - 1)
            if handle.read(1) != b"\n":
                handle.readline()
        for raw in handle:
            if not raw.endswith(b"\n"):
                break
            if not any(kind in raw[:256] for kind in (b'"event_msg"', b'"compacted"')):
                continue
            event = json.loads(raw)
            payload = event.get("payload") or {}
            kind = payload.get("type")
            if event.get("type") == "compacted" or kind == "context_compacted":
                measured = WAITING
            if event.get("type") != "event_msg" or kind != "token_count":
                continue
            info = payload.get("info") or {}
            used = (info.get("last_token_usage") or {}).get("input_tokens")
            capacity = info.get("model_context_window")
            timestamp = event.get("timestamp")
            if type(used) is int and type(capacity) is int and used >= 0 and capacity > 0 and isinstance(timestamp, str):
                measured = measurement(used, capacity, timestamp)
    return measured


def usage(path):
    try:
        stat = path.stat()
        return read_usage(path, stat.st_size, stat.st_mtime_ns)
    except (OSError, ValueError, TypeError, AttributeError):
        return WAITING


def helper_command(action, thread, language):
    return [sys.executable, str(Path(__file__).resolve()), action, "--thread", thread, "--language", language]


def compact_meter(thread, language, pinned):
    owner = Windows().owner("codex")
    reader = ActiveCodexChat(codex_directory() / "session_index.jsonl", owner) if owner and not pinned else nullcontext()
    resolve = lru_cache(maxsize=8)(session_file)
    with reader as active:
        def current_thread():
            return active.thread() if active else thread

        def measure():
            try:
                return usage(resolve(current_thread()))
            except (OSError, ValueError):
                return WAITING

        def open_panel():
            selected = current_thread()
            if not selected:
                raise ValueError("Waiting for an identifiable active Codex chat.")
            return start_meter(helper_command("serve", selected, language))

        show_popup("codex", language, measure, open_panel, owner)


def main():
    utf8_console()
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("status", "open", "serve", "popup", "show-popup"):
        command = commands.add_parser(name)
        command.add_argument("--thread", default=os.environ.get("CODEX_THREAD_ID"))
        if name == "status":
            command.add_argument("--json", action="store_true")
        else:
            command.add_argument("--language", choices=TEXT, default="en")
        if name in ("popup", "show-popup"):
            command.add_argument("--pinned", action="store_true", help="Keep showing the selected chat")
    commands.add_parser("close").add_argument("url")
    commands.add_parser("close-popup")
    args = parser.parse_args()
    try:
        if args.action == "open":
            session_file(args.thread)
            print(start_meter(helper_command("serve", args.thread, args.language)))
        elif args.action == "popup":
            session_file(args.thread)
            cmd = helper_command("show-popup", args.thread, args.language)
            if args.pinned:
                cmd.append("--pinned")
            start_popup(cmd, "codex")
            print("Compact Codex popup opened.")
        elif args.action == "show-popup":
            compact_meter(args.thread, args.language, args.pinned)
        elif args.action == "close-popup":
            print("Popup closed." if close_popup("codex") else "No Codex popup is open.")
        elif args.action == "close":
            stop_meter(args.url)
            print("Local meter stopped.")
        elif args.action == "serve":
            path = session_file(args.thread)
            serve(lambda: usage(path), "Codex Context Meter", args.language)
        else:
            print_usage(usage(session_file(args.thread)), args.json)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
