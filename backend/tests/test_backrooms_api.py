from __future__ import annotations

import json
import time

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _dev_headers(client: TestClient, email: str = "backrooms@lifeline.de") -> dict[str, str]:
    resp = client.post("/v1/auth/dev", json={"email": email, "display_name": "Backrooms User"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_backrooms_direct_phone_callers_crud_and_voice_preview(test_settings: Settings) -> None:
    with TestClient(create_app(test_settings)) as client:
        headers = _dev_headers(client, email="callers@backrooms.dev")

        # 1. Screen 01 & 06: Direct international E.164 phone registration.
        bad = client.put("/v1/me/phone", headers=headers, json={"phone_number": "123"})
        assert bad.status_code == 422

        ok_phone = client.put("/v1/me/phone", headers=headers, json={"phone_number": "+905321234567"})
        assert ok_phone.status_code == 200
        assert ok_phone.json()["verified_phone"] == "+905321234567"
        assert ok_phone.json()["caller_from_number"] == test_settings.vonage_from_number

        me_resp = client.get("/v1/me", headers=headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["caller_from_number"] == test_settings.vonage_from_number

        # 2. Screen 02: Seeded 4 Figma default callers returned on first GET.
        seeded = client.get("/v1/callers", headers=headers)
        assert seeded.status_code == 200
        names = [c["name"] for c in seeded.json()]
        assert names == ["MOM", "CHLOE (ROOMMATE)", "MARCUS (BOSS)", "DAVE (DELIVERY)"]

        # 3. Screen 03: Create custom caller, update it, and delete it.
        created = client.post(
            "/v1/callers",
            headers=headers,
            json={
                "name": "Sam (Best Friend)",
                "gender": "MALE",
                "age": "20S",
                "voice": "PANICKED",
                "motivation": "Tell me your car just broke down two blocks away in the rain.",
            },
        )
        assert created.status_code == 201
        caller_id = created.json()["id"]
        assert created.json()["voice"] == "PANICKED"

        updated = client.put(
            f"/v1/callers/{caller_id}",
            headers=headers,
            json={"voice": "FRANTIC", "motivation": "Car stalled right outside — need jumper cables!"},
        )
        assert updated.status_code == 200
        assert updated.json()["voice"] == "FRANTIC"
        assert "jumper cables" in updated.json()["motivation"]

        # 4. Screen 03: Voice preview returns valid RIFF/WAVE PCM audio.
        preview = client.post(
            "/v1/voices/preview",
            headers=headers,
            json={"voice": "PANICKED", "gender": "MALE", "age": "20S", "language": "en"},
        )
        assert preview.status_code == 200
        assert preview.headers["content-type"].startswith("audio/wav")
        assert preview.content[:4] == b"RIFF"
        assert preview.content[8:12] == b"WAVE"
        assert len(preview.content) > 100

        deleted = client.delete(f"/v1/callers/{caller_id}", headers=headers)
        assert deleted.status_code == 200
        assert deleted.json() == {"deleted": True, "id": caller_id}


def test_backrooms_schedule_countdown_cancel_and_ws_voice(test_settings: Settings) -> None:
    with TestClient(create_app(test_settings)) as client:
        headers = _dev_headers(client, email="calls@backrooms.dev")

        # Schedule a 30-min (1800s) call and abort it before ring.
        delayed = client.post(
            "/v1/calls/backrooms",
            headers=headers,
            json={
                "caller_name": "CHLOE (ROOMMATE)",
                "gender": "FEMALE",
                "age": "20S",
                "voice": "PANICKED",
                "motivation": "Locked myself out in pajamas with melting groceries",
                "delay_seconds": 1800,
                "target_phone": "+491701234567",
            },
        )
        assert delayed.status_code == 201
        d_json = delayed.json()
        assert d_json["delay_seconds"] == 1800
        assert d_json["caller_name"] == "CHLOE (ROOMMATE)"
        assert d_json["caller_voice"] == "PANICKED"
        assert d_json["caller_from_number"] == test_settings.vonage_from_number

        aborted = client.post(f"/v1/calls/{d_json['id']}/cancel", headers=headers)
        assert aborted.status_code == 200
        assert aborted.json()["status"] == "cancelled"

        # Immediate Backrooms call flows through WebSocket voice session with custom caller persona.
        live_call = client.post(
            "/v1/calls/backrooms",
            headers=headers,
            json={
                "caller_name": "Sam (Best Friend)",
                "gender": "MALE",
                "age": "20S",
                "voice": "RUSHED",
                "motivation": "My car died two blocks away in the pouring rain.",
                "delay_seconds": 0,
                "target_phone": "+14155551234",
            },
        )
        assert live_call.status_code == 201
        call_id = live_call.json()["id"]

        with client.websocket_connect(f"/v1/voice/ws/{call_id}") as ws:
            frame = ws.receive_bytes()
            assert len(frame) == 640
            ws.send_text(json.dumps({"event": "websocket:cleared"}))
            ws.close()

        for _ in range(50):
            st = client.get(f"/v1/calls/{call_id}", headers=headers).json()["status"]
            if st == "completed":
                break
            time.sleep(0.02)
        assert st == "completed"
