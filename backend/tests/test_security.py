"""Tests for password hashing and JWT token round-trip."""
import datetime as dt

import jwt

from app.security import hash_password, verify_password, ALGORITHM


class TestPasswordHashing:
    def test_hash_and_verify(self):
        pw = "test-password-123"
        hashed = hash_password(pw)
        assert hashed != pw
        assert verify_password(pw, hashed)

    def test_wrong_password_rejected(self):
        hashed = hash_password("correct")
        assert not verify_password("wrong", hashed)

    def test_long_password_truncated_to_72_bytes(self):
        long_pw = "a" * 100
        hashed = hash_password(long_pw)
        assert verify_password(long_pw, hashed)

    def test_invalid_hash_returns_false(self):
        assert not verify_password("anything", "not-a-bcrypt-hash")


class TestJWT:
    def test_round_trip(self):
        secret = "test-secret"
        now = dt.datetime.now(dt.timezone.utc)
        payload = {
            "sub": "42",
            "username": "alice",
            "is_admin": True,
            "iat": now,
            "exp": now + dt.timedelta(hours=1),
        }
        token = jwt.encode(payload, secret, algorithm=ALGORITHM)
        decoded = jwt.decode(token, secret, algorithms=[ALGORITHM])
        assert decoded["sub"] == "42"
        assert decoded["username"] == "alice"
        assert decoded["is_admin"] is True

    def test_expired_token_rejected(self):
        secret = "test-secret"
        past = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=2)
        payload = {"sub": "1", "iat": past, "exp": past + dt.timedelta(seconds=1)}
        token = jwt.encode(payload, secret, algorithm=ALGORITHM)
        try:
            jwt.decode(token, secret, algorithms=[ALGORITHM])
            assert False, "Should have raised ExpiredSignatureError"
        except jwt.ExpiredSignatureError:
            pass

    def test_wrong_secret_rejected(self):
        token = jwt.encode({"sub": "1"}, "secret-a", algorithm=ALGORITHM)
        try:
            jwt.decode(token, "secret-b", algorithms=[ALGORITHM])
            assert False, "Should have raised InvalidSignatureError"
        except jwt.InvalidSignatureError:
            pass
