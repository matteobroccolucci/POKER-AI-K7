"""Localhost-only browser UI for offline human-versus-AI training."""
from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from urllib.parse import urlparse

from simulation.holdem import PlayerSpec
from training.human_vs_ai import HumanVsAITable, HumanVsAISnapshot


def snapshot_payload(snapshot: HumanVsAISnapshot) -> dict:
    """Convert a safe public snapshot to JSON-compatible primitives."""
    return {
        "hand_id": snapshot.hand_id,
        "street": snapshot.street,
        "board": [str(card) for card in snapshot.board],
        "pot": str(snapshot.pot),
        "current_bet": str(snapshot.current_bet),
        "current_actor": snapshot.current_actor,
        "human_id": snapshot.human_id,
        "to_call": str(snapshot.to_call),
        "min_raise_to": str(snapshot.min_raise_to) if snapshot.min_raise_to is not None else None,
        "max_raise_to": str(snapshot.max_raise_to),
        "legal_actions": list(snapshot.legal_actions),
        "status": snapshot.status,
        "message": snapshot.message,
        "seats": [
            {
                "player_id": seat.player_id,
                "profile": seat.profile,
                "stack": str(seat.stack),
                "starting_stack": str(seat.starting_stack),
                "committed": str(seat.committed),
                "is_human": seat.is_human,
                "folded": seat.folded,
                "all_in": seat.all_in,
                "hole_cards": [str(card) for card in seat.hole_cards] if seat.hole_cards else None,
            }
            for seat in snapshot.seats
        ],
        "actions": [
            {
                "player_id": item.player_id,
                "street": item.street,
                "action": item.action,
                "amount": str(item.amount),
            }
            for item in snapshot.actions
        ],
        "ai_decisions": [
            {
                "action": item.action,
                "raise_to": str(item.raise_to) if item.raise_to is not None else None,
                "equity": item.equity,
                "required_equity": item.required_equity,
                "call_ev": item.call_ev,
                "iterations": item.iterations,
                "rationale": item.rationale,
                "difficulty": item.difficulty,
                "position": item.position,
                "stack_bb": item.stack_bb,
                "preflop_range": item.preflop_range,
                "push_fold": item.push_fold,
                "opponent_adjustment": item.opponent_adjustment,
            }
            for item in snapshot.ai_decisions
        ],
        "last_hand": None if snapshot.last_hand is None else {
            "winners": list(snapshot.last_hand.winners),
            "pot": str(snapshot.last_hand.pot),
            "showdown": snapshot.last_hand.showdown,
            "net_by_player": {player_id: str(net) for player_id, net in snapshot.last_hand.net_by_player},
        },
    }


PAGE = """<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Poker AI K7 — Human vs AI</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101a18;color:#edf4ef;font-family:system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:22px}header{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
h1{margin:0;font-size:clamp(1.6rem,4vw,2.4rem)}.sub,.muted{color:#a7bbb2}.pill{background:#263b32;border-radius:20px;padding:7px 12px}
.felt{margin:24px 0;padding:24px;border:9px solid #6b4329;border-radius:30px;background:radial-gradient(ellipse,#18734e,#0c4935);text-align:center;min-height:180px;display:grid;place-content:center;gap:12px}
.board{font-size:clamp(1.7rem,5vw,2.7rem);letter-spacing:8px;background:#e8eee8;color:#14231d;border-radius:12px;padding:12px 24px;min-width:220px}
.pot{font-size:1.15rem;font-weight:700}.seats{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
.seat,.panel{background:#1b2926;border:1px solid #34463f;border-radius:14px;padding:16px}.seat.human{border-color:#d6b66b}.seat h3{margin:0}
.cards{font-size:1.5rem;letter-spacing:3px;color:#f8e6b4;margin:12px 0;min-height:32px}.tag{color:#b6c8be;font-size:.82rem}
.controls{display:flex;gap:9px;flex-wrap:wrap;margin:14px 0}.controls button,.next{border:0;border-radius:9px;padding:12px 17px;font-weight:700;cursor:pointer;background:#d6b66b;color:#172019}
button:disabled{opacity:.35;cursor:not-allowed}.controls .danger{background:#a84444;color:white}.controls .neutral{background:#52645d;color:white}
input{background:#0d1714;border:1px solid #52645d;color:white;padding:11px;border-radius:8px;width:150px}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.actions{max-height:230px;overflow:auto;padding-left:22px}.actions li{margin:6px 0}
.message{min-height:24px;color:#f0d98f}.hidden{display:none}footer{margin-top:24px;color:#a7bbb2;font-size:.85rem}
@media(max-width:600px){main{padding:14px}.felt{padding:16px}.controls button{flex:1}}
</style></head><body><main>
<header><div><h1>Poker AI K7</h1><p class="sub">Human vs AI · tavolo di allenamento offline</p></div><span class="pill" id="status">Connessione…</span></header>
<section class="felt"><div id="hand">Mano</div><div class="board" id="board">—</div><div class="pot">Piatto: <span id="pot">0</span></div></section>
<section class="seats" id="seats"></section>
<section class="panel"><h2>La tua azione</h2><p id="message" class="message"></p>
<div class="row"><label for="amount">Importo totale street (raise-to)</label><input id="amount" type="number" min="0.01" step="0.01"></div>
<div class="controls" id="controls"></div><button id="next" class="next hidden">Gioca la mano successiva</button></section>
<section class="panel"><h2>Azioni della mano</h2><ol class="actions" id="actions"></ol></section>
<footer>Solo simulazione locale. Nessuna connessione a PokerStars o ad altri client, nessuna assistenza durante il gioco reale e nessuna puntata reale.</footer>
</main><script>
const $=id=>document.getElementById(id);
async function request(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});const d=await r.json();if(!r.ok)throw new Error(d.error||'Errore');return d;}
function el(tag,cls,txt){const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=txt;return n;}
function render(s){
 $('status').textContent='Mano '+s.hand_id+' · '+s.street+' · '+s.status;
 $('hand').textContent='Mano #'+s.hand_id+' · '+s.street;
 $('board').textContent=s.board.length?s.board.join('  '):'Board non ancora distribuito';
 $('pot').textContent=s.pot;$('message').textContent=s.message+' · Da chiamare: '+s.to_call;
 const seats=$('seats');seats.replaceChildren();
 for(const p of s.seats){const card=el('article','seat'+(p.is_human?' human':''));card.append(el('h3','',p.player_id+(p.is_human?' · TU':'')));card.append(el('div','tag',p.profile+(p.folded?' · Fold':p.all_in?' · All-in':'')));card.append(el('div','cards',p.hole_cards?p.hole_cards.join('  '):'🂠  🂠'));card.append(el('p','', 'Stack: '+p.stack));card.append(el('p','', 'Contributo: '+p.committed));seats.append(card);}
 const controls=$('controls');controls.replaceChildren();
 const labels={fold:'Fold',check:'Check',call:'Call',bet:'Punta',raise:'Rilancia',all_in:'All-in'};
 for(const a of s.legal_actions){const b=el('button',a==='fold'?'danger':a==='check'?'neutral':'',labels[a]);b.onclick=()=>play(a);controls.append(b);}
 $('amount').disabled=!(s.legal_actions.includes('bet')||s.legal_actions.includes('raise'));
 $('amount').min=s.min_raise_to||'0.01';$('amount').max=s.max_raise_to;
 if(s.min_raise_to)$('amount').placeholder='Min '+s.min_raise_to;
 $('next').classList.toggle('hidden',s.status!=='complete');
 const actions=$('actions');actions.replaceChildren();
 for(const a of s.actions){actions.append(el('li','',a.player_id+' · '+a.street+' · '+a.action+' · '+a.amount));}
 if(s.ai_decisions?.length){actions.append(el('li','tag','Analisi decisioni AI'));for(const d of s.ai_decisions.slice(-8)){actions.append(el('li','',d.position+' · '+d.action+' · equity '+(d.equity*100).toFixed(1)+'% · '+d.rationale));}}
 if(s.last_hand){$('message').textContent='Vincitori: '+s.last_hand.winners.join(', ')+' · Piatto: '+s.last_hand.pot;}
}
async function refresh(){try{render(await request('/api/state'));}catch(e){$('message').textContent=e.message;}}
async function play(action){try{const amount=(action==='bet'||action==='raise')?$('amount').value:null;if((action==='bet'||action==='raise')&&!amount)throw new Error('Inserisci l’importo raise-to');render(await request('/api/action',{action,amount}));}catch(e){$('message').textContent=e.message;}}
$('next').onclick=async()=>{try{render(await request('/api/next',{}));}catch(e){$('message').textContent=e.message;}};
refresh();
</script></body></html>"""


