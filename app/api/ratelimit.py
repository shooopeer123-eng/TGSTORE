"""Minimal in-process rate limiter (TZ §62-64: rate limiting is baseline hygiene,
not a feature to defer). Good enough for a single-container MVP deployment;
if the API ever scales to multiple replicas, move this to Redis.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class RateLimiter:
    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and now - hits[0] > self.window_seconds:
            hits.popleft()
        if len(hits) >= self.max_requests:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests")
        hits.append(now)


webhook_limiter = RateLimiter(max_requests=60, window_seconds=60)


def limit_webhook(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    webhook_limiter.check(client_ip)
