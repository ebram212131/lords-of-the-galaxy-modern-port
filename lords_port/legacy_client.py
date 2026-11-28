"""
Legacy client - connects ONLY to the legacy TCP server.

This module simulates an old-style client that can only use the legacy
TCP protocol. It's used for backward compatibility testing.

The NEW client (client.py + network_client.py) can connect to both
legacy and WebSocket servers.
"""

import json
import socket
import threading
from typing import Optional, Callable
import config as cfg


class LegacyClient:
    """Legacy TCP-only client for backward compatibility."""

    def __init__(self, server_address: str = None):
        self.server_address = server_address or cfg.DEFAULT_SERVER_ADDR
        self.socket: Optional[socket.socket] = None
        self.connected = False
        self.player_name = ""
        self.game_id = ""
        self._running = False
        self._handlers = {}
        self._buf = ""

    def connect(self, player_name: str) -> bool:
        """Connect to the legacy TCP server ONLY."""
        self.player_name = player_name
        host, port = self._parse_address(self.server_address)
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(5)
            self.socket.connect((host, port))
            self.socket.settimeout(None)
            self.connected = True
            self._running = True
            t = threading.Thread(target=self._recv_loop, daemon=True)
            t.start()
            self._send({'type': 'login', 'player_name': player_name})
            return True
        except Exception as e:
            print(f"[LegacyClient] Connect failed: {e}")
            return False

    def disconnect(self):
        self._running = False
        self.connected = False
        if self.socket:
            try: self.socket.close()
            except: pass
            self.socket = None

    def _parse_address(self, addr):
        if ':' in addr:
            h, p = addr.rsplit(':', 1)
            return h, int(p)
        return addr, cfg.DEFAULT_SERVER_PORT

    def _send(self, data: dict):
        if not self.socket or not self.connected:
            return
        try:
            self.socket.sendall((json.dumps(data) + '\n').encode('utf-8'))
        except Exception as e:
            print(f"[LegacyClient] Send failed: {e}")
            self.connected = False

    def _recv_loop(self):
        while self._running and self.socket:
            try:
                data = self.socket.recv(4096).decode('utf-8')
                if not data:
                    break
                self._buf += data
                while '\n' in self._buf:
                    line, self._buf = self._buf.split('\n', 1)
                    if line.strip():
                        try:
                            msg = json.loads(line)
                            self._handle(msg)
                        except json.JSONDecodeError:
                            pass
            except Exception:
                break
        self.connected = False

    def _handle(self, msg: dict):
        mtype = msg.get('type', '')
        h = self._handlers.get(mtype)
        if h:
            h(msg)

    def register_handler(self, mtype: str, handler: Callable):
        self._handlers[mtype] = handler

    # ── API (same as unified client) ───────────────────────────────────
    def create_game(self, difficulty=2):
        self._send({'type': 'create_game', 'difficulty': difficulty})

    def join_game(self, game_id):
        self.game_id = game_id
        self._send({'type': 'join_game', 'game_id': game_id})

    def list_games(self):
        self._send({'type': 'list_games'})

    def start_game(self):
        self._send({'type': 'start_game', 'game_id': self.game_id})

    def send_action(self, action, **kw):
        msg = {'type': 'game_action', 'action': action, 'game_id': self.game_id}
        msg.update(kw)
        self._send(msg)

    def send_chat(self, recipient, text):
        self._send({'type': 'send_message', 'recipient': recipient, 'text': text})

    def leave_game(self):
        self._send({'type': 'leave_game', 'game_id': self.game_id})
        self.game_id = ""

    # ── Score API ──────────────────────────────────────────────────────
    def send_score(self, score, difficulty=1):
        """Submit a score to the server leaderboard."""
        self._send({
            'type': 'send_score',
            'score': score,
            'difficulty': difficulty,
            'player_name': self.player_name,
        })

    def get_scores(self, count=10):
        """Request the server leaderboard."""
        self._send({'type': 'get_scores', 'count': count})