def make_handler(table: HumanVsAITable):
    """Create an isolated HTTP handler bound to one in-memory training table."""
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
                self._json(HTTPStatus.OK, snapshot_payload(table.snapshot()))
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path not in {"/api/action", "/api/next"}:
                self._json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            try:
                raw_length = self.headers.get("Content-Length", "")
                if not raw_length.isdigit() or int(raw_length) > 4096:
                    raise ValueError("Invalid request size")
                payload = json.loads(self.rfile.read(int(raw_length)).decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("JSON body must be an object")
                if path == "/api/next":
                    if payload:
                        raise ValueError("Next-hand request must be empty")
                    snapshot = table.next_hand()
                else:
                    action = payload.get("action")
                    amount = payload.get("amount")
                    if not isinstance(action, str):
                        raise ValueError("action must be a string")
                    snapshot = table.act(action, amount)
                self._json(HTTPStatus.OK, snapshot_payload(snapshot))
            except (ValueError, TypeError, RuntimeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

        def log_message(self, fmt: str, *args) -> None:
            return

    return Handler


def create_server(table: HumanVsAITable, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create a local-only server; non-loopback binds are deliberately rejected."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        raise ValueError("host must be a loopback IP address") from None
    if not address.is_loopback:
        raise ValueError("server may bind only to localhost")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535")
    return ThreadingHTTPServer((host, port), make_handler(table))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the offline Poker AI K7 Human vs AI table")
    parser.add_argument("--host", default="127.0.0.1", help="loopback address only")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--stack", default="100")
    parser.add_argument("--small-blind", default="0.5")
    parser.add_argument("--big-blind", default="1")
    parser.add_argument("--difficulty", choices=("beginner", "intermediate", "advanced"), default="intermediate")
    parser.add_argument("--format", dest="tournament_format", choices=("sng", "mtt"), default="sng")
    parser.add_argument("--stage", choices=("early", "middle", "bubble", "final_table"), default="middle")
    args = parser.parse_args()
    table = HumanVsAITable(
        [
            PlayerSpec("hero", args.stack, "balanced"),
            PlayerSpec("tight_bot", args.stack, "tight"),
            PlayerSpec("aggressive_bot", args.stack, "aggressive"),
            PlayerSpec("station_bot", args.stack, "calling_station"),
        ],
        "hero",
        small_blind=args.small_blind,
        big_blind=args.big_blind,
        seed=args.seed,
        ai_difficulty=args.difficulty,
        tournament_format=args.tournament_format,
        tournament_stage=args.stage,
    )
    server = create_server(table, args.host, args.port)
    print(f"Poker AI K7 — apri http://{args.host}:{args.port} (solo localhost)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer arrestato.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
