"""
WebSocket server for Lords of the Galaxy.

Modern real-time multiplayer server using WebSocket protocol.
The new client can connect to either this or the legacy TCP server.
Uses asyncio for efficient concurrent connections.
"""

import sys
import os
import json
import time
import uuid
import asyncio
import argparse
import traceback
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg
from game_model import GameModel, Player
from config import Difficulty

try:
    import websockets
    from websockets.server import serve
    HAS_WEBSOCKETS = True
except ImportError:
    HAS_WEBSOCKETS = False
    print("websockets not installed. Install with: pip install websockets")
    sys.exit(1)


class WSGame:
    """A game session in the WebSocket server."""

    def __init__(self, game_id, creator_name, difficulty=Difficulty.NORMAL):
        self.game_id = game_id
        self.creator = creator_name
        self.players = []           # list of player names
        self.websockets = {}        # player_name -> websocket
        self.model = None
        self.started = False
        self.messages = []
        self.circles = defaultdict(int)
        self.lock = asyncio.Lock()
        self.difficulty = difficulty

    def add_player(self, name, ws):
        if name not in self.players and len(self.players) < cfg.MAX_PLAYERS:
            self.players.append(name)
            self.websockets[name] = ws
            return True
        return False

    def remove_player(self, name):
        if name in self.players:
            self.players.remove(name)
            self.websockets.pop(name, None)
            return True
        return False

    def start(self):
        if not self.players:
            return False
        self.model = GameModel(
            player_name=self.players[0],
            difficulty=self.difficulty,
            num_ai_players=0
        )
        for p in self.players[1:]:
            self.model.players[p] = Player(name=p)
            self.model.turn_order.append(p)
        self.started = True
        return True

    def to_dict(self):
        return {
            'game_id': self.game_id,
            'creator': self.creator,
            'players': self.players,
            'started': self.started,
            'player_count': len(self.players),
            'difficulty': self.difficulty,
        }


