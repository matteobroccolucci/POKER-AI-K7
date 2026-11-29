import json
from decimal import Decimal
from http.client import HTTPConnection
from threading import Thread

import pytest

from simulation.holdem import PlayerSpec
from training.human_vs_ai import HumanVsAITable
from training.web_app import PAGE, create_server, snapshot_payload


def _table():
    return HumanVsAITable(
        [PlayerSpec("hero", 100), PlayerSpec("bot", 100, "tight")],
        "hero", seed=3,
    )


def test_snapshot_payload_masks_opponent_cards_and_serializes_decimals():
    payload = snapshot_payload(_table().snapshot())
    assert payload["pot"] == "1.5"
    assert payload["seats"][0]["hole_cards"] is not None
    assert payload["seats"][1]["hole_cards"] is None
    json.dumps(payload)


def test_page_contains_action_controls_and_no_external_assets():
    assert "Fold" in PAGE and "Check" in PAGE and "Call" in PAGE
    assert "Punta" in PAGE and "Rilancia" in PAGE and "All-in" in PAGE
    assert "request('/api/action'" in PAGE
    assert "https://" not in PAGE
    assert "<script" in PAGE


def test_server_is_localhost_only_and_validates_port():
    with pytest.raises(ValueError, match="localhost"):
        create_server(_table(), host="0.0.0.0")
    with pytest.raises(ValueError, match="port"):
        create_server(_table(), port=-1)


def test_http_api_serves_page_state_and_action_endpoint():
    server = create_server(_table(), port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        conn = HTTPConnection("127.0.0.1", port, timeout=3)
        conn.request("GET", "/")
        response = conn.getresponse()
        assert response.status == 200
        assert "Human vs AI" in response.read().decode()
        conn.request("GET", "/api/state")
        response = conn.getresponse()
        state = json.loads(response.read())
        assert response.status == 200
        assert state["current_actor"] == "hero"
        conn.request("POST", "/api/action", body=json.dumps({"action": "call"}),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        updated = json.loads(response.read())
        assert response.status == 200
        assert updated["hand_id"] == 1
        conn.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_http_api_rejects_bad_action_and_unknown_path():
    server = create_server(_table(), port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        conn = HTTPConnection("127.0.0.1", server.server_address[1], timeout=3)
        conn.request("POST", "/api/action", body=json.dumps({"action": "cheat"}),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        payload = json.loads(response.read())
        assert response.status == 400
        assert "not legal" in payload["error"] or "unsupported" in payload["error"]
        conn.request("GET", "/missing")
        response = conn.getresponse()
        assert response.status == 404
        conn.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
