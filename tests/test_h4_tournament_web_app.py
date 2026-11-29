import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import pytest

from simulation.holdem import PlayerSpec
from simulation.tournament import BlindLevel
from training.tournament_session import TournamentTrainingSession
from training.tournament_web_app import create_server, tournament_payload


def _session():
    players = [PlayerSpec("hero", 100), *[
        PlayerSpec(f"bot{i}", 100, "aggressive" if i % 2 else "tight")
        for i in range(1, 6)
    ]]
    return TournamentTrainingSession(
        players, "hero", tournament_format="sng",
        prize_pool=100, payout_percentages=("0.5", "0.3", "0.2"),
        levels=[BlindLevel("0.5", 1, hands=10)], seed=15,
    )


def test_tournament_payload_contains_round_blinds_and_standings():
    payload = tournament_payload(_session())
    assert payload["tournament_format"] == "sng"
    assert payload["round_number"] == 1
    assert payload["small_blind"] == "0.5"
    assert payload["big_blind"] == "1"
    assert len(payload["standings"]) == 6


def test_tournament_web_server_serves_page_and_state():
    server = create_server(_session(), port=0)
    try:
        server_thread = __import__("threading").Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        with urlopen(base + "/") as response:
            page = response.read().decode()
        assert "Poker AI K7" in page
        assert "Completa il torneo" in page
        with urlopen(base + "/api/state") as response:
            payload = json.loads(response.read())
        assert payload["status"] == "playing"
        assert payload["table_sizes"] == [6]
    finally:
        server.shutdown()
        server.server_close()


def test_tournament_web_action_advances_round_and_rejects_bad_routes():
    server = create_server(_session(), port=0)
    try:
        thread = __import__("threading").Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        request = Request(
            base + "/api/action",
            data=json.dumps({"action": "fold"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            payload = json.loads(response.read())
        assert payload["round_number"] == 2
        bad = Request(base + "/missing", data=b"{}", method="POST")
        with pytest.raises(HTTPError) as error:
            urlopen(bad)
        assert error.value.code == 404
    finally:
        server.shutdown()
        server.server_close()


def test_tournament_server_rejects_non_loopback_host():
    with pytest.raises(ValueError, match="localhost"):
        create_server(_session(), host="0.0.0.0")
