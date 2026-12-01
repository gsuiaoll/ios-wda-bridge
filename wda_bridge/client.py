"""Minimal W3C WebDriver client for WebDriverAgent (stdlib only).

Notes learned the hard way:
  * Coordinates are POINTS (device points), not screenshot pixels.
  * Legacy ``/wda/tap/0`` endpoints are gone in modern WDA; use W3C actions.
  * WDA waits for the app to be "quiescent" before gesture synthesis. Pages that
    animate or auto-refresh never reach that state, so the request hangs and can
    wedge the whole session. We disable that wait by default.
"""

import base64
import json
import os
import time
import urllib.error
import urllib.request

DEFAULT_BASE = os.environ.get("WDA_URL", "http://127.0.0.1:8100")


class WDAError(RuntimeError):
    """Raised when WDA returns a non-2xx response."""


class WDAClient:
    def __init__(self, base=None, timeout=30):
        self.base = (base or DEFAULT_BASE).rstrip("/")
        self.timeout = timeout
        self._session_id = None

    # ---------------------------------------------------------------- transport

    def _request(self, method, path, payload=None, timeout=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            raise WDAError(f"{method} {path} -> HTTP {exc.code}: {body}") from exc

    # ------------------------------------------------------------------ session

    def session(self, force_new=False):
        """Return a session id, reusing an existing one when possible."""
        if self._session_id and not force_new:
            return self._session_id

        if not force_new:
            try:
                existing = self._request("GET", "/sessions")
                for sess in existing.get("value", []):
                    if sess.get("id"):
                        self._session_id = sess["id"]
                        return self._session_id
            except Exception:
                pass  # /sessions can time out on a wedged session; fall through

        resp = self._request(
            "POST",
            "/session",
            {"capabilities": {"alwaysMatch": {"shouldWaitForQuiescence": False}}},
            timeout=60,
        )
        value = resp.get("value", resp)
        self._session_id = value.get("sessionId") or resp.get("sessionId")
        if not self._session_id:
            raise WDAError(f"could not create session: {resp}")
        return self._session_id

    def reset_session(self):
        """Drop the cached session id (e.g. after restarting runwda)."""
        self._session_id = None

    # ------------------------------------------------------------------ devices

    def status(self):
        return self._request("GET", "/status", timeout=10)

    # ----------------------------------------------------------------- gestures

    def tap(self, x, y, duration_ms=80):
        sid = self.session()
        payload = {
            "actions": [
                {
                    "type": "pointer",
                    "id": "finger1",
                    "parameters": {"pointerType": "touch"},
                    "actions": [
                        {"type": "pointerMove", "duration": 0, "x": x, "y": y},
                        {"type": "pointerDown", "button": 0},
                        {"type": "pause", "duration": duration_ms},
                        {"type": "pointerUp", "button": 0},
                    ],
                }
            ]
        }
        return self._request("POST", f"/session/{sid}/actions", payload)

    def swipe(self, x1, y1, x2, y2, duration=0.3):
        sid = self.session()
        payload = {
            "actions": [
                {
                    "type": "pointer",
                    "id": "finger1",
                    "parameters": {"pointerType": "touch"},
                    "actions": [
                        {"type": "pointerMove", "duration": 0, "x": x1, "y": y1},
                        {"type": "pointerDown", "button": 0},
                        {
                            "type": "pointerMove",
                            "duration": int(duration * 1000),
                            "x": x2,
                            "y": y2,
                        },
                        {"type": "pointerUp", "button": 0},
                    ],
                }
            ]
        }
        return self._request("POST", f"/session/{sid}/actions", payload)

    def touch_and_hold(self, x, y, duration=1.5):
        """Long-press at (x, y) points.

        Uses WDA's ``/wda/touchAndHold`` endpoint. A W3C pointerDown + pause of
        the same length does NOT open iOS context menus (e.g. Safari's "Save to
        Photos") — the synthesized hold is too smooth. This endpoint does.
        """
        sid = self.session()
        return self._request(
            "POST",
            f"/session/{sid}/wda/touchAndHold",
            {"x": x, "y": y, "duration": duration},
        )

    def keys(self, text):
        """Type Unicode text. Passes one character at a time (WDA expects a list)."""
        sid = self.session()
        return self._request(
            "POST", f"/session/{sid}/wda/keys", {"value": list(text)}
        )

    def press_button(self, name="home"):
        """name: home | volumeup | volumedown"""
        sid = self.session()
        return self._request(
            "POST", f"/session/{sid}/wda/pressButton", {"name": name}
        )

    # -------------------------------------------------------------------- state

    def screenshot(self, path):
        data = self._request("GET", "/screenshot", timeout=20)
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(data["value"]))
        return path

    def source(self):
        sid = self.session()
        return self._request("GET", f"/session/{sid}/source", timeout=30)

    # ------------------------------------------------------------------ helpers

    def wait_ready(self, attempts=10, delay=2.0):
        """Poll /status until WDA is ready (useful right after `runwda`)."""
        last = None
        for _ in range(attempts):
            try:
                value = self.status().get("value", {})
                if value.get("ready"):
                    return True
                last = value
            except Exception as exc:  # connection reset while the runner boots
                last = exc
            time.sleep(delay)
        raise WDAError(f"WDA did not become ready: {last}")
