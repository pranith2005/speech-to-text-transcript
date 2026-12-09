import uuid
from datetime import datetime, timedelta, timezone

import pytest


@pytest.mark.asyncio
async def test_health_endpoint(client):
    res = await client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["provider"] in ("gemini", "whisper")


@pytest.mark.asyncio
async def test_crud_transcription_lifecycle(client):
    # Create Hinglish transcript
    create_payload = {
        "title": "Sprint Review",
        "text": "आज का deployment बहुत smooth था",
        "duration_seconds": 14.5,
        "provider": "gemini",
    }
    create_res = await client.post("/api/transcriptions", json=create_payload)
    assert create_res.status_code == 201
    created = create_res.json()
    tx_id = created["id"]
    assert created["title"] == "Sprint Review"
    assert created["languages"] == ["hi", "en"]
    assert created["duration_seconds"] == 14.5

    # Read single
    get_res = await client.get(f"/api/transcriptions/{tx_id}")
    assert get_res.status_code == 200
    assert get_res.json()["text"] == create_payload["text"]

    # Update inline
    update_res = await client.put(
        f"/api/transcriptions/{tx_id}",
        json={"title": "Updated Review", "text": "Only English text now"},
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["title"] == "Updated Review"
    assert updated["languages"] == ["en"]

    # Delete
    del_res = await client.delete(f"/api/transcriptions/{tx_id}")
    assert del_res.status_code == 204

    # Verify 404 after delete
    not_found = await client.get(f"/api/transcriptions/{tx_id}")
    assert not_found.status_code == 404


@pytest.mark.asyncio
async def test_list_pagination_search_and_filters(client):
    await client.post(
        "/api/transcriptions",
        json={"title": "Hindi Only", "text": "नमस्ते दुनिया", "provider": "manual"},
    )
    await client.post(
        "/api/transcriptions",
        json={"title": "English Only", "text": "Hello world meeting", "provider": "manual"},
    )
    await client.post(
        "/api/transcriptions",
        json={"title": "Hinglish Mix", "text": "मेरा project ready है", "provider": "gemini"},
    )

    # Search
    search_res = await client.get("/api/transcriptions", params={"search": "project"})
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    assert search_res.json()["items"][0]["title"] == "Hinglish Mix"

    # Language filter (hi)
    hi_res = await client.get("/api/transcriptions", params={"language": "hi"})
    assert hi_res.status_code == 200
    assert hi_res.json()["total"] == 2

    # Pagination
    page_res = await client.get(
        "/api/transcriptions", params={"page": 1, "page_size": 2}
    )
    assert page_res.status_code == 200
    body = page_res.json()
    assert len(body["items"]) == 2
    assert body["total"] == 3
    assert body["total_pages"] == 2


@pytest.mark.asyncio
async def test_validation_and_not_found_errors(client):
    bad_res = await client.post(
        "/api/transcriptions",
        json={"title": "Empty text", "text": "   "},
    )
    assert bad_res.status_code == 422

    missing_id = str(uuid.uuid4())
    assert (await client.get(f"/api/transcriptions/{missing_id}")).status_code == 404
    assert (
        await client.put(f"/api/transcriptions/{missing_id}", json={"title": "X"})
    ).status_code == 404
    assert (await client.delete(f"/api/transcriptions/{missing_id}")).status_code == 404

    # Invalid UUID and query/body validation
    assert (await client.get("/api/transcriptions/not-a-uuid")).status_code == 422
    assert (
        await client.get("/api/transcriptions", params={"page": 0})
    ).status_code == 422
    assert (
        await client.post(
            "/api/transcriptions",
            json={"title": "Neg duration", "text": "Hello", "duration_seconds": -1},
        )
    ).status_code == 422


@pytest.mark.asyncio
async def test_partial_title_update_preserves_text_and_date_filter(client):
    create_res = await client.post(
        "/api/transcriptions",
        json={
            "title": "Initial Title",
            "text": "मेरा status update",
            "duration_seconds": 8.0,
            "provider": "gemini",
        },
    )
    assert create_res.status_code == 201
    tx = create_res.json()

    # Partial update of title only should keep text and detected languages intact
    put_res = await client.put(
        f"/api/transcriptions/{tx['id']}",
        json={"title": "Renamed Title"},
    )
    assert put_res.status_code == 200
    updated = put_res.json()
    assert updated["title"] == "Renamed Title"
    assert updated["text"] == "मेरा status update"
    assert updated["languages"] == ["hi", "en"]

    # Date filter: future window returns 0, current window returns 1
    future_from = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    empty_res = await client.get(
        "/api/transcriptions", params={"date_from": future_from}
    )
    assert empty_res.status_code == 200
    assert empty_res.json()["total"] == 0

    past_from = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    match_res = await client.get(
        "/api/transcriptions", params={"date_from": past_from, "search": "Renamed"}
    )
    assert match_res.status_code == 200
    assert match_res.json()["total"] == 1
