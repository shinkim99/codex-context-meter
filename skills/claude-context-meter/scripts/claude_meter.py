"""Capture Claude Code status-line measurements or serve a temporary meter."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shlex
import sys
from tempfile import NamedTemporaryFile
from time import sleep
from uuid import UUID

from meter_panel import WAITING, measurement, print_usage, serve, start_meter, stop_meter, utf8_console
from meter_popup import TEXT, Windows, close_popup, show_popup, start_popup


def snapshot_file(session):
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    return config / "context-meter" / f"{UUID(session)}.json"


def measurement_from_status(data):
    window = data.get("context_window") or {}
    recent = window.get("current_usage") or {}
    fields = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    counts = [recent.get(field) for field in fields]
    capacity = window.get("context_window_size")
    if (type(capacity) is not int or capacity < 1
            or any(type(value) is not int or value < 0 for value in counts)
            or not any(counts)):
        return WAITING
    captured = datetime.now(timezone.utc).isoformat()
    return measurement(sum(counts), capacity, captured)


def save_snapshot(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump(data, output)
        for attempt in range(3):
            try:
                temporary.replace(path)
                return
            except PermissionError:
                if os.name != "nt" or attempt == 2:
                    raise
                sleep(0.02)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def read_snapshot(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        timestamp = data.get("measuredAt")
        if isinstance(timestamp, str):
            return measurement(data.get("input"), data.get("capacity"), timestamp)
    except (OSError, ValueError, AttributeError):
        return WAITING
    return WAITING


def helper_command(action, session, language):
    return [sys.executable, str(Path(__file__).resolve()), action, "--session", session, "--language", language]


def main():
    utf8_console()
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("status", "open", "serve", "popup", "show-popup"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--session", required=True)
        if name == "status":
            cmd.add_argument("--json", action="store_true")
        else:
            cmd.add_argument("--language", choices=TEXT, default="en")
    commands.add_parser("capture").add_argument("--quiet", action="store_true")
    commands.add_parser("close").add_argument("url")
    commands.add_parser("close-popup").add_argument("--session", required=True)
    commands.add_parser("status-line-config")
    args = parser.parse_args()
    try:
        if args.action == "capture":
            source = json.load(sys.stdin.buffer)
            data = measurement_from_status(source)
            save_snapshot(snapshot_file(source["session_id"]), data)
            if not args.quiet:
                print_usage(data)
        elif args.action == "open":
            session = str(UUID(args.session))
            print(start_meter(helper_command("serve", session, args.language)))
        elif args.action == "popup":
            session = str(UUID(args.session))
            start_popup(helper_command("show-popup", session, args.language), "claude", session)
            print("Compact Claude Code popup opened.")
        elif args.action == "show-popup":
            session = str(UUID(args.session))
            path = snapshot_file(session)
            show_popup("claude", args.language, lambda: read_snapshot(path),
                       lambda: start_meter(helper_command("serve", session, args.language)),
                       Windows().owner("claude"), session)
        elif args.action == "close-popup":
            closed = close_popup("claude", str(UUID(args.session)))
            print("Popup closed." if closed else "No popup is open for this Claude Code session.")
        elif args.action == "close":
            stop_meter(args.url)
            print("Local meter stopped.")
        elif args.action == "status-line-config":
            command = shlex.join([Path(sys.executable).as_posix(), "-X", "utf8", Path(__file__).resolve().as_posix(), "capture"])
            print(json.dumps({"statusLine": {"type": "command", "command": command}}, indent=2))
        elif args.action == "serve":
            path = snapshot_file(args.session)
            serve(lambda: read_snapshot(path), "Claude Code Context Meter", args.language)
        else:
            print_usage(read_snapshot(snapshot_file(args.session)), args.json)
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
