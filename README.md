![Folded green paper on a dark forest background](docs/ravifold-cover.webp)

# Ravifold Context Meter

[한국어](README.ko.md) · [Download v0.1.1](https://github.com/shinkim99/codex-context-meter/releases/tag/v0.1.1) · [All Ravifold tools](https://github.com/shinkim99/ravifold-workflow-skills)

**A Ravifold project** · Codex + Claude Code

See how much context your coding agent has used and how much room remains. Context Meter shows your latest input measurement and effective context limit in a Windows popup, browser panel, or chat response.

![Bilingual compact Windows popup showing context usage and a Panel button](docs/context-popup.png)

<details>
<summary>See the full browser panel</summary>

![Codex Context Meter showing a sample measurement, the effective context limit, and the 80% reference line](docs/context-meter.png)

</details>

Both screenshots use sample sessions. A reading can change after another model request, and the meter can wait for a fresh measurement after compaction. The 80% line is informational.

## Choose a download

| App | Download | Install the extracted skill folder in |
| --- | --- | --- |
| Codex | [Codex ZIP](https://github.com/shinkim99/codex-context-meter/releases/latest/download/codex-context-meter.zip) | `~/.agents/skills/` |
| Claude Code | [Claude Code ZIP](https://github.com/shinkim99/codex-context-meter/releases/latest/download/claude-context-meter.zip) | `~/.claude/skills/` |

Extract the ZIP and move its top-level skill folder into the directory above. Each package includes its Python helper, popup, and panel. Both require Python 3.9 or later. The Windows popup also needs Tk. Run `python -m tkinter` to check it. If a local skill fails to appear, start a new session. [Releases and SHA-256 checksums](https://github.com/shinkim99/codex-context-meter/releases)

## Use it

| Action | Codex | Claude Code |
| --- | --- | --- |
| Check the numbers | `$codex-context-meter status` | `/claude-context-meter status` |
| Open the compact Windows popup | `$codex-context-meter popup` | `/claude-context-meter popup` |
| Open the large panel | `$codex-context-meter panel` | `/claude-context-meter panel` |
| Close the meter | `$codex-context-meter close` | `/claude-context-meter close` |

On Windows, `open` defaults to the popup. It stays open across turns until you dismiss it or its host window closes. **Panel** opens a larger browser view. Choose **English**, **한국어**, or **한국어 · English** in the panel. For the popup, tell the skill which language to use or pass `--language en`, `ko`, or `both` to the helper.

**Codex** reads the local transcript's token measurement. The Windows popup follows the visible desktop chat when its title identifies one local session. A duplicate or unavailable title produces a waiting state. Use the helper's `popup --pinned` option to keep showing the selected session. The right panel requires a Codex desktop build that exposes the browser-panel action. Other local clients can use the generated loopback URL.

**Claude Code** uses its documented `statusLine` callback to collect input and cache counts. Follow the [Claude Code setup](skills/claude-context-meter/SETUP.md) to add the callback or connect it to your existing status line. Its popup is labeled **Pinned**. Opening a popup for another session replaces the prior Claude Code popup. The adapter was tested with representative status-line payloads. Live callback installation in a running Claude Code session is still unverified. Claude Code's `/context` remains available.

The panel also has a **Stop meter** button. If your client leaves the stopped tab visible, close it using the tab's ×. A meter with no browser requests for ten minutes stops on its own. Reopen it to start a fresh one.

## Use from a terminal

From an extracted package, use the corresponding helper. Codex reads `CODEX_THREAD_ID` and accepts `--thread` when you have a verified local chat ID. Claude Code's helper takes `--session` from the skill's current session.

```text
python codex-context-meter/scripts/context_meter.py status
python claude-context-meter/scripts/claude_meter.py status --session YOUR_SESSION_UUID
```

Replace `status` with `popup` for the Windows popup or with `open` for a browser URL. Run `close-popup` to dismiss the compact view. For Claude Code, pass the same `--session` used to open it. For the large panel, pass the exact URL to `close`. Add `--json` to `status` for the counts and their timestamp.

## How it works

The temporary HTTP server binds to `127.0.0.1` and serves one session at a random URL. Its data response contains only context counts and their measurement time. Keep the URL local. Opening the meter requires no API key or additional Python package. The Claude adapter saves the derived counts locally so its callback and the meter can share them.

The two skills share the same display and ship with separate data readers. To build both ZIPs from source, run `python build_packages.py`. Package files and checksums appear in `dist/`.

[Codex skills documentation](https://learn.chatgpt.com/docs/build-skills) · [Claude Code status line documentation](https://code.claude.com/docs/en/statusline)

## Development

Run `python -X utf8 -m unittest discover -s tests -v` to test the extracted packages. The suite covers input counts, cache accounting, compaction, session isolation, and the local server's open and close actions. The GitHub Actions workflow tests Python 3.9 and 3.13 on Windows, macOS, and Linux.

If the meter helps you, a GitHub star makes it easier for others to discover.

## License

[MIT](LICENSE).
