---
name: claude-context-meter
description: Show local Claude Code context usage from its status line. Open or close its compact Windows popup or large browser panel on request.
---

# Claude Code Context Meter

Run the bundled Python 3 helper at `${CLAUDE_SKILL_DIR}/scripts/claude_meter.py`, using its quoted absolute path. The current Claude Code session ID is `${CLAUDE_SESSION_ID}`. Use that value for `--session`. If the skill path placeholder is unresolved, resolve `scripts/claude_meter.py` next to the loaded `SKILL.md`. If the session placeholder is unresolved, ask for a verified session UUID or point to Claude Code's `/context` command.

- **Status** — run `python <helper> status --session <session-id>`. Report the most recent captured input, context limit, reference line, and capture time. If no captured data exists, note the waiting state and show the optional status-line setup in [SETUP.md](SETUP.md).
- **Popup** — run `python <helper> popup --session <session-id> --language <en|ko|both>` on Windows. This is the default for `open` on Windows. It stays at the upper right and tracks the selected Claude Code session. The popup's **Panel** button opens a large view and × closes it.
- **Panel** — run `python <helper> open --session <session-id> --language <en|ko|both>` for the larger browser view. Open the returned private loopback URL locally if the client exposes a browser action. Otherwise give the user that link. This view also works outside Windows.
- **Close** — run `python <helper> close-popup --session <session-id>` to close the compact view for that session. For the larger view, run `python <helper> close <url>` with its exact URL, and close that tab if browser control is available. The **Stop meter** button also stops it.

The optional status-line adapter must be enabled before the meter can show metrics. Changes to Claude Code settings require a specific request. The skill only opens or closes meters at the user's request. Use `both` for a bilingual display. The 80% line is informational.
