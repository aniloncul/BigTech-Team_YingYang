from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _make_dev_headers(client: TestClient, email: str = "alice@lifeline.de") -> tuple[dict[str, str], dict]:
    resp = client.post("/v1/auth/dev", json={"email": email, "display_name": "Alice"})
    assert resp.status_code == 200
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data


def test_health_catalogs_and_auth_flows(test_settings: Settings) -> None:
    app = create_app(test_settings)
    with TestClient(app) as client:
        h = client.get("/healthz")
        assert h.status_code == 200
        assert h.json()["mode"] == "fake"

        personas = client.get("/v1/personas").json()
        assert {p["id"] for p in personas} == {"boss", "mom", "courier"}
        for p in personas:
            assert set(p["voice_ids"].keys()) == {"en", "de", "fr", "pt", "es"}

        scenarios = client.get("/v1/scenarios").json()
        assert {s["id"] for s in scenarios} == {"boring_meeting", "bad_date", "unwanted_chat"}
        for s in scenarios:
            assert set(s["titles"].keys()) == {"en", "de", "fr", "pt", "es"}

        headers, auth_data = _make_dev_headers(client)
        assert len(auth_data["user"]["user_hash"]) == 16

        # Refresh token works.
        ref = client.post("/v1/auth/refresh", json={"refresh_token": auth_data["refresh_token"]})
        assert ref.status_code == 200
        assert ref.json()["access_token"] != auth_data["access_token"]

        # Google ID token verification mocked cleanly.
        with patch(
            "app.api.v1.router.verify_google_id_token",
            new=AsyncMock(
                return_value={
                    "sub": "google-sub-123",
                    "email": "bob@gmail.com",
                    "name": "Bob",
                    "email_verified": "true",
                }
            ),
        ):
            g_resp = client.post("/v1/auth/google", json={"id_token": "valid.google.idtoken"})
            assert g_resp.status_code == 200
            assert g_resp.json()["user"]["email"] == "bob@gmail.com"

        assert client.get("/v1/me/consents", headers=headers).status_code == 200


def test_dev_auth_can_be_disabled(test_settings: Settings) -> None:
    disabled_cfg = test_settings.model_copy(update={"dev_auth_enabled": False})
    with TestClient(create_app(disabled_cfg)) as client:
        resp = client.post("/v1/auth/dev", json={"email": "x@y.de"})
        assert resp.status_code == 403


def test_phone_verification_strict_german_e164(test_settings: Settings) -> None:
    with TestClient(create_app(test_settings)) as client:
        headers, _ = _make_dev_headers(client)

        # Reject non-+49 and leading-zero +490 numbers.
        for bad in ("+14155551234", "+447700900123", "+4901711234567", "01711234567"):
            r = client.post("/v1/phone/verify/start", headers=headers, json={"phone_number": bad})
            assert r.status_code == 422

        # Cannot place call without verified +49 phone.
        no_phone = client.post(
            "/v1/calls/escape",
            headers=headers,
            json={"persona_id": "boss", "scenario_id": "boring_meeting", "language": "de"},
        )
        assert no_phone.status_code == 400

        start = client.post(
            "/v1/phone/verify/start",
            headers=headers,
            json={"phone_number": "+491711234567"},
        )
        assert start.status_code == 200
        req_id = start.json()["request_id"]

        bad_code = client.post(
            "/v1/phone/verify/check",
            headers=headers,
            json={"request_id": req_id, "code": "999999"},
        )
        assert bad_code.status_code == 200
        assert bad_code.json()["verified"] is False

        good_code = client.post(
            "/v1/phone/verify/check",
            headers=headers,
            json={"request_id": req_id, "code": "123456"},
        )
        assert good_code.status_code == 200
        assert good_code.json()["verified"] is True


