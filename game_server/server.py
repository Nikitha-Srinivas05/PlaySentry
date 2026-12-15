import argparse
import asyncio
import hmac
import ipaddress
import json
import math
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

MAP_SIZE = 1000
LOG_MOVE_INTERVAL = 2.0   # seconds between logged moves per player
IDLE_TIMEOUT = 120        # disconnect idle clients after this many seconds
ALLOWED_ACTIONS = {"jump", "shoot", "pickup", "use_item"}

# Fake lab accounts. These are not real passwords. Use any names you like.
ACCOUNTS = {
    "Erwin": "lab-pass-1",
    "Armin": "lab-pass-2",
    "Levi": "lab-pass-3",
    "Mikasa": "lab-pass-4",
    "Eren": "lab-pass-5",
}


class Reporter:
    """Sends events to PlaySentry in the background so gameplay never waits on the API."""

    def __init__(self, url: str, key: str):
        self.url = url
        self.key = key
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self.warned = False

    def emit(self, event_type, ip, username=None, details=None):
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "game_server",
            "event_type": event_type,
            "src_ip": ip,
            "username": username,
            "details": details or {},
        }
        try:
            self.queue.put_nowait(event)
        except asyncio.QueueFull:
            pass  # drop the event rather than slow the game down

    def _post(self, event):
        request = urllib.request.Request(
            self.url,
            data=json.dumps(event).encode(),
            headers={"Content-Type": "application/json", "X-API-Key": self.key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, 0
        except urllib.error.HTTPError as error:
            return error.code, int(error.headers.get("Retry-After", 0))
        except (urllib.error.URLError, TimeoutError):
            return 0, 5

    async def run(self):
        while True:
            event = await self.queue.get()
            status, wait = await asyncio.to_thread(self._post, event)
            if status == 401 and not self.warned:
                print("PlaySentry rejected the API key. Events are being dropped.")
                self.warned = True
            elif status in (0, 429):
                await asyncio.sleep(wait or 1)


class State:
    def __init__(self):
        self.positions = {}
        self.last_move_log = {}


async def handle(reader, writer, state, reporter, allow_ip_override):
    ip = writer.get_extra_info("peername")[0]
    username = None

    async def reply(payload):
        writer.write((json.dumps(payload) + "\n").encode())
        await writer.drain()

    try:
        while True:
            try:
                line = await asyncio.wait_for(reader.readline(), IDLE_TIMEOUT)
            except (asyncio.TimeoutError, ValueError):
                break  # idle too long, or a line that was too big
            if not line:
                break

            try:
                msg = json.loads(line)
                kind = msg["type"]
            except (ValueError, KeyError, TypeError):
                await reply({"ok": False, "error": "bad_message"})
                continue

            if kind == "login":
                if allow_ip_override and "ip" in msg:
                    try:
                        ip = str(ipaddress.ip_address(msg["ip"]))
                    except ValueError:
                        await reply({"ok": False, "error": "bad_ip"})
                        continue
                name, password = msg.get("username"), msg.get("password")
                if not isinstance(name, str) or not isinstance(password, str):
                    await reply({"ok": False, "error": "bad_message"})
                    continue

                expected = ACCOUNTS.get(name)
                if expected is None or not hmac.compare_digest(expected.encode(), password.encode()):
                    reason = "unknown_user" if expected is None else "bad_password"
                    reporter.emit("login_failed", ip, name[:100], {"reason": reason})
                    await reply({"ok": False, "error": "invalid_credentials"})
                    continue

                username = name
                x, y = state.positions.setdefault(name, [MAP_SIZE / 2, MAP_SIZE / 2])
                reporter.emit("login_success", ip, name)
                await reply({"ok": True, "x": x, "y": y})

            elif kind == "move":
                if not username:
                    await reply({"ok": False, "error": "not_logged_in"})
                    continue
                try:
                    x, y = float(msg["x"]), float(msg["y"])
                    if not (math.isfinite(x) and math.isfinite(y)):
                        raise ValueError
                except (KeyError, TypeError, ValueError):
                    await reply({"ok": False, "error": "bad_message"})
                    continue

                x = round(max(0, min(MAP_SIZE, x)), 1)
                y = round(max(0, min(MAP_SIZE, y)), 1)
                state.positions[username] = [x, y]

                now = time.monotonic()
                if now - state.last_move_log.get(username, float("-inf")) >= LOG_MOVE_INTERVAL:
                    state.last_move_log[username] = now
                    reporter.emit("player_move", ip, username, {"x": x, "y": y})
                await reply({"ok": True})

            elif kind == "action":
                if not username:
                    await reply({"ok": False, "error": "not_logged_in"})
                    continue
                action = msg.get("action")
                if action not in ALLOWED_ACTIONS:
                    await reply({"ok": False, "error": "bad_action"})
                    continue
                reporter.emit("player_action", ip, username, {"action": action})
                await reply({"ok": True})

            else:
                await reply({"ok": False, "error": "unknown_type"})
    except ConnectionError:
        pass
    finally:
        writer.close()


async def main():
    parser = argparse.ArgumentParser(description="PlaySentry demo game server")
    parser.add_argument("--key", required=True, help="PlaySentry API key (ps_...)")
    parser.add_argument("--api-url", default="http://localhost:8000/v1/events")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument(
        "--allow-ip-override",
        action="store_true",
        help="LAB ONLY: let clients claim a source IP so bots can simulate different attackers",
    )
    args = parser.parse_args()

    reporter = Reporter(args.api_url, args.key)
    state = State()
    worker = asyncio.create_task(reporter.run())

    server = await asyncio.start_server(
        lambda r, w: handle(r, w, state, reporter, args.allow_ip_override),
        args.host,
        args.port,
        limit=4096,
    )
    print(f"Game server listening on {args.host}:{args.port}")
    async with server:
        try:
            await server.serve_forever()
        finally:
            worker.cancel()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Server stopped.")