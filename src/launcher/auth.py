"""Kirjautumisen yritysraja: peräkkäiset virheet ja tarkka odotusaika."""

from collections import deque
import hmac
import math
import threading
import time

from fastapi import HTTPException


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
                raise HTTPException(429, f"Liian monta kirjautumisyritystä. Odota {seconds} sekuntia.",
                                    headers={"Retry-After": str(seconds)})
            if ip not in self.failures and len(self.failures) >= 4096:
                raise HTTPException(429, "Kirjautuminen on ruuhkautunut. Yritä hetken kuluttua.",
                                    headers={"Retry-After": "60"})
            if not hmac.compare_digest(candidate.encode(), expected.encode()):
                self.failures.setdefault(ip, deque()).append(now)
                raise HTTPException(401, "Virheellinen salasana.")
            # Onnistunut kirjautuminen aloittaa uuden yritysjakson.
            self.failures.pop(ip, None)