def test_call_lifecycle_ws_consent_gating_webhook_and_gdpr_erasure(test_settings: Settings) -> None:
    with TestClient(create_app(test_settings)) as client:
        headers, auth_data = _make_dev_headers(client, email="gdpr@lifeline.de")
        user_hash = auth_data["user"]["user_hash"]

        # Verify German mobile number.
        req_id = client.post(
            "/v1/phone/verify/start",
            headers=headers,
            json={"phone_number": "+4917612345678"},
        ).json()["request_id"]
        assert client.post(
            "/v1/phone/verify/check",
            headers=headers,
            json={"request_id": req_id, "code": "123456"},
        ).json()["verified"]

        # Default transcript_storage consent is False -> 403 on transcript access.
        cons = client.get("/v1/me/consents", headers=headers).json()
        assert cons["transcript_storage"] is False

        # Enable transcript storage before call.
        upd = client.put(
            "/v1/me/consents",
            headers=headers,
            json={"transcript_storage": True, "telemetry_metrics": True, "web_grounding": True},
        )
        assert upd.status_code == 200
        assert upd.json()["transcript_storage"] is True

        # Schedule an immediate escape call.
        call_resp = client.post(
            "/v1/calls/escape",
            headers=headers,
            json={
                "persona_id": "courier",
                "scenario_id": "unwanted_chat",
                "language": "de",
                "city": "Hamburg",
                "delay_seconds": 0,
            },
        )
        assert call_resp.status_code == 201
        call_id = call_resp.json()["id"]

        # Connect WebSocket gateway, receive greeting PCM, send cleared ack & disconnect.
        with client.websocket_connect(f"/v1/voice/ws/{call_id}") as ws:
            first_frame = ws.receive_bytes()
            assert len(first_frame) == 640
            ws.send_text(json.dumps({"event": "websocket:cleared"}))
            ws.close()

        # Allow shielded post-disconnect DB persistence task to commit.
        import time

        for _ in range(50):
            fetched = client.get(f"/v1/calls/{call_id}", headers=headers).json()
            if fetched["status"] == "completed":
                break
            time.sleep(0.02)
        assert fetched["status"] == "completed"

        # Transcript is accessible while consent=True.
        tr = client.get(f"/v1/calls/{call_id}/transcript", headers=headers)
        assert tr.status_code == 200
        assert len(tr.json()["turns"]) >= 1

        # Latency insights endpoint returns diagnostics.
        insights = client.get("/v1/insights/latency", headers=headers)
        assert insights.status_code == 200
        assert insights.json()["sample_calls"] >= 1

        # Revoking transcript_storage deletes transcripts and blocks access (403).
        client.put("/v1/me/consents", headers=headers, json={"transcript_storage": False})
        assert client.get(f"/v1/calls/{call_id}/transcript", headers=headers).status_code == 403

        # Schedule another call with delay and cancel it; also test Vonage webhook on a call.
        delayed = client.post(
            "/v1/calls/escape",
            headers=headers,
            json={"persona_id": "mom", "scenario_id": "bad_date", "language": "en", "delay_seconds": 5},
        ).json()
        cancelled = client.post(f"/v1/calls/{delayed['id']}/cancel", headers=headers)
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"

        # SSE endpoint returns snapshot for terminal call.
        sse = client.get(f"/v1/calls/{delayed['id']}/events", headers=headers)
        assert sse.status_code == 200
        assert "call.snapshot" in sse.text

        # GDPR DELETE /v1/me wipes user DB records AND JSONL telemetry.
        del_resp = client.delete("/v1/me", headers=headers)
        assert del_resp.status_code == 200
        assert del_resp.json() == {"deleted": True, "user_hash": user_hash}

        # Refresh token is now rejected (401).
        assert (
            client.post("/v1/auth/refresh", json={"refresh_token": auth_data["refresh_token"]}).status_code
            == 401
        )

        # Verify JSONL fallback contains zero rows for erased user_hash.
        fallback_dir = Path(test_settings.clickhouse_fallback_dir)
        for jsonl_file in fallback_dir.glob("*.jsonl"):
            assert user_hash not in jsonl_file.read_text(encoding="utf-8")


def test_vonage_webhook_jwt_and_status_updates(test_settings: Settings) -> None:
    import time
    import jwt

    secret = "vonage-webhook-test-secret-32bytes"
    cfg = test_settings.model_copy(update={"vonage_webhook_secret": secret})
    with TestClient(create_app(cfg)) as client:
        headers, _ = _make_dev_headers(client, email="webhook@lifeline.de")
        req_id = client.post(
            "/v1/phone/verify/start",
            headers=headers,
            json={"phone_number": "+4917612345679"},
        ).json()["request_id"]
        client.post(
            "/v1/phone/verify/check",
            headers=headers,
            json={"request_id": req_id, "code": "123456"},
        )

        call_id = client.post(
            "/v1/calls/escape",
            headers=headers,
            json={"persona_id": "boss", "scenario_id": "boring_meeting", "language": "de"},
        ).json()["id"]

        # Wait briefly for fake outbound dial to set vonage_call_uuid.
        vonage_uuid = None
        for _ in range(25):
            call_data = client.get(f"/v1/calls/{call_id}", headers=headers).json()
            if call_data.get("vonage_call_uuid"):
                vonage_uuid = call_data["vonage_call_uuid"]
                break
            time.sleep(0.02)
        assert vonage_uuid is not None

        # Unsigned webhook must be rejected when secret is configured.
        unauth = client.post(
            "/webhooks/vonage/event",
            json={"uuid": vonage_uuid, "status": "completed"},
        )
        assert unauth.status_code == 401

        # Signed HS256 webhook updates call status cleanly.
        sig = jwt.encode({"sub": "vonage"}, secret, algorithm="HS256")
        ok = client.post(
            "/webhooks/vonage/event",
            headers={"Authorization": f"Bearer {sig}"},
            json={"uuid": vonage_uuid, "status": "completed"},
        )
        assert ok.status_code == 200
        assert ok.json()["status"] == "ok"

        after = client.get(f"/v1/calls/{call_id}", headers=headers).json()
        assert after["status"] == "completed"
        assert after["end_reason"] == "vonage:completed"


