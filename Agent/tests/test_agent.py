#!/usr/bin/env python3

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


class TestServer:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.server = HTTPServer(("127.0.0.1", 0), self._handler())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def _handler(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                size = int(self.headers["Content-Length"])
                request = json.loads(self.rfile.read(size))
                request["_authorization"] = self.headers.get("Authorization")
                owner.requests.append(request)
                status, body = owner.responses.pop(0)
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass

        return Handler

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_port}/api/events"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()


class AgentTests(unittest.TestCase):
    binary = Path(sys.argv[1]).resolve()

    def run_agent(self, directory, server, events=None, batch_size=10, max_line_bytes=65536):
        events_file = directory / "events.jsonl"
        state_file = directory / "offset.state"
        log_file = directory / "agent.log"
        if events is not None:
            events_file.write_text("\n".join(events) + "\n", encoding="utf-8")

        config = {
            "input_file": str(events_file),
            "server_url": server.url,
            "source_id": "test-machine",
            "state_file": str(state_file),
            "log_file": str(log_file),
            "max_batch_events": batch_size,
            "max_line_bytes": max_line_bytes,
            "retry_max_attempts": 3,
        }
        config_file = directory / "config.json"
        config_file.write_text(json.dumps(config), encoding="utf-8")

        result = subprocess.run(
            [str(self.binary), "--config", str(config_file), "--once"],
            env={**os.environ, "LOG_AGENT_TOKEN": "test-token"},
            capture_output=True,
            text=True,
            check=False,
        )
        return result, state_file, log_file

    @staticmethod
    def event(message="hello"):
        return json.dumps({
            "timestamp": "2026-12-24T00:00:00Z",
            "app": "demo",
            "level": "INFO",
            "message": message,
        })

    def test_successful_delivery_saves_checkpoint(self):
        with tempfile.TemporaryDirectory() as temporary:
            with TestServer([(200, {"accepted": 1, "rejected": []})]) as server:
                result, state, _ = self.run_agent(Path(temporary), server, [self.event()])

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(server.requests), 1)
            self.assertEqual(server.requests[0]["source_id"], "test-machine")
            self.assertEqual(server.requests[0]["_authorization"], "Bearer test-token")
            self.assertEqual(state.read_text(encoding="utf-8").strip(), str(len(self.event()) + 1))

    def test_restart_continues_from_checkpoint(self):
        with tempfile.TemporaryDirectory() as temporary:
            with TestServer([(200, {"accepted": 1, "rejected": []})]) as server:
                result, state, _ = self.run_agent(Path(temporary), server, [self.event()])
                self.assertEqual(result.returncode, 0, result.stderr)
                first_offset = state.read_text(encoding="utf-8").strip()

                result, _, _ = self.run_agent(Path(temporary), server)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(server.requests), 1)
            self.assertEqual(state.read_text(encoding="utf-8").strip(), first_offset)

    def test_incomplete_last_line_waits_for_newline(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            events_file = directory / "events.jsonl"
            events_file.write_text(self.event(), encoding="utf-8")

            with TestServer([(200, {"accepted": 1, "rejected": []})]) as server:
                result, state, _ = self.run_agent(directory, server)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse(state.exists())
                self.assertEqual(len(server.requests), 0)

                events_file.write_text(self.event() + "\n", encoding="utf-8")
                result, state, _ = self.run_agent(directory, server)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(server.requests), 1)
            self.assertTrue(state.exists())

    def test_invalid_events_and_long_line_are_skipped(self):
        invalid_timestamp = json.dumps({
            "timestamp": "not-a-timestamp",
            "app": "demo",
            "level": "INFO",
            "message": "bad timestamp",
        })
        invalid_level = json.dumps({
            "timestamp": "2026-12-24T00:00:00Z",
            "app": "demo",
            "level": "DEBUG",
            "message": "bad level",
        })
        error_without_code = json.dumps({
            "timestamp": "2026-12-24T00:00:00Z",
            "app": "demo",
            "level": "ERROR",
            "message": "missing code",
        })

        with tempfile.TemporaryDirectory() as temporary:
            with TestServer([(200, {"accepted": 1, "rejected": []})]) as server:
                result, state, log = self.run_agent(
                    Path(temporary),
                    server,
                    [invalid_timestamp, invalid_level, error_without_code, "x" * 200, self.event()],
                    max_line_bytes=128,
                )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(server.requests), 1)
            self.assertEqual(server.requests[0]["events"][0]["message"], "hello")
            self.assertTrue(state.exists())
            log_text = log.read_text(encoding="utf-8")
            self.assertGreaterEqual(log_text.count("invalid JSONL event"), 3)
            self.assertIn("line exceeds max_line_bytes", log_text)

    def test_sigterm_stops_continuous_mode(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            events_file = directory / "events.jsonl"
            state_file = directory / "offset.state"
            log_file = directory / "agent.log"
            events_file.write_text(self.event() + "\n", encoding="utf-8")

            with TestServer([(200, {"accepted": 1, "rejected": []})]) as server:
                config = {
                    "input_file": str(events_file),
                    "server_url": server.url,
                    "source_id": "test-machine",
                    "state_file": str(state_file),
                    "log_file": str(log_file),
                    "poll_interval_ms": 50,
                }
                config_file = directory / "config.json"
                config_file.write_text(json.dumps(config), encoding="utf-8")
                process = subprocess.Popen(
                    [str(self.binary), "--config", str(config_file)],
                    env={**os.environ, "LOG_AGENT_TOKEN": "test-token"},
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                time.sleep(0.2)
                process.terminate()
                _, stderr = process.communicate(timeout=3)

            self.assertEqual(process.returncode, 0, stderr)

    def test_partial_response_is_logged_and_checkpoint_is_saved(self):
        with tempfile.TemporaryDirectory() as temporary:
            with TestServer([(200, {
                "accepted": 0,
                "rejected": [{"index": 0, "reason": "test rejection"}],
            })]) as server:
                result, state, log = self.run_agent(Path(temporary), server, [self.event()])

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(state.exists())
            self.assertIn("test rejection", log.read_text(encoding="utf-8"))

    def test_invalid_line_is_skipped_and_retry_succeeds(self):
        with tempfile.TemporaryDirectory() as temporary:
            with TestServer([
                (500, {"error": "temporary failure"}),
                (200, {"accepted": 1, "rejected": []}),
            ]) as server:
                result, state, log = self.run_agent(
                    Path(temporary), server, ["{broken json", self.event()]
                )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(server.requests), 2)
            self.assertEqual(len(server.requests[0]["events"]), 1)
            self.assertEqual(state.read_text(encoding="utf-8").strip(), str(len("{broken json") + 1 + len(self.event()) + 1))
            self.assertIn("invalid JSONL event", log.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
