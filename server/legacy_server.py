"""
Legacy TCP server for Lords of the Galaxy.

This server uses the original-style TCP protocol (line-delimited JSON)
to be compatible with older clients. The new client can connect to both
this legacy server and the WebSocket server.
"""

import sys
import os
import socket
import threading
import json
import time
import uuid
import argparse
import traceback
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg
from game_model import GameModel
from config import Difficulty


class LegacyClient:
    """A connected legacy TCP client."""

    def __init__(self, conn, addr, client_id):
        self.conn = conn
        self.addr = addr
        self.client_id = client_id
        self.player_name = ""
        self.current_game = None
        self.buffer = ""
        self.alive = True
        self.authenticated = False

    def send(self, msg: dict):
        """Send a JSON message (line-delimited)."""
        try:
            data = (json.dumps(msg) + '\n').encode('utf-8')
            self.conn.sendall(data)
        except Exception as e:
            print(f"[Legacy] Send to {self.addr} failed: {e}")
            self.alive = False

    def recv_messages(self):
        """Receive messages (generator)."""
        while self.alive:
            try:
                data = self.conn.recv(4096).decode('utf-8')
                if not data:
                    break
                self.buffer += data
                while '\n' in self.buffer:
                    line, self.buffer = self.buffer.split('\n', 1)
                    line = line.strip()
                    if line:
                        try:
                            yield json.loads(line)
                        except json.JSONDecodeError:
                            pass
            except Exception:
                break
        self.alive = False


class LegacyGame:
    """A game session in the legacy server."""

    def __init__(self, game_id, creator_name, difficulty=Difficulty.NORMAL):
        self.game_id = game_id
        self.creator = creator_name
        self.players = []
        self.model = None
        self.started = False
        self.messages = []
        self.circles = defaultdict(int)
        self.lock = threading.Lock()
        self.difficulty = difficulty

    def add_player(self, name):
        if name not in self.players and len(self.players) < cfg.MAX_PLAYERS:
            self.players.append(name)
            return True
        return False

    def remove_player(self, name):
        if name in self.players:
            self.players.remove(name)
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
            from game_model import Player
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


