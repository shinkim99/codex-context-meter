# Set up the experimental Claude Code adapter

Claude Code has a built-in `/context` command. This experimental package uses the documented `statusLine` callback to add a popup for local Claude Code. Sample callback payloads were tested. Live callback setup is unverified. Claude Cowork is unsupported.

Extract the [Claude Code adapter ZIP](https://github.com/shinkim99/codex-context-meter/releases/download/v0.1.2/claude-context-meter.zip) and place the `claude-context-meter` folder in `~/.claude/skills/`.

If you have no `statusLine` setting, run `python "<absolute-path-to-claude_meter.py>" status-line-config` and add the generated entry to your Claude Code settings. Use `~/.claude/settings.json` for a user-wide entry or your configured `CLAUDE_CONFIG_DIR`. The generated quoting targets Bash, including Git Bash on Windows. For a PowerShell-based runner, invoke the quoted Python executable with PowerShell's call operator `&` and then pass `-X utf8`, the quoted helper path, and `capture`.

If you already have a custom status line, keep it and have its wrapper send the same stdin JSON to `capture --quiet`. This Bash wrapper preserves the existing status command's output even if the optional meter fails. Replace both paths with your real scripts.

```bash
#!/usr/bin/env bash
payload=$(cat)
printf '%s' "$payload" | python -X utf8 '/path/to/claude_meter.py' capture --quiet || true
printf '%s' "$payload" | bash '/path/to/your-existing-status-line.sh'
```

Start a new Claude Code session and let it complete a model response before checking the meter. If a project or managed setting overrides the user setting, check Claude Code's [settings precedence](https://code.claude.com/docs/en/settings).

The adapter adds a compact terminal status line when used directly. It stores only derived measurements by session under `context-meter/` in the Claude configuration directory. You can remove old session snapshot files from that directory. The timestamp is when the status line saw the data. Cached input is included and output is excluded. An incomplete reading or an empty reading after compaction clears the last value.

Use `/claude-context-meter status`, `/claude-context-meter open`, and `/claude-context-meter close`. To stop the callback, restore your previous `statusLine` settings. To stop an individual browser meter, use the skill's close action or the page's **Stop meter** button.

[Claude Code status line reference](https://code.claude.com/docs/en/statusline)
