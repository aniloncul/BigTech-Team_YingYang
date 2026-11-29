from __future__ import annotations

import hashlib
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt

# Strict German E.164 format: +49 followed by area/mobile prefix (1-9) and 6-13 digits.
GERMAN_E164_RE = re.compile(r"^\+49[1-9]\d{6,13}$")
# General E.164 format for outbound Vonage caller IDs (e.g. +49, +48, +44, +31).
GENERAL_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")


def validate_e164(phone_number: str) -> str:
    """Validate general international E.164 phone numbers (+<country><digits>)."""
    normalized = phone_number.strip()
    if not GENERAL_E164_RE.match(normalized):
        raise ValueError("Phone number must be a valid E.164 number (+ followed by 7-15 digits).")
    return normalized


def validate_german_e164(phone_number: str) -> str:
    """Validate strict +49 German E.164 phone numbers."""
    normalized = phone_number.strip()
    if not GERMAN_E164_RE.match(normalized):
        raise ValueError(
            "Phone number must be a valid German E.164 number (+49 followed by 7-14 digits, no leading zero)."
        )
    return normalized


def mask_phone_number(phone_number: str) -> str:
    """Mask middle digits of an E.164 number for safe display and storage."""
    if len(phone_number) <= 6:
        return "***"
    return f"{phone_number[:4]}***{phone_number[-3:]}"


def hash_user_id(user_id: str, salt: str) -> str:
    """Derive a deterministic 16-char salted BLAKE2b pseudonym for ClickHouse telemetry."""
    payload = f"{salt}:{user_id}".encode("utf-8")
    return hashlib.blake2b(payload, digest_size=8).hexdigest()


def create_access_token(
    user_id: str,
    secret: str,
    ttl_seconds: int = 3600,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed HS256 access JWT."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
        "jti": str(uuid.uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, secret, algorithm="HS256")


def create_refresh_token(
    user_id: str,
    secret: str,
    ttl_seconds: int = 60 * 60 * 24 * 30,
) -> str:
    """Create a signed HS256 refresh JWT."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user_id,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_token(token: str, secret: str, expected_type: str | None = None) -> dict[str, Any]:
    """Decode and validate an HS256 JWT token."""
    try:
        claims = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise ValueError(f"Invalid or expired token: {exc}") from exc

    if expected_type and claims.get("type") != expected_type:
        raise ValueError(f"Unexpected token type: expected '{expected_type}'")
    if not claims.get("sub"):
        raise ValueError("Token missing subject ('sub')")
    return claims


async def verify_google_id_token(
    id_token: str,
    expected_client_id: str = "",
    http_client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Verify a Google ID token via Google's tokeninfo endpoint."""
    if not id_token.strip():
        raise ValueError("Missing Google ID token")

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=5.0)
    try:
        resp = await client.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": id_token},
        )
        if resp.status_code != 200:
            raise ValueError("Google ID token verification failed")
        data = resp.json()
    finally:
        if owns_client:
            await client.aclose()

    if expected_client_id and data.get("aud") != expected_client_id:
        raise ValueError("Google ID token audience mismatch")
    if not data.get("sub"):
        raise ValueError("Google ID token missing subject")
    email_verified = str(data.get("email_verified", "")).lower()
    if email_verified not in ("true", "1"):
        raise ValueError("Google account email is not verified")
    return data


def verify_vonage_webhook_jwt(
    authorization_header: str | None,
    signature_secret: str,
) -> dict[str, Any] | None:
    """Verify Vonage HS256 webhook Bearer JWT when signature secret is configured."""
    if not signature_secret.strip():
        return None
    if not authorization_header or not authorization_header.lower().startswith("bearer "):
        raise ValueError("Missing Vonage webhook Bearer token")
    token = authorization_header.split(" ", 1)[1].strip()
    try:
        return jwt.decode(token, signature_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise ValueError(f"Invalid Vonage webhook signature: {exc}") from exc
