import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4
from zipfile import ZipFile

from build_packages import build


class PackageTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory(prefix="context meter 신 ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for package in build(self.root / "dist"):
            with ZipFile(package) as archive:
                self.assertIsNone(archive.testzip())
                archive.extractall(self.root)
        self.codex = self.root / "codex-context-meter/scripts/context_meter.py"
        self.claude = self.root / "claude-context-meter/scripts/claude_meter.py"
        self.session = str(uuid4())
        self.env = {
            **os.environ,
            "CODEX_THREAD_ID": self.session,
            "CODEX_HOME": str(self.root / "codex"),
            "CLAUDE_CONFIG_DIR": str(self.root / "claude"),
        }
        self.local = build_opener(ProxyHandler({}))

    def invoke(self, script, *args, stdin=None):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(script), *args], env=self.env,
            input=json.dumps(stdin) if stdin is not None else None,
            text=True, encoding="utf-8", capture_output=True, timeout=15,
        )
        result.check_returncode()
        return result.stdout.strip()

    def load(self, url):
        with self.local.open(url, timeout=3) as response:
            return json.load(response)

    def codex_fixture(self):
        events = self.root / f"codex/sessions/rollout-sample-{self.session}.jsonl"
        events.parent.mkdir(parents=True)
        meta = {"type": "session_meta", "payload": {"id": self.session}}
        count = {
            "type": "event_msg", "timestamp": "2026-11-29T00:00:00Z",
            "payload": {"type": "token_count", "info": {
                "last_token_usage": {"input_tokens": 75122, "output_tokens": 530},
                "total_token_usage": {"input_tokens": 999999}, "model_context_window": 475000,
            }},
        }
        events.write_text(f"{json.dumps(meta)}\n{json.dumps(count)}\n{{", encoding="utf-8")
        return events, meta, count

    def test_codex_latest_input_and_compaction(self):
        events, meta, count = self.codex_fixture()
        snapshot = json.loads(self.invoke(self.codex, "status", "--json"))
        self.assertEqual((snapshot["input"], snapshot["threshold"]), (75122, 380000))
        events.write_text(f'{json.dumps(meta)}\n{json.dumps(count)}\n{{"type":"compacted"}}\n', encoding="utf-8")
        self.assertEqual(json.loads(self.invoke(self.codex, "status", "--json")), {"status": "waiting"})

    def test_headroom_for_full_window_and_reference_line(self):
        events, meta, count = self.codex_fixture()
        usage = count["payload"]["info"]["last_token_usage"]
        for used, expected in ((75122, "399,878 remaining · 304,878 to 80%"),
                               (380000, "95,000 remaining · 0 to 80%"),
                               (475001, "0 remaining · 95,001 above 80%")):
            with self.subTest(used=used):
                usage["input_tokens"] = used
                events.write_text(f"{json.dumps(meta)}\n{json.dumps(count)}\n", encoding="utf-8")
                self.assertIn(expected, self.invoke(self.codex, "status"))
        events.write_text(f'{json.dumps(meta)}\n{json.dumps(count)}\n{{"type":"compacted"}}\n', encoding="utf-8")
        self.assertNotIn("remaining", self.invoke(self.codex, "status"))

    def test_claude_caches_inputs_only_and_clears_empty_window(self):
        status = {
            "session_id": self.session, "transcript_path": "/private/example.jsonl",
            "context_window": {"context_window_size": 200000, "current_usage": {
                "input_tokens": 8500, "cache_creation_input_tokens": 5000,
                "cache_read_input_tokens": 2000, "output_tokens": 1200,
            }},
        }
        status["cwd"] = "C:/Users/김 신/프로젝트"
        legacy = {**self.env, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp949"}
        captured = subprocess.run(
            [sys.executable, "-B", str(self.claude), "capture", "--quiet"], env=legacy,
            input=json.dumps(status, ensure_ascii=False).encode("utf-8"),
            check=True, capture_output=True, timeout=15,
        )
        self.assertEqual(captured.stdout, b"")
        data = json.loads(self.invoke(self.claude, "status", "--session", self.session, "--json"))
        self.assertEqual((data["input"], data["capacity"], data["threshold"]), (15500, 200000, 160000))
        self.assertEqual(set(data), {"status", "input", "capacity", "threshold", "percent", "measuredAt"})
        other = json.loads(self.invoke(self.claude, "status", "--session", str(uuid4()), "--json"))
        self.assertEqual(other, {"status": "waiting"})
        status["context_window"]["current_usage"] = None
        self.invoke(self.claude, "capture", "--quiet", stdin=status)
        self.assertEqual(json.loads(self.invoke(self.claude, "status", "--session", self.session, "--json")), other)

    def test_invalid_snapshot_and_context_overage(self):
        snapshot = self.root / "claude/context-meter" / f"{self.session}.json"
        snapshot.parent.mkdir(parents=True)
        record = {"input": 10 ** 400, "capacity": 1, "measuredAt": "2026-11-29T00:00:00Z"}

        def read():
            snapshot.write_text(json.dumps(record), encoding="utf-8")
            return json.loads(self.invoke(self.claude, "status", "--session", self.session, "--json"))

        self.assertEqual(read(), {"status": "waiting"})
        record.update(input=240000, capacity=200000)
        self.assertEqual(read()["percent"], "120.0%")
        record.update(input=62500, capacity=1000000)
        self.assertEqual(read()["percent"], "6.2%")

    def test_local_bind_does_not_resolve_dns(self):
        spec = importlib.util.spec_from_file_location("packaged_panel", self.codex.with_name("meter_panel.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch("socket.getfqdn", side_effect=AssertionError("Unexpected DNS lookup")):
            with module.LoopbackServer(("127.0.0.1", 0), module.BaseHTTPRequestHandler) as server:
                self.assertEqual(server.server_name, "127.0.0.1")

    def test_released_panel_opens_and_stops_for_one_session(self):
        self.codex_fixture()
        cases = [(self.codex, (), b"Codex Context Meter", "measured"),
                 (self.claude, ("--session", self.session), b"Claude Code Context Meter", "waiting")]
        for helper, args, title, expected_state in cases:
            with self.subTest(helper=helper.name):
                self.check_panel(helper, args, title, expected_state)

    def check_panel(self, helper, args, title, expected_state):
        try:
            url = self.invoke(helper, "open", *args)
        except subprocess.CalledProcessError as error:
            self.fail(f"{helper.name} did not start the packaged panel: {error.stderr}")
        stopped = False
        try:
            self.assertEqual(self.load(url + "usage")["status"], expected_state)
            with self.local.open(url, timeout=3) as page:
                self.assertIn(title, page.read())
            with self.local.open(url + "meter.js", timeout=3) as script:
                self.assertIn(b"refresh();", script.read())
            for request, code in ((Request(url + "close", method="POST"), 403),
                                  (Request(url, headers={"Host": "example.invalid"}), 403),
                                  (url.rsplit("/", 2)[0] + "/not-a-meter/usage", 404)):
                with self.assertRaises(HTTPError) as error:
                    self.local.open(request, timeout=3)
                with error.exception as response:
                    self.assertEqual(response.code, code)
            self.assertEqual(self.load(url + "usage")["status"], expected_state)
            self.assertEqual(self.invoke(helper, "close", url), "Local meter stopped.")
            stopped = True
            sleep(0.1)
            with self.assertRaises(OSError):
                self.load(url + "usage")
            with self.assertRaises(subprocess.CalledProcessError) as error:
                self.invoke(helper, "close", url)
            self.assertEqual(error.exception.returncode, 1)
        finally:
            if not stopped:
                subprocess.run([sys.executable, str(helper), "close", url], env=self.env, capture_output=True, timeout=5)


if __name__ == "__main__":
    unittest.main()