class WebSocketServer:
    """WebSocket-based multiplayer server."""

    def __init__(self, host='0.0.0.0', port=5556):
        self.host = host
        self.port = port
        self.clients = {}           # player_name -> websocket
        self.games = {}             # game_id -> WSGame
        self.player_games = defaultdict(list)
        self.lock = asyncio.Lock()
        self._next_id = 1

    async def start(self):
        """Start the WebSocket server."""
        print(f"[WebSocket] Lords of the Galaxy WebSocket server on {self.host}:{self.port}")
        print(f"[WebSocket] Protocol: WebSocket (RFC 6455)")

        async with serve(self._handle_client, self.host, self.port):
            print(f"[WebSocket] Server running. Press Ctrl+C to stop.")
            await asyncio.Future()  # run forever

    async def _handle_client(self, websocket):
        """Handle a single WebSocket client connection."""
        player_name = None
        try:
            async for raw_msg in websocket:
                try:
                    msg = json.loads(raw_msg)
                except json.JSONDecodeError:
                    await websocket.send(json.dumps({'type': 'error', 'text': 'Invalid JSON'}))
                    continue

                mtype = msg.get('type', '')

                if mtype == 'login':
                    player_name = msg.get('player_name', f'Player{self._next_id}')
                    self._next_id += 1
                    async with self.lock:
                        self.clients[player_name] = websocket
                    await websocket.send(json.dumps({
                        'type': 'login_ok',
                        'player_id': str(self._next_id),
                        'player_name': player_name,
                        'server': 'websocket',
                        'version': '1.0'
                    }))
                    print(f"[WebSocket] Login: {player_name}")

                elif not player_name:
                    await websocket.send(json.dumps({'type': 'error', 'text': 'Not authenticated'}))
                    continue

                elif mtype == 'create_game':
                    gid = str(uuid.uuid4())[:8]
                    diff = msg.get('difficulty', Difficulty.NORMAL)
                    game = WSGame(gid, player_name, diff)
                    game.add_player(player_name, websocket)
                    async with self.lock:
                        self.games[gid] = game
                        self.player_games[player_name].append(gid)
                    await websocket.send(json.dumps({'type': 'game_created', 'game_id': gid}))
                    print(f"[WebSocket] Game created: {gid} by {player_name}")

                elif mtype == 'join_game':
                    gid = msg.get('game_id')
                    g = self.games.get(gid)
                    if g and g.add_player(player_name, websocket):
                        async with self.lock:
                            self.player_games[player_name].append(gid)
                        await self._broadcast_game(gid, {
                            'type': 'player_joined',
                            'player_name': player_name,
                            'game_id': gid
                        })
                        await websocket.send(json.dumps({
                            'type': 'game_state',
                            'state': g.to_dict()
                        }))
                    else:
                        await websocket.send(json.dumps({'type': 'error', 'text': 'Cannot join game'}))

                elif mtype == 'list_games':
                    games = [g.to_dict() for g in self.games.values()]
                    await websocket.send(json.dumps({'type': 'game_list', 'games': games}))

                elif mtype == 'start_game':
                    gid = msg.get('game_id')
                    g = self.games.get(gid)
                    if g and g.creator == player_name:
                        if g.start():
                            await self._broadcast_game(gid, {'type': 'game_started', 'game_id': gid})
                            await self._broadcast_state(gid)
                        else:
                            await websocket.send(json.dumps({'type': 'error', 'text': 'Cannot start'}))

                elif mtype == 'game_action':
                    await self._handle_action(player_name, websocket, msg)

                elif mtype == 'send_message':
                    recipient = msg.get('recipient')
                    text = msg.get('text', '')
                    target_ws = self.clients.get(recipient)
                    if target_ws:
                        await target_ws.send(json.dumps({
                            'type': 'chat',
                            'sender': player_name,
                            'text': text
                        }))
                    else:
                        await websocket.send(json.dumps({'type': 'error', 'text': 'Player not found'}))

                elif mtype == 'leave_game':
                    gid = msg.get('game_id')
                    await self._leave_game(player_name, gid)

                elif mtype == 'get_state':
                    gid = msg.get('game_id')
                    await self._send_state(gid, websocket)

                elif mtype == 'send_score':
                    score = msg.get('score', 0)
                    difficulty = msg.get('difficulty', 1)
                    pname = msg.get('player_name', player_name)
                    result = self._add_score(pname, score, difficulty)
                    await websocket.send(json.dumps({
                        'type': 'score_submitted',
                        'rank': result['rank'],
                        'total_scores': result['total'],
                        'score': score
                    }))

                elif mtype == 'get_scores':
                    count = msg.get('count', 10)
                    scores = self._get_scores(count)
                    await websocket.send(json.dumps({'type': 'score_list', 'scores': scores}))

                else:
                    await websocket.send(json.dumps({'type': 'error', 'text': f'Unknown: {mtype}'}))

        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as e:
            print(f"[WebSocket] Client error: {e}")
            traceback.print_exc()
        finally:
            if player_name:
                async with self.lock:
                    self.clients.pop(player_name, None)
                    for gid in list(self.player_games.get(player_name, [])):
                        g = self.games.get(gid)
                        if g:
                            g.remove_player(player_name)
                            await self._broadcast_game(gid, {
                                'type': 'player_left',
                                'player_name': player_name,
                                'game_id': gid
                            })
                    self.player_games.pop(player_name, None)
                print(f"[WebSocket] Disconnected: {player_name}")

    async def _handle_action(self, player_name, websocket, msg):
        """Handle a game action."""
        gid = msg.get('game_id')
        action = msg.get('action')
        g = self.games.get(gid)
        if not g or not g.model:
            await websocket.send(json.dumps({'type': 'error', 'text': 'Game not found'}))
            return

        pname = player_name
        model = g.model

        async with g.lock:
            try:
                if action == 'move_next':
                    info, m = model.move_to_next_planet(pname)
                    if info:
                        await websocket.send(json.dumps({
                            'type': 'game_state',
                            'action': 'move_start',
                            'move_info': {
                                'steps': info['steps'],
                                'target_position': info['target_position'],
                                'movement_type': info['movement_type'],
                            }
                        }))
                elif action == 'move_complete':
                    success = msg.get('success', False)
                    m = model.complete_move(pname, info or {}, success)
                    await self._broadcast_state(gid)
                elif action == 'buy_planet':
                    ok, m = model.buy_planet(pname, msg.get('position'))
                    await self._broadcast_state(gid)
                elif action == 'buy_ship_resource':
                    r = msg.get('resource'); amt = msg.get('amount')
                    ok, m = model.buy_ship_resource(pname, model.players[pname].position, r, amt)
                    await self._broadcast_state(gid)
                elif action == 'buy_planet_resource':
                    pos = msg.get('position'); r = msg.get('resource'); amt = msg.get('amount')
                    ok, m = model.buy_planet_resource(pname, pos, r, amt)
                    await self._broadcast_state(gid)
                elif action == 'return_planet':
                    ok, m = model.return_planet(pname, msg.get('position'))
                    await self._broadcast_state(gid)
                elif action == 'sos':
                    m = model.use_sos(pname)
                    await self._broadcast_state(gid)
                elif action == 'teleport':
                    ok, m = model.teleport(pname, msg.get('destination'))
                    await self._broadcast_state(gid)
                elif action == 'bank_send':
                    ok, m = model.send_to_bank(pname, msg.get('amount'))
                    await self._broadcast_state(gid)
                elif action == 'bank_get':
                    ok, m = model.get_from_bank(pname, msg.get('amount'))
                    await self._broadcast_state(gid)
                elif action == 'loan_get':
                    ok, m = model.get_loan(pname, msg.get('amount'))
                    await self._broadcast_state(gid)
                elif action == 'loan_repay':
                    ok, m = model.repay_loan(pname, msg.get('amount'))
                    await self._broadcast_state(gid)
                elif action == 'exchange':
                    ok, m = model.exchange_money(pname)
                    await self._broadcast_state(gid)
                elif action == 'enemy_attack':
                    etype = msg.get('enemy_type', 1)
                    won = msg.get('won', False)
                    ok, m = model.enemy_attack(pname, etype, won)
                    await self._broadcast_state(gid)
                else:
                    await websocket.send(json.dumps({'type': 'error', 'text': f'Unknown action: {action}'}))
            except Exception as e:
                await websocket.send(json.dumps({'type': 'error', 'text': f'Action failed: {e}'}))

    async def _broadcast_state(self, game_id):
        """Broadcast game state to all players."""
        g = self.games.get(game_id)
        if not g or not g.model:
            return
        state = g.model.get_state_snapshot()
        msg = json.dumps({'type': 'game_state', 'state': state})
        for pname, ws in g.websockets.items():
            try:
                await ws.send(msg)
            except Exception:
                pass

    async def _send_state(self, game_id, websocket):
        g = self.games.get(game_id)
        if g and g.model:
            state = g.model.get_state_snapshot()
            await websocket.send(json.dumps({'type': 'game_state', 'state': state}))

    async def _broadcast_game(self, game_id, msg):
        g = self.games.get(game_id)
        if not g: return
        data = json.dumps(msg)
        for pname, ws in g.websockets.items():
            try:
                await ws.send(data)
            except Exception:
                pass

    async def _leave_game(self, player_name, game_id):
        g = self.games.get(game_id)
        if g:
            g.remove_player(player_name)
            await self._broadcast_game(game_id, {
                'type': 'player_left',
                'player_name': player_name,
                'game_id': game_id
            })
            async with self.lock:
                if game_id in self.player_games.get(player_name, []):
                    self.player_games[player_name].remove(game_id)

    def _add_score(self, player_name, score, difficulty):
        """Add a score to the server leaderboard."""
        import time as _time
        scores_file = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), 'server_scores.json')
        scores = []
        try:
            if os.path.exists(scores_file):
                with open(scores_file, 'r') as f:
                    scores = json.load(f)
        except Exception:
            scores = []
        scores.append({
            'name': player_name,
            'score': score,
            'difficulty': difficulty,
            'date': _time.strftime('%Y-%m-%d %H:%M:%S'),
        })
        scores.sort(key=lambda s: s['score'], reverse=True)
        scores = scores[:100]
        try:
            with open(scores_file, 'w') as f:
                json.dump(scores, f, indent=2)
        except Exception:
            pass
        rank = next((i+1 for i, s in enumerate(scores)
                     if s['name'] == player_name and s['score'] == score), 0)
        return {'rank': rank, 'total': len(scores)}

    def _get_scores(self, count=10):
        """Get top scores from the server leaderboard."""
        scores_file = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), 'server_scores.json')
        try:
            if os.path.exists(scores_file):
                with open(scores_file, 'r') as f:
                    scores = json.load(f)
                return scores[:count]
        except Exception:
            pass
        return []


def main():
    parser = argparse.ArgumentParser(description="Lords of the Galaxy WebSocket Server")
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=5556)
    args = parser.parse_args()
    server = WebSocketServer(host=args.host, port=args.port)
    try:
        asyncio.run(server.start())
    except KeyboardInterrupt:
        print("\n[WebSocket] Shutting down...")


if __name__ == "__main__":
    main()