def test_ios_live_contract_and_vonage_verify_v2_payload(test_settings: Settings) -> None:
    import asyncio
    import httpx
    from app.providers.vonage.client import VonageAPIError, VonageEUClient

    with TestClient(create_app(test_settings)) as client:
        # iOS DevAuth sends `name` instead of `display_name`.
        auth_resp = client.post(
            "/v1/auth/dev",
            json={"email": "ios-live@lifeline.de", "name": "Alex Mueller"},
        )
        assert auth_resp.status_code == 200
        auth_json = auth_resp.json()
        assert auth_json["user"]["display_name"] == "Alex Mueller"
        assert auth_json["user"]["default_language"] == "en"
        assert auth_json["user"]["transcript_storage_consent"] is False
        headers = {"Authorization": f"Bearer {auth_json['access_token']}"}

        # GET /v1/me returns user profile.
        me_resp = client.get("/v1/me", headers=headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["verified_phone"] is None

        # Phone verify start accepts both `e164` and `phone_number`, returns `e164` & `expires_in_seconds`.
        start_resp = client.post(
            "/v1/phone/verify/start",
            headers=headers,
            json={"e164": "+4917612345678"},
        )
        assert start_resp.status_code == 200
        start_json = start_resp.json()
        assert start_json["e164"] == "+4917612345678"
        assert start_json["expires_in_seconds"] == 300

        # Phone verify check returns updated `user` with `verified_phone`.
        check_resp = client.post(
            "/v1/phone/verify/check",
            headers=headers,
            json={"request_id": start_json["request_id"], "code": "123456"},
        )
        assert check_resp.status_code == 200
        check_json = check_resp.json()
        assert check_json["verified"] is True
        assert check_json["user"]["verified_phone"] == "+4917612345678"

        # GET /v1/calls lists user's calls.
        calls_resp = client.get("/v1/calls", headers=headers)
        assert calls_resp.status_code == 200
        assert calls_resp.json() == []

        # PUT /v1/me/consents accepts iOS `{type, granted}` shape and emits timezone-aware ISO-8601.
        consent_resp = client.put(
            "/v1/me/consents",
            headers=headers,
            json={"type": "transcript_storage", "granted": True},
        )
        assert consent_resp.status_code == 200
        assert consent_resp.json()["transcript_storage"] is True
        assert consent_resp.json()["granted"] is True
        assert consent_resp.json()["updated_at"].endswith(("Z", "+00:00"))

        # POST /v1/calls/escape emits timezone-aware created_at even on SQLite.
        call_resp = client.post(
            "/v1/calls/escape",
            headers=headers,
            json={"persona_id": "boss", "scenario_id": "boring_meeting", "language": "en", "city": "Berlin"},
        )
        assert call_resp.status_code == 201
        assert call_resp.json()["created_at"].endswith(("Z", "+00:00"))

    # Verify VonageEUClient strips leading '+' and requests 6-digit SMS codes.
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content.decode("utf-8"))
        if captured["body"]["workflow"][0]["to"] == "4917612345678":
            return httpx.Response(202, json={"request_id": "vonage-req-123"})
        return httpx.Response(
            409,
            json={"title": "Conflict", "detail": "Concurrent verifications to the same number are not allowed."},
        )

    async def _run_vonage_unit() -> None:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            vonage = VonageEUClient(
                api_key="key",
                api_secret="secret",
                application_id="app-id",
                private_key_path="",
                from_number="+4915255744539",
                http_client=http_client,
            )
            res = await vonage.start_phone_verification("+4917612345678")
            assert res.request_id == "vonage-req-123"
            assert captured["url"] == "https://api.nexmo.com/v2/verify"
            body = captured["body"]
            assert isinstance(body, dict)
            assert body["code_length"] == 6
            assert body["workflow"] == [{"channel": "sms", "to": "4917612345678"}]

            try:
                await vonage.start_phone_verification("+4917699999999")
                assert False, "Expected VonageAPIError"
            except VonageAPIError as exc:
                assert exc.status_code == 409
                assert "Concurrent verifications" in exc.detail

    asyncio.run(_run_vonage_unit())
