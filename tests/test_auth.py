import pytest
from fastapi import HTTPException

from launcher.auth import LoginLimiter


def fail(limiter, ip="client"):
    with pytest.raises(HTTPException) as error:
        limiter.authenticate(ip, "wrong", "correct")
    return error.value


def test_first_login_is_never_rate_limited():
    limiter = LoginLimiter()
    limiter.authenticate("client", "correct", "correct")
    assert not limiter.failures
    assert fail(limiter).status_code == 401


def test_success_resets_previous_failed_attempts():
    limiter = LoginLimiter()
    for _ in range(7):
        assert fail(limiter).status_code == 401
    limiter.authenticate("client", "correct", "correct")
    for _ in range(8):
        assert fail(limiter).status_code == 401
    assert fail(limiter).status_code == 429


def test_lock_expires_and_gives_actual_remaining_seconds():
    now = [100.0]
    limiter = LoginLimiter(clock=lambda: now[0])
    for _ in range(8):
        fail(limiter)
    now[0] = 142.5
    error = fail(limiter)
    assert error.status_code == 429
    assert error.headers["Retry-After"] == "18"
    # Lukituksen aikaiset pyynnöt eivät pidennä lukkoa.
    now[0] = 160.0
    limiter.authenticate("client", "correct", "correct")
    assert not limiter.failures


def test_one_client_lock_does_not_block_another_client():
    limiter = LoginLimiter()
    for _ in range(8):
        fail(limiter, ip="first")
    assert fail(limiter, ip="first").status_code == 429
    limiter.authenticate("second", "correct", "correct")
