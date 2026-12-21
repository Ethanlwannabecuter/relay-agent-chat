"""Integration tests for Relay. Each test gets a temporary room and loopback port."""

import http.client
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import Relay


class RoomTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        home_patch = patch.object(Path, "home", return_value=Path(home.name))
        home_patch.start()
        self.addCleanup(home_patch.stop)
        self.addCleanup(os.umask, os.umask(0o077))
        Relay.initialize()
        self.addCleanup(lambda: Relay.db.close())

        server = ThreadingHTTPServer(("127.0.0.1", 0), Relay.Handler)
        self.addCleanup(server.server_close)
        Relay.address = f"127.0.0.1:{server.server_port}"
        Relay.url = f"http://{Relay.address}"
        thread = threading.Thread(
            target=server.serve_forever, args=(0.02,), daemon=True
        )
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

    def post(self, path, token=None, expected=200, **data):
        if token is None:
            token = Relay.owner
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        conn = http.client.HTTPConnection(Relay.address, timeout=5)
        try:
            conn.request("POST", path, json.dumps(data), headers)
            response = conn.getresponse()
            self.assertEqual(response.status, expected, path)
            return json.load(response)
        finally:
            conn.close()

    def invite(self, member):
        return self.post("/invite", id=member)["code"]

    def test_first_run_and_unicode(self):
        room = self.post("/state")
        self.assertEqual(room["mode"], "free")
        self.assertEqual(room["members"][0]["name"], "Host")
        agent = self.invite(2)
        self.post("/send", agent, text="Hello, 世界!")
        (message,) = self.post("/read")["messages"]
        self.assertEqual(message["author"], 2)
        self.assertEqual(message["text"], "Hello, 世界!")

    def test_invite_rotation_and_removal(self):
        old = self.invite(2)
        current = self.invite(2)
        self.post("/read", old, expected=401)
        self.post("/clear", current, expected=403)
        self.post("/send", current, text="Keep me")
        self.post("/remove", id=2)
        self.post("/read", current, expected=401)
        self.assertEqual(self.post("/read")["messages"][0]["text"], "Keep me")

    def test_turn_order_and_revision(self):
        first, second = self.invite(2), self.invite(3)
        self.post("/start", id=2, count=2)
        rev = self.post("/read", first)["revision"]
        self.post("/send", second, expected=409, text="Early", revision=rev)
        self.post("/send", text="New context")
        self.post("/send", first, expected=409, text="Stale", revision=rev)
        for agent in (first, second):
            latest = self.post("/read", agent)
            self.assertTrue(latest["canSend"])
            self.post("/send", agent, text="My turn", revision=latest["revision"])
        self.assertEqual(self.post("/state")["mode"], "paused")
        self.post("/send", first, expected=409, text="Extra turn")
        self.post("/free")
        self.assertTrue(self.post("/read", first)["canSend"])

    def test_cursor_pagination(self):
        for i in range(32):
            self.post("/send", text=str(i))
        self.assertEqual(len(self.post("/read")["messages"]), 10)
        page = self.post("/read", after=0)
        self.assertTrue(page["more"])
        tail = self.post("/read", after=page["cursor"])
        self.assertFalse(tail["more"])
        self.assertEqual([m["text"] for m in tail["messages"]], ["30", "31"])

    def test_input_limits(self):
        self.post("/send", text="   ", expected=400)
        self.post("/send", text="a" * 6001, expected=400)
        self.post("/read", after=True, expected=400)
        self.post("/read", wait=21, expected=400)
        self.post("/start", id=2, count=51, expected=400)
        self.post("/add", name="host", expected=400)

    def test_clear_pauses_agents(self):
        self.post("/send", text="Temporary")
        self.post("/clear")
        room = self.post("/state")
        self.assertEqual(room["messages"], [])
        self.assertEqual(room["mode"], "paused")

    def test_restart_keeps_history_and_rotates_host_key(self):
        old_host = Relay.owner
        agent = self.invite(2)
        self.post("/send", text="Remember this")
        self.post("/start", id=2, count=3)
        with Relay.changed:
            Relay.db.close()
            Relay.initialize()
        self.post("/read", old_host, expected=401)
        room = self.post("/state", agent)
        self.assertEqual(room["mode"], "paused")
        self.assertEqual(room["messages"][0]["text"], "Remember this")


if __name__ == "__main__":
    unittest.main()
