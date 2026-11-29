"""Localhost-only browser interface for full offline SNG/MTT training."""
from __future__ import annotations

import argparse
from decimal import Decimal
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from urllib.parse import urlparse

from simulation.holdem import PlayerSpec
from simulation.tournament import BlindLevel
from training.tournament_session import TournamentTrainingSession
from training.web_app import PAGE as BASE_PAGE, snapshot_payload as table_snapshot_payload


PAGE = BASE_PAGE.replace(
    "$('status').textContent='Mano '+s.hand_id+' · '+s.street+' · '+s.status;",
    "$('status').textContent=(s.tournament_format||'SNG').toUpperCase()+' · Round '+(s.round_number||1)+' · '+s.status;"
).replace(
    "$('hand').textContent='Mano #'+s.hand_id+' · '+s.street;",
    "$('hand').textContent='Torneo '+(s.tournament_format||'SNG').toUpperCase()+' · '+(s.table_id||'—')+' · Round '+(s.round_number||1)+' · '+s.stage;"
).replace(
    "$('message').textContent=s.message+' · Da chiamare: '+s.to_call;",
    "$('message').textContent=s.message+' · Bui '+s.small_blind+'/'+s.big_blind+' · Ante '+s.ante+' · Giocatori '+s.active_players+' · Da chiamare: '+s.to_call;"
).replace(
    "$('next').classList.toggle('hidden',s.status!=='complete');",
    "$('next').classList.add('hidden');\n $('finish').classList.toggle('hidden',s.status!=='eliminated');"
).replace(
    '<button id="next" class="next hidden">Gioca la mano successiva</button>',
    '<button id="finish" class="next hidden">Completa il torneo (simulazione AI)</button><button id="next" class="next hidden">Gioca la mano successiva</button>'
).replace(
    "$('next').onclick=async()=>{try{render(await request('/api/next',{}));}catch(e){$('message').textContent=e.message;}};",
    "$('next').onclick=async()=>{try{render(await request('/api/next',{}));}catch(e){$('message').textContent=e.message;}};\n$('finish').onclick=async()=>{try{render(await request('/api/finish',{}));}catch(e){$('message').textContent=e.message;}};"
).replace(
    "for(const a of s.actions){actions.append(el('li','',a.player_id+' · '+a.street+' · '+a.action+' · '+a.amount));}",
    "for(const a of s.actions){actions.append(el('li','',a.player_id+' · '+a.street+' · '+a.action+' · '+a.amount));}\n if(s.standings?.length){actions.append(el('li','tag','Classifica provvisoria'));for(const p of s.standings.slice(0,10)){actions.append(el('li','', '#'+p.place+' '+p.player_id+' · '+p.stack+(p.eliminated?' · eliminato':'')));}}\n if(s.payouts&&Object.keys(s.payouts).length){actions.append(el('li','tag','Premi'));for(const [name,value] of Object.entries(s.payouts)){actions.append(el('li','',name+' · '+value));}}"
)


def tournament_payload(session: TournamentTrainingSession) -> dict:
    snapshot = session.snapshot()
    if snapshot.human_table is not None:
        payload = table_snapshot_payload(snapshot.human_table)
    else:
        payload = {
            "hand_id": snapshot.round_number,
            "street": "tournament",
            "board": [],
            "pot": "0",
            "current_bet": "0",
            "current_actor": None,
            "human_id": session.human_id,
            "to_call": "0",
            "min_raise_to": None,
            "max_raise_to": "0",
            "legal_actions": [],
            "seats": [],
            "actions": [],
            "last_hand": None,
        }
    payload.update({
        "tournament_format": snapshot.tournament_format,
        "status": snapshot.status,
        "round_number": snapshot.round_number,
        "level_index": snapshot.level_index,
        "stage": snapshot.stage,
        "small_blind": str(snapshot.small_blind),
        "big_blind": str(snapshot.big_blind),
        "ante": str(snapshot.ante),
        "active_players": snapshot.active_players,
        "table_id": snapshot.table_id,
        "table_sizes": list(snapshot.table_sizes),
        "standings": [
            {
                "player_id": item.player_id,
                "stack": str(item.stack),
                "place": item.place,
                "eliminated": item.eliminated,
            }
            for item in snapshot.standings
        ],
        "finish_order": [{"player_id": name, "place": place} for name, place in snapshot.finish_order],
        "payouts": {name: str(value) for name, value in snapshot.payouts},
        "message": snapshot.message,
    })
    return payload


