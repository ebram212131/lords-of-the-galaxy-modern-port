"""
Lords of the Galaxy - Multiplayer Server
=========================================

A TCP server that hosts online games. Multiple clients connect and
play together. The server maintains game state and broadcasts updates.

Usage:
    python server.py [--host 0.0.0.0] [--port 5555]

The server address is configurable by clients via the PortHelper tool.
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

# Add parent dir to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg
from server.protocol import (encode_message, decode_message,
    msg_login_ok, msg_game_created, msg_game_list, msg_game_state,
    msg_chat, msg_player_joined, msg_player_left, msg_error)
from game_model import GameModel
from config import Difficulty


class ClientConnection:
    """Represents a connected client."""

    def __init__(self, conn, addr, client_id):
        self.conn = conn
        self.addr = addr
        self.client_id = client_id
        self.player_name = ""
        self.current_game = None
        self.buffer = ""
        self.alive = True

    def send(self, msg: dict):
        """Send a JSON message to this client."""
        try:
            self.conn.sendall(encode_message(msg))
        except Exception as e:
            print(f"[Server] Send to {self.addr} failed: {e}")
            self.alive = False

    def recv_message(self):
        """Receive a single message (blocking). Returns dict or None."""
        while '\n' not in self.buffer:
            try:
                data = self.conn.recv(4096).decode('utf-8')
                if not data:
                    return None
                self.buffer += data
            except Exception:
                return None

        line, self.buffer = self.buffer.split('\n', 1)
        return decode_message(line.encode('utf-8'))


class OnlineGame:
    """An online game session."""

    def __init__(self, game_id, creator_name):
        self.game_id = game_id
        self.creator = creator_name
        self.players = []          # list of player names
        self.model = None          # GameModel (created when game starts)
        self.started = False
        self.messages = []         # chat messages
        self.circles = defaultdict(int)  # player_name -> circles completed
        self.lock = threading.Lock()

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

    def start_game(self, difficulty=Difficulty.NORMAL):
        """Start the game."""
        self.model = GameModel(
            player_name=self.players[0],
            difficulty=difficulty,
            num_ai_players=0  # no AI in online mode
        )
        # Add all online players
        for p in self.players[1:]:
            self.model.players[p] = type(self.model.players[self.players[0]])(name=p)
            self.model.turn_order.append(p)
        self.started = True

    def to_dict(self):
        return {
            'game_id': self.game_id,
            'creator': self.creator,
            'players': self.players,
            'started': self.started,
            'player_count': len(self.players),
        }


class LordsServer:
    """Main multiplayer server."""

    def __init__(self, host='0.0.0.0', port=cfg.DEFAULT_SERVER_PORT):
        self.host = host
        self.port = port
        self.clients = {}           # client_id -> ClientConnection
        self.games = {}             # game_id -> OnlineGame
        self.player_games = {}      # player_name -> [game_ids]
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

        print(f"[Server] Lords of the Galaxy server running on {self.host}:{self.port}")
        print(f"[Server] Press Ctrl+C to stop")

        try:
            while self.running:
                try:
                    conn, addr = self.socket.accept()
                    client_id = str(self._next_id)
                    self._next_id += 1
                    client = ClientConnection(conn, addr, client_id)
                    with self.lock:
                        self.clients[client_id] = client
                    thread = threading.Thread(
                        target=self._handle_client, args=(client,), daemon=True
                    )
                    thread.start()
                    print(f"[Server] Client connected: {addr} (id={client_id})")
                except OSError:
                    break
        except KeyboardInterrupt:
            print("\n[Server] Shutting down...")
        finally:
            self.stop()

    def stop(self):
        """Stop the server."""
        self.running = False
        for client in self.clients.values():
            try:
                client.conn.close()
            except Exception:
                pass
        if self.socket:
            self.socket.close()
        print("[Server] Server stopped.")

    def _handle_client(self, client: ClientConnection):
        """Handle a single client connection."""
        try:
            while client.alive and self.running:
                msg = client.recv_message()
                if msg is None:
                    break
                self._process_message(client, msg)
        except Exception as e:
            print(f"[Server] Client {client.addr} error: {e}")
            traceback.print_exc()
        finally:
            self._disconnect_client(client)

    def _disconnect_client(self, client: ClientConnection):
        """Handle client disconnection."""
        with self.lock:
            # Remove from games
            if client.player_name:
                for gid in list(self.player_games.get(client.player_name, [])):
                    game = self.games.get(gid)
                    if game:
                        game.remove_player(client.player_name)
                        self._broadcast_to_game(gid, msg_player_left(client.player_name, gid))
                self.player_games.pop(client.player_name, None)
            self.clients.pop(client.client_id, None)

        try:
            client.conn.close()
        except Exception:
            pass
        print(f"[Server] Client disconnected: {client.addr}")

    def _process_message(self, client: ClientConnection, msg: dict):
        """Process a message from a client."""
        msg_type = msg.get('type', '')

        if msg_type == 'login':
            client.player_name = msg.get('player_name', f'Player{client.client_id}')
            client.send(msg_login_ok(client.client_id))
            print(f"[Server] Login: {client.player_name}")

        elif msg_type == 'create_game':
            game_id = str(uuid.uuid4())[:8]
            game = OnlineGame(game_id, client.player_name)
            game.add_player(client.player_name)
            with self.lock:
                self.games[game_id] = game
                self.player_games.setdefault(client.player_name, []).append(game_id)
            client.send(msg_game_created(game_id))
            print(f"[Server] Game created: {game_id} by {client.player_name}")

        elif msg_type == 'join_game':
            game_id = msg.get('game_id')
            game = self.games.get(game_id)
            if game and game.add_player(client.player_name):
                with self.lock:
                    self.player_games.setdefault(client.player_name, []).append(game_id)
                self._broadcast_to_game(game_id,
                    msg_player_joined(client.player_name, game_id))
                client.send(msg_game_state(game.to_dict()))
            else:
                client.send(msg_error("Cannot join game (full or not found)"))

        elif msg_type == 'list_games':
            games_list = [g.to_dict() for g in self.games.values()]
            client.send(msg_game_list(games_list))

        elif msg_type == 'game_action':
            self._handle_game_action(client, msg)

        elif msg_type == 'send_message':
            recipient = msg.get('recipient')
            text = msg.get('text', '')
            self._send_chat(client.player_name, recipient, text)

        elif msg_type == 'leave_game':
            game_id = msg.get('game_id')
            self._leave_game(client, game_id)

        else:
            client.send(msg_error(f"Unknown message type: {msg_type}"))

    def _handle_game_action(self, client: ClientConnection, msg: dict):
        """Handle a game action from a client."""
        game_id = msg.get('game_id')
        action = msg.get('action')
        game = self.games.get(game_id)

        if not game or not game.model:
            client.send(msg_error("Game not found or not started"))
            return

        player_name = client.player_name
        model = game.model

        with game.lock:
            try:
                if action == 'move_next':
                    move_info, m = model.move_to_next_planet(player_name)
                    if move_info:
                        # In online mode, the client handles the mini-game
                        # and sends back the result
                        client.send(msg_game_state({
                            'action': 'move_start',
                            'move_info': {
                                'steps': move_info['steps'],
                                'target_position': move_info['target_position'],
                                'movement_type': move_info['movement_type'],
                            }
                        }))
                elif action == 'move_complete':
                    success = msg.get('success', False)
                    result = model.complete_move(player_name, game.model.move_info or {}, success)
                    self._broadcast_game_state(game_id)
                elif action == 'buy_planet':
                    pos = msg.get('position')
                    ok, m = model.buy_planet(player_name, pos)
                    self._broadcast_game_state(game_id)
                elif action == 'buy_ship_resource':
                    r = msg.get('resource')
                    amt = msg.get('amount')
                    ok, m = model.buy_ship_resource(player_name, model.players[player_name].position, r, amt)
                    self._broadcast_game_state(game_id)
                elif action == 'buy_planet_resource':
                    pos = msg.get('position')
                    r = msg.get('resource')
                    amt = msg.get('amount')
                    ok, m = model.buy_planet_resource(player_name, pos, r, amt)
                    self._broadcast_game_state(game_id)
                elif action == 'return_planet':
                    pos = msg.get('position')
                    ok, m = model.return_planet(player_name, pos)
                    self._broadcast_game_state(game_id)
                elif action == 'sos':
                    m = model.use_sos(player_name)
                    self._broadcast_game_state(game_id)
                elif action == 'teleport':
                    dest = msg.get('destination')
                    ok, m = model.teleport(player_name, dest)
                    self._broadcast_game_state(game_id)
                elif action == 'bank_send':
                    amt = msg.get('amount')
                    ok, m = model.send_to_bank(player_name, amt)
                    self._broadcast_game_state(game_id)
                elif action == 'bank_get':
                    amt = msg.get('amount')
                    ok, m = model.get_from_bank(player_name, amt)
                    self._broadcast_game_state(game_id)
                elif action == 'loan_get':
                    amt = msg.get('amount')
                    ok, m = model.get_loan(player_name, amt)
                    self._broadcast_game_state(game_id)
                elif action == 'loan_repay':
                    amt = msg.get('amount')
                    ok, m = model.repay_loan(player_name, amt)
                    self._broadcast_game_state(game_id)
                else:
                    client.send(msg_error(f"Unknown action: {action}"))
            except Exception as e:
                client.send(msg_error(f"Action failed: {e}"))

    def _broadcast_game_state(self, game_id):
        """Broadcast the current game state to all players in a game."""
        game = self.games.get(game_id)
        if not game or not game.model:
            return
        state = game.model.get_state_snapshot()
        for pname in game.players:
            client = self._find_client_by_name(pname)
            if client:
                client.send(msg_game_state(state))

    def _broadcast_to_game(self, game_id, msg):
        """Broadcast a message to all clients in a game."""
        game = self.games.get(game_id)
        if not game:
            return
        for pname in game.players:
            client = self._find_client_by_name(pname)
            if client:
                client.send(msg)

    def _find_client_by_name(self, name):
        """Find a client connection by player name."""
        for c in self.clients.values():
            if c.player_name == name:
                return c
        return None

    def _send_chat(self, sender, recipient, text):
        """Send a chat message to a recipient."""
        client = self._find_client_by_name(recipient)
        if client:
            client.send(msg_chat(sender, text))
        else:
            sender_client = self._find_client_by_name(sender)
            if sender_client:
                sender_client.send(msg_error(f"Player '{recipient}' not found"))

    def _leave_game(self, client: ClientConnection, game_id):
        """Handle a player leaving a game."""
        game = self.games.get(game_id)
        if game:
            game.remove_player(client.player_name)
            self._broadcast_to_game(game_id, msg_player_left(client.player_name, game_id))
            with self.lock:
                if client.player_name in self.player_games:
                    if game_id in self.player_games[client.player_name]:
                        self.player_games[client.player_name].remove(game_id)


def main():
    """Server entry point."""
    parser = argparse.ArgumentParser(description="Lords of the Galaxy Server")
    parser.add_argument('--host', default='0.0.0.0', help='Bind host (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=cfg.DEFAULT_SERVER_PORT,
                        help=f'Port (default: {cfg.DEFAULT_SERVER_PORT})')
    args = parser.parse_args()

    server = LordsServer(host=args.host, port=args.port)
    server.start()


if __name__ == "__main__":
    main()
