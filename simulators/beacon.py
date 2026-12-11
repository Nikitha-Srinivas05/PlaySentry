import argparse
import json
import random
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone


def send(url, key, event):
    request = urllib.request.Request(
        url,
        data=json.dumps(event).encode(),
        headers={"Content-Type": "application/json", "X-API-Key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def main():
    parser = argparse.ArgumentParser(description="Simulate a malware beacon (backdated events)")
    parser.add_argument("--key", required=True, help="API key (ps_...)")
    parser.add_argument("--url", default="http://localhost:8000/v1/events")
    parser.add_argument("--src-ip", default="198.51.100.55")
    parser.add_argument("--dst", default="c2.example.com")
    parser.add_argument("--count", type=int, default=12)
    parser.add_argument("--interval", type=float, default=60, help="seconds between beacons")
    parser.add_argument("--jitter", type=float, default=0.1, help="0.1 = +/-10% random variation")
    args = parser.parse_args()

    timestamp = datetime.now(timezone.utc) - timedelta(seconds=args.interval * args.count)
    codes = []
    for _ in range(args.count):
        event = {
            "timestamp": timestamp.isoformat(),
            "source": "agent",
            "event_type": "outbound_connection",
            "src_ip": args.src_ip,
            "details": {"dst_host": args.dst, "dst_port": 443},
        }
        codes.append(send(args.url, args.key, event))
        timestamp += timedelta(seconds=args.interval * random.uniform(1 - args.jitter, 1 + args.jitter))

    print(f"Sent {args.count} beacons. Responses: {codes}")


if __name__ == "__main__":
    main()