"""Sign-in rate limiting with consecutive failures and an exact retry time."""

from collections import deque
import hmac
import math
import threading
import time

from fastapi import HTTPException

from .messages import Message


class LoginLimiter:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.failures = {}
        self.lock = threading.Lock()

    def authenticate(self, ip, candidate, expected):
        with self.lock:
            now = self.clock()
            for key in list(self.failures):
                attempts = self.failures[key]
                while attempts and attempts[0] <= now - 60:
                    attempts.popleft()
                if not attempts:
                    del self.failures[key]
            attempts = self.failures.get(ip)
            if attempts and len(attempts) >= 8:
                seconds = max(1, math.ceil(attempts[0] + 60 - now))
                raise HTTPException(429, Message("login_rate_limit", "Too many sign-in attempts. Try again in {seconds} seconds.", seconds=seconds),
                                    headers={"Retry-After": str(seconds)})
            if ip not in self.failures and len(self.failures) >= 4096:
                raise HTTPException(429, Message("login_overloaded", "Sign-in is busy. Try again in a moment."),
                                    headers={"Retry-After": "60"})
            if not hmac.compare_digest(candidate.encode(), expected.encode()):
                self.failures.setdefault(ip, deque()).append(now)
                raise HTTPException(401, Message("invalid_password", "Incorrect password."))
            # Successful sign-in resets the attempt count.
            self.failures.pop(ip, None)