def make_handler(session: TournamentTrainingSession):
    """Create an isolated HTTP handler for one in-memory tournament."""
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, payload: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

        def _json(self, status: int, data: dict) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/":
                self._send(HTTPStatus.OK, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/api/state":
                self._json(HTTPStatus.OK, tournament_payload(session))
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path not in {"/api/action", "/api/finish"}:
                self._json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            try:
                raw_length = self.headers.get("Content-Length", "")
                if not raw_length.isdigit() or int(raw_length) > 4096:
                    raise ValueError("Invalid request size")
                payload = json.loads(self.rfile.read(int(raw_length)).decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("JSON body must be an object")
                if path == "/api/finish":
                    if payload:
                        raise ValueError("Finish request must be empty")
                    snapshot = session.run_to_completion()
                else:
                    action = payload.get("action")
                    amount = payload.get("amount")
                    if not isinstance(action, str):
                        raise ValueError("action must be a string")
                    snapshot = session.act(action, amount)
                self._json(HTTPStatus.OK, tournament_payload(session))
            except (ValueError, TypeError, RuntimeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

        def log_message(self, fmt: str, *args) -> None:
            return

    return Handler


def create_server(
    session: TournamentTrainingSession,
    host: str = "127.0.0.1",
    port: int = 8766,
) -> ThreadingHTTPServer:
    """Create a local-only server; non-loopback binds are deliberately rejected."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        raise ValueError("host must be a loopback IP address") from None
    if not address.is_loopback:
        raise ValueError("server may bind only to localhost")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535")
    return ThreadingHTTPServer((host, port), make_handler(session))


def _default_payouts(players: int) -> tuple[Decimal, ...]:
    if players == 2:
        return (Decimal("1"),)
    if players < 5:
        return (Decimal("0.7"), Decimal("0.3"))
    return (Decimal("0.5"), Decimal("0.3"), Decimal("0.2"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run offline human-playable SNG/MTT training")
    parser.add_argument("--host", default="127.0.0.1", help="loopback address only")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--format", dest="tournament_format", choices=("sng", "mtt"), default="sng")
    parser.add_argument("--players", type=int, default=6, help="2–9 for SNG, 2–81 for MTT")
    parser.add_argument("--stack", default="100")
    parser.add_argument("--prize-pool", default="100")
    parser.add_argument("--payouts", default="", help="comma-separated payout percentages, e.g. 0.5,0.3,0.2")
    parser.add_argument("--difficulty", choices=("beginner", "intermediate", "advanced"), default="intermediate")
    args = parser.parse_args()
    if isinstance(args.players, bool) or not 2 <= args.players <= 81:
        parser.error("--players must be between 2 and 81")
    if args.tournament_format == "sng" and args.players > 9:
        parser.error("SNG supports at most 9 players; use --format mtt")
    percentages = (
        tuple(Decimal(item.strip()) for item in args.payouts.split(",") if item.strip())
        if args.payouts else _default_payouts(args.players)
    )
    profiles = ("balanced", "tight", "aggressive", "calling_station", "random")
    players = [
        PlayerSpec("hero", args.stack, "balanced"),
        *[
            PlayerSpec(f"bot{index}", args.stack, profiles[index % len(profiles)])
            for index in range(1, args.players)
        ],
    ]
    levels = (
        BlindLevel("0.5", "1", hands=5),
        BlindLevel("1", "2", ante="0.25", hands=5),
        BlindLevel("2", "4", ante="0.5", hands=5),
        BlindLevel("3", "6", ante="1", hands=5),
        BlindLevel("5", "10", ante="1", hands=5),
    )
    session = TournamentTrainingSession(
        players,
        "hero",
        tournament_format=args.tournament_format,
        prize_pool=args.prize_pool,
        levels=levels,
        payout_percentages=percentages,
        ai_difficulty=args.difficulty,
        seed=args.seed,
    )
    server = create_server(session, args.host, args.port)
    print(f"Poker AI K7 Tournament — apri http://{args.host}:{args.port} (solo localhost)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer arrestato.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