class LegacyServer:
    """Legacy TCP server (line-delimited JSON protocol)."""

    def __init__(self, host='0.0.0.0', port=5555):
        self.host = host
        self.port = port
        self.clients = {}
        self.games = {}
        self.player_games = defaultdict(list)
        self.lock = threading.Lock()
        self.running = False
        self._next_id = 1

    def start(self):
        """Start the server."""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind((self.host, self.port))
        self.socket.listen(16)
        self.running = True

        print(f"[Legacy] Lords of the Galaxy legacy server on {self.host}:{self.port}")
        print(f"[Legacy] Protocol: TCP, line-delimited JSON")

        try:
            while self.running:
                try:
                    conn, addr = self.socket.accept()
                    client_id = f"legacy_{self._next_id}"
                    self._next_id += 1
                    client = LegacyClient(conn, addr, client_id)
                    with self.lock:
                        self.clients[client_id] = client
                    t = threading.Thread(target=self._handle_client, args=(client,), daemon=True)
                    t.start()
                    print(f"[Legacy] Client connected: {addr} ({client_id})")
                except OSError:
                    break
        except KeyboardInterrupt:
            print("\n[Legacy] Shutting down...")
        finally:
            self.stop()

    def stop(self):
        self.running = False
        for c in list(self.clients.values()):
            try: c.conn.close()
            except: pass
        if self.socket:
            self.socket.close()
        print("[Legacy] Server stopped.")

    def _handle_client(self, client: LegacyClient):
        """Handle a single client."""
        try:
            for msg in client.recv_messages():
                self._process(client, msg)
        except Exception as e:
            print(f"[Legacy] Client {client.addr} error: {e}")
        finally:
            self._disconnect(client)

    def _disconnect(self, client: LegacyClient):
        with self.lock:
            if client.player_name:
                for gid in list(self.player_games.get(client.player_name, [])):
                    g = self.games.get(gid)
                    if g:
                        g.remove_player(client.player_name)
                        self._broadcast_game(gid, {
                            'type': 'player_left',
                            'player_name': client.player_name,
                            'game_id': gid
                        })
                self.player_games.pop(client.player_name, None)
            self.clients.pop(client.client_id, None)
        try: client.conn.close()
        except: pass
        print(f"[Legacy] Disconnected: {client.addr}")

    def _process(self, client: LegacyClient, msg: dict):
        """Process a message."""
        mtype = msg.get('type', '')

        if mtype == 'login':
            client.player_name = msg.get('player_name', f'Player{client.client_id}')
            client.authenticated = True
            client.send({
                'type': 'login_ok',
                'player_id': client.client_id,
                'player_name': client.player_name,
                'server': 'legacy',
                'version': '1.0'
            })
            print(f"[Legacy] Login: {client.player_name}")

        elif not client.authenticated:
            client.send({'type': 'error', 'text': 'Not authenticated'})
            return

        elif mtype == 'create_game':
            gid = str(uuid.uuid4())[:8]
            diff = msg.get('difficulty', Difficulty.NORMAL)
            game = LegacyGame(gid, client.player_name, diff)
            game.add_player(client.player_name)
            with self.lock:
                self.games[gid] = game
                self.player_games[client.player_name].append(gid)
            client.send({'type': 'game_created', 'game_id': gid})
            print(f"[Legacy] Game created: {gid} by {client.player_name}")

        elif mtype == 'join_game':
            gid = msg.get('game_id')
            g = self.games.get(gid)
            if g and g.add_player(client.player_name):
                with self.lock:
                    self.player_games[client.player_name].append(gid)
                self._broadcast_game(gid, {
                    'type': 'player_joined',
                    'player_name': client.player_name,
                    'game_id': gid
                })
                client.send({'type': 'game_state', 'state': g.to_dict()})
            else:
                client.send({'type': 'error', 'text': 'Cannot join game'})

        elif mtype == 'list_games':
            games = [g.to_dict() for g in self.games.values()]
            client.send({'type': 'game_list', 'games': games})

        elif mtype == 'start_game':
            gid = msg.get('game_id')
            g = self.games.get(gid)
            if g and g.creator == client.player_name:
                if g.start():
                    self._broadcast_game(gid, {'type': 'game_started', 'game_id': gid})
                    self._broadcast_state(gid)
                else:
                    client.send({'type': 'error', 'text': 'Cannot start game'})

        elif mtype == 'game_action':
            self._handle_action(client, msg)

        elif mtype == 'send_message':
            recipient = msg.get('recipient')
            text = msg.get('text', '')
            target = self._find_client(recipient)
            if target:
                target.send({
                    'type': 'chat',
                    'sender': client.player_name,
                    'text': text
                })
            else:
                client.send({'type': 'error', 'text': f'Player {recipient} not found'})

        elif mtype == 'leave_game':
            gid = msg.get('game_id')
            self._leave_game(client, gid)

        elif mtype == 'get_state':
            gid = msg.get('game_id')
            self._broadcast_state(gid, target=client)

        elif mtype == 'send_score':
            score = msg.get('score', 0)
            difficulty = msg.get('difficulty', 1)
            player_name = msg.get('player_name', client.player_name)
            result = self._add_score(player_name, score, difficulty)
            client.send({
                'type': 'score_submitted',
                'rank': result['rank'],
                'total_scores': result['total'],
                'score': score
            })

        elif mtype == 'get_scores':
            count = msg.get('count', 10)
            scores = self._get_scores(count)
            client.send({'type': 'score_list', 'scores': scores})

        else:
            client.send({'type': 'error', 'text': f'Unknown type: {mtype}'})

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
        # Find rank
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

    def _handle_action(self, client: LegacyClient, msg: dict):
        """Handle a game action."""
        gid = msg.get('game_id')
        action = msg.get('action')
        g = self.games.get(gid)
        if not g or not g.model:
            client.send({'type': 'error', 'text': 'Game not found or not started'})
            return

        pname = client.player_name
        model = g.model

        with g.lock:
            try:
                if action == 'move_next':
                    info, m = model.move_to_next_planet(pname)
                    if info:
                        client.send({
                            'type': 'game_state',
                            'action': 'move_start',
                            'move_info': {
                                'steps': info['steps'],
                                'target_position': info['target_position'],
                                'movement_type': info['movement_type'],
                            }
                        })
                elif action == 'move_complete':
                    success = msg.get('success', False)
                    m = model.complete_move(pname, info or {}, success)
                    self._broadcast_state(gid)
                elif action == 'buy_planet':
                    pos = msg.get('position')
                    ok, m = model.buy_planet(pname, pos)
                    self._broadcast_state(gid)
                elif action == 'buy_ship_resource':
                    r = msg.get('resource'); amt = msg.get('amount')
                    ok, m = model.buy_ship_resource(pname, model.players[pname].position, r, amt)
                    self._broadcast_state(gid)
                elif action == 'buy_planet_resource':
                    pos = msg.get('position'); r = msg.get('resource'); amt = msg.get('amount')
                    ok, m = model.buy_planet_resource(pname, pos, r, amt)
                    self._broadcast_state(gid)
                elif action == 'return_planet':
                    pos = msg.get('position')
                    ok, m = model.return_planet(pname, pos)
                    self._broadcast_state(gid)
                elif action == 'sos':
                    m = model.use_sos(pname)
                    self._broadcast_state(gid)
                elif action == 'teleport':
                    dest = msg.get('destination')
                    ok, m = model.teleport(pname, dest)
                    self._broadcast_state(gid)
                elif action == 'bank_send':
                    ok, m = model.send_to_bank(pname, msg.get('amount'))
                    self._broadcast_state(gid)
                elif action == 'bank_get':
                    ok, m = model.get_from_bank(pname, msg.get('amount'))
                    self._broadcast_state(gid)
                elif action == 'loan_get':
                    ok, m = model.get_loan(pname, msg.get('amount'))
                    self._broadcast_state(gid)
                elif action == 'loan_repay':
                    ok, m = model.repay_loan(pname, msg.get('amount'))
                    self._broadcast_state(gid)
                elif action == 'exchange':
                    ok, m = model.exchange_money(pname)
                    self._broadcast_state(gid)
                elif action == 'return_planet':
                    ok, m = model.return_planet(pname, msg.get('position'))
                    self._broadcast_state(gid)
                elif action == 'enemy_attack':
                    etype = msg.get('enemy_type', 1)
                    won = msg.get('won', False)
                    ok, m = model.enemy_attack(pname, etype, won)
                    self._broadcast_state(gid)
                else:
                    client.send({'type': 'error', 'text': f'Unknown action: {action}'})
            except Exception as e:
                client.send({'type': 'error', 'text': f'Action failed: {e}'})

    def _broadcast_state(self, game_id, target=None):
        """Broadcast game state."""
        g = self.games.get(game_id)
        if not g or not g.model:
            return
        state = g.model.get_state_snapshot()
        msg = {'type': 'game_state', 'state': state}
        if target:
            target.send(msg)
        else:
            for pname in g.players:
                c = self._find_client(pname)
                if c:
                    c.send(msg)

    def _broadcast_game(self, game_id, msg):
        g = self.games.get(game_id)
        if not g: return
        for pname in g.players:
            c = self._find_client(pname)
            if c: c.send(msg)

    def _find_client(self, name):
        for c in self.clients.values():
            if c.player_name == name:
                return c
        return None

    def _leave_game(self, client, game_id):
        g = self.games.get(game_id)
        if g:
            g.remove_player(client.player_name)
            self._broadcast_game(game_id, {
                'type': 'player_left',
                'player_name': client.player_name,
                'game_id': game_id
            })
            with self.lock:
                if game_id in self.player_games.get(client.player_name, []):
                    self.player_games[client.player_name].remove(game_id)


def main():
    parser = argparse.ArgumentParser(description="Lords of the Galaxy Legacy TCP Server")
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=5555)
    args = parser.parse_args()
    server = LegacyServer(host=args.host, port=args.port)
    server.start()


if __name__ == "__main__":
    main()
