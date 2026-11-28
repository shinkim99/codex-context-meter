"""Resolve a visible Codex document title when it names exactly one local chat."""

from functools import lru_cache
import json
from pathlib import Path
import subprocess
from threading import Thread
from time import monotonic


@lru_cache(maxsize=4)
def names(index, modified_ns, size):
    titles = {}
    with index.open(encoding="utf-8-sig") as entries:
        for raw in entries:
            try:
                item = json.loads(raw)
                title = item["thread_name"]
                thread = item["id"]
            except (KeyError, ValueError, TypeError):
                continue
            if isinstance(title, str) and isinstance(thread, str):
                titles[thread] = title
    threads = {}
    for thread, title in titles.items():
        threads[title] = None if title in threads else thread
    return threads


class ActiveCodexChat:
    def __init__(self, index, window):
        self.index = index
        self.window = window
        self.latest = (0, "")
        self.process = None

    def __enter__(self):
        script = Path(__file__).with_name("codex_title.ps1")
        self.process = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script),
             "-WindowHandle", str(self.window)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8-sig",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        def receive():
            if self.process.stdout is None:
                return
            with self.process.stdout as stream:
                for line in stream:
                    try:
                        title = json.loads(line)
                        if isinstance(title, str):
                            self.latest = (monotonic(), title)
                    except ValueError:
                        continue

        Thread(target=receive, daemon=True).start()
        return self

    def thread(self):
        stamp, title = self.latest
        if not title or monotonic() - stamp > 4:
            return None
        try:
            info = self.index.stat()
            return names(self.index, info.st_mtime_ns, info.st_size).get(title)
        except OSError:
            return None

    def __exit__(self, *_error):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=3)
