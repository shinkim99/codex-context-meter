---
name: codex-context-meter
description: Show the current local Codex chat's context usage and effective limit. Open or close its compact Windows popup or large browser panel on request.
---

# Codex Context Meter

Run the bundled Python 3 helper at `scripts/context_meter.py`, using its quoted absolute path. It resolves the current local chat through `CODEX_THREAD_ID`. Use an explicit `--thread` only when the user has identified a chat and its ID is verified. Report a missing measurement as unavailable.

- **Status** — run `python <helper> status`. Report the most recent input, effective limit, 80% reference line, and measurement time. This action leaves the UI alone.
- **Popup** — run `python <helper> popup --language <en|ko|both>` on Windows. This is the default for `open` on Windows. It stays near the upper-right corner and follows a uniquely identified active Codex chat when attached. If the user asks to keep the selected chat fixed, add `--pinned`. The popup's **Panel** button opens a larger browser view, and × closes it.
- **Panel** — run `python <helper> open --language <en|ko|both>` to start the larger view. Use the current Codex chat's right browser panel tool when available. Verify the page renders. A `queued` response means the request is pending. If the client lacks that tool, open the private loopback URL in the local browser at the user's request or give them the local link. This view also works outside Windows.
- **Close** — run `python <helper> close-popup` to close the compact view. For the larger view, take its exact URL, run `python <helper> close <url>`, and close that tab if available. The **Stop meter** button also stops it.

Use `both` for a bilingual display. Open or close only at the user's request. The 80% line is informational. This skill makes no changes to a session's transcript, model, or handoff policy.
