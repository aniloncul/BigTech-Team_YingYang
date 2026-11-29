from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import jwt

from app.core.security import validate_e164, validate_german_e164
from app.domain.ports import (
    OutboundCallResult,
    TelephonyProvider,
    VerificationCheckResult,
    VerificationStartResult,
)


class VonageAPIError(RuntimeError):
    """Structured error surfaced when Vonage Voice or Verify API rejects a request."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Vonage API error ({status_code}): {detail}")


def _raise_for_vonage_error(resp: httpx.Response) -> None:
    if not resp.is_error:
        return
    detail = resp.text.strip() or resp.reason_phrase or "Unknown Vonage error"
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            parts = [
                str(payload.get("title") or "").strip(),
                str(payload.get("detail") or "").strip(),
            ]
            invalid = payload.get("invalid_parameters")
            if isinstance(invalid, list) and invalid:
                invalid_text = "; ".join(
                    f"{item.get('name', 'param')}: {item.get('reason', '')}"
                    for item in invalid
                    if isinstance(item, dict)
                )
                if invalid_text:
                    parts.append(invalid_text)
            merged = " — ".join(p for p in parts if p)
            if merged:
                detail = merged
    except Exception:
        pass
    raise VonageAPIError(status_code=resp.status_code, detail=detail)


class VonageEUClient(TelephonyProvider):
    """Vonage EU Voice (`api-eu.vonage.com`) + Verify v2 client with strict +49 E.164 checks."""

    VOICE_BASE_URL = "https://api-eu.vonage.com/v1/calls"
    VERIFY_BASE_URL = "https://api.nexmo.com/v2/verify"

    def __init__(
        self,
        *,
        api_key: str,
        api_secret: str,
        application_id: str,
        private_key_path: str,
        from_number: str,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.api_secret = api_secret
        self.application_id = application_id
        self.private_key_path = private_key_path
        self.from_number = validate_e164(from_number)
        self._client = http_client or httpx.AsyncClient(http2=True, timeout=10.0)
        self._owns_client = http_client is None
        self._private_key_pem: str | None = None

    def _load_private_key(self) -> str:
        if self._private_key_pem is not None:
            return self._private_key_pem
        if not self.private_key_path:
            raise ValueError("VONAGE_PRIVATE_KEY_PATH is required for live Vonage calls")
        key_path = Path(self.private_key_path)
        if not key_path.is_absolute() and not key_path.exists():
            backend_root = Path(__file__).resolve().parents[3]
            candidate = backend_root / key_path
            if candidate.exists():
                key_path = candidate
        self._private_key_pem = key_path.read_text(encoding="utf-8")
        return self._private_key_pem

    def _mint_application_jwt(self) -> str:
        now = datetime.now(UTC)
        payload = {
            "application_id": self.application_id,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=15)).timestamp()),
            "jti": str(uuid.uuid4()),
        }
        return jwt.encode(payload, self._load_private_key(), algorithm="RS256")

    async def create_outbound_call(
        self,
        to_e164: str,
        ncco_ws_url: str,
        event_url: str,
        call_id: str,
    ) -> OutboundCallResult:
        validated_to = validate_e164(to_e164)
        token = self._mint_application_jwt()
        body = {
            "to": [{"type": "phone", "number": validated_to.lstrip("+")}],
            "from": {"type": "phone", "number": self.from_number.lstrip("+")},
            "event_url": [event_url],
            "ncco": [
                {
                    "action": "connect",
                    "from": self.from_number.lstrip("+"),
                    "endpoint": [
                        {
                            "type": "websocket",
                            "uri": ncco_ws_url,
                            "content-type": "audio/l16;rate=16000",
                            "headers": {"call_id": call_id},
                        }
                    ],
                }
            ],
        }
        resp = await self._client.post(
            self.VOICE_BASE_URL,
            json=body,
            headers={"Authorization": f"Bearer {token}"},
        )
        _raise_for_vonage_error(resp)
        data = resp.json()
        return OutboundCallResult(
            vonage_uuid=str(data["uuid"]),
            status=str(data.get("status", "started")),
        )

    async def hangup_call(self, vonage_uuid: str) -> None:
        token = self._mint_application_jwt()
        resp = await self._client.put(
            f"{self.VOICE_BASE_URL}/{vonage_uuid}",
            json={"action": "hangup"},
            headers={"Authorization": f"Bearer {token}"},
        )
        _raise_for_vonage_error(resp)

    async def start_phone_verification(
        self, to_e164: str, brand: str = "Lifeline"
    ) -> VerificationStartResult:
        validated_to = validate_german_e164(to_e164)
        # Vonage Verify v2 expects E.164 digits without a leading '+'.
        vonage_to = validated_to.lstrip("+")
        resp = await self._client.post(
            self.VERIFY_BASE_URL,
            auth=(self.api_key, self.api_secret),
            json={
                "brand": brand,
                "code_length": 6,
                "workflow": [{"channel": "sms", "to": vonage_to}],
                "locale": "de-de",
            },
        )
        _raise_for_vonage_error(resp)
        data = resp.json()
        return VerificationStartResult(
            request_id=str(data["request_id"]),
            status="pending",
        )

    async def check_phone_verification(
        self, request_id: str, code: str
    ) -> VerificationCheckResult:
        resp = await self._client.post(
            f"{self.VERIFY_BASE_URL}/{request_id}",
            auth=(self.api_key, self.api_secret),
            json={"code": code.strip()},
        )
        if resp.status_code == 200:
            return VerificationCheckResult(verified=True, status="completed")
        if resp.status_code in (400, 404, 410):
            return VerificationCheckResult(verified=False, status="rejected")
        _raise_for_vonage_error(resp)
        return VerificationCheckResult(verified=False, status="unknown")

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()
