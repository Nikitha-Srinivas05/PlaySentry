import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, status

from app.models import ApiKey
from app.security import require_api_key

MAX_REQUESTS = 100
WINDOW_SECONDS = 60

_hits: dict[int, deque] = defaultdict(deque)


def rate_limit(api_key: ApiKey = Depends(require_api_key)) -> ApiKey:
    now = time.monotonic()
    hits = _hits[api_key.id]

    while hits and now - hits[0] > WINDOW_SECONDS:
        hits.popleft()

    if len(hits) >= MAX_REQUESTS:
        retry_after = int(WINDOW_SECONDS - (now - hits[0])) + 1
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )

    hits.append(now)
    return api_key