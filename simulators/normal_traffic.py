import argparse
import json
import random
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone

PLAYERS = {
    "Erwin": "203.0.113.10",
    "Armin": "203.0.113.11",
    "Levi": "198.51.100.20",
    "Mikasa": "198.51.100.21",
    "Eren": "192.0.2.30",
}

positions = {name: [random.randint(0, 500), random.randint(0, 500)] for name in PLAYERS}


def make_event():
    player = random.choice(list(PLAYERS))
    ip = PLAYERS[player]
    kind = random.choices(
        ["player_move", "player_action", "login_success", "login_failed"],
        weights=[60, 25, 10, 5],
    )[0]

    details = {}
    if kind == "player_move":
        pos = positions[player]
        pos[0] = max(0, min(1000, pos[0] + random.randint(-5, 5)))
        pos[1] = max(0, min(1000, pos[1] + random.randint(-5, 5)))
        details = {"x": pos[0], "y": pos[1]}
    elif kind == "player_action":
        details = {"action": random.choice(["jump", "shoot", "pickup", "use_item"])}
    elif kind == "login_failed":
        details = {"reason": "bad_password"}

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "game_server",
        "event_type": kind,
        "src_ip": ip,
        "username": player,
        "details": details,
    }


def send(url, key, event):
    request = urllib.request.Request(
        url,
        data=json.dumps(event).encode(),
        headers={"Content-Type": "application/json", "X-API-Key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, 0
    except urllib.error.HTTPError as error:
        return error.code, int(error.headers.get("Retry-After", 0))


def main():
    parser = argparse.ArgumentParser(description="Send normal game events to PlaySentry")
    parser.add_argument("--key", required=True, help="API key (ps_...)")
    parser.add_argument("--url", default="http://localhost:8000/v1/events")
    parser.add_argument("--rate", type=float, default=1.0, help="events per second")
    parser.add_argument("--duration", type=int, default=60, help="seconds to run")
    args = parser.parse_args()

    counts = Counter()
    end = time.time() + args.duration
    while time.time() < end:
        status, retry_after = send(args.url, args.key, make_event())
        counts[status] += 1
        if status == 401:
            print("Invalid API key. Stopping.")
            break
        if status == 429:
            time.sleep(retry_after)
        else:
            time.sleep(1 / args.rate)

    print(f"Done. Responses: {dict(counts)}")


if __name__ == "__main__":
    main()