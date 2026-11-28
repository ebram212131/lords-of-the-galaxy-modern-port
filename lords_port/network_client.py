"""
Unified network client that can connect to either:
  - Legacy TCP server (line-delimited JSON)
  - WebSocket server (modern real-time)

The new client supports both protocols. The legacy client (old game binary)
can only connect to the legacy TCP server.
"""

import json
import socket
import threading
import time
from typing import Optional, Callable
import config as cfg


class UnifiedNetworkClient:
    """Network client supporting both legacy TCP and WebSocket protocols."""

    def __init__(self, server_address: str = None, protocol: str = 'auto'):
        """
        Args:
            server_address: 'host:port' string
            protocol: 'legacy', 'websocket', or 'auto' (try websocket first)
        """
        self.server_address = server_address or cfg.DEFAULT_SERVER_ADDR
        self.protocol = protocol
        self.connected = False
        self.player_name = ""
        self.game_id = ""
        self._legacy_socket = None
        self._ws_socket = None
        self._recv_thread = None
        self._running = False
        self._handlers = {}
        self._actual_protocol = None

    def connect(self, player_name: str) -> bool:
        """Connect to the server."""
        self.player_name = player_name
        host, port = self._parse_address(self.server_address)

        if self.protocol in ('websocket', 'auto'):
            if self._try_websocket(host, port):
                self._actual_protocol = 'websocket'
                self.connected = True
                self._start_recv_loop()
                self._send({'type': 'login', 'player_name': player_name})
                return True

        if self.protocol in ('legacy', 'auto'):
            if self._try_legacy(host, port):
                self._actual_protocol = 'legacy'
                self.connected = True
                self._start_recv_loop()
                self._send({'type': 'login', 'player_name': player_name})
                return True

        return False

    def _try_legacy(self, host, port) -> bool:
        """Try to connect via legacy TCP."""
        try:
            self._legacy_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._legacy_socket.settimeout(5)
            self._legacy_socket.connect((host, port))
            self._legacy_socket.settimeout(None)
            return True
        except Exception:
            self._legacy_socket = None
            return False

    def _try_websocket(self, host, port) -> bool:
        """Try to connect via WebSocket."""
        try:
            import websocket
            ws_url = f"ws://{host}:{port}"
            self._ws_socket = websocket.create_connection(ws_url, timeout=5)
            return True
        except Exception:
            self._ws_socket = None
            return False

    def disconnect(self):
        """Disconnect from the server."""
        self._running = False
        self.connected = False
        if self._legacy_socket:
            try: self._legacy_socket.close()
            except: pass
            self._legacy_socket = None
        if self._ws_socket:
            try: self._ws_socket.close()
            except: pass
            self._ws_socket = None

    def _parse_address(self, addr):
        if ':' in addr:
            host, port = addr.rsplit(':', 1)
            return host, int(port)
        return addr, cfg.DEFAULT_SERVER_PORT

    def _send(self, data: dict):
        """Send a message."""
        msg = json.dumps(data)
        try:
            if self._actual_protocol == 'websocket' and self._ws_socket:
                self._ws_socket.send(msg)
            elif self._actual_protocol == 'legacy' and self._legacy_socket:
                self._legacy_socket.sendall((msg + '\n').encode('utf-8'))
        except Exception as e:
            print(f"[Net] Send failed: {e}")
            self.connected = False

    def _start_recv_loop(self):
        """Start the receive loop in a thread."""
        self._running = True
        self._recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
        self._recv_thread.start()

    def _recv_loop(self):
        """Receive loop."""
        if self._actual_protocol == 'websocket':
            self._ws_recv_loop()
        elif self._actual_protocol == 'legacy':
            self._legacy_recv_loop()

    def _ws_recv_loop(self):
        """WebSocket receive loop."""
        while self._running and self._ws_socket:
            try:
                msg = self._ws_socket.recv()
                if not msg:
                    break
                if isinstance(msg, bytes):
                    msg = msg.decode('utf-8')
                try:
                    data = json.loads(msg)
                    self._handle_message(data)
                except json.JSONDecodeError:
                    pass
            except Exception:
                break
        self.connected = False

    def _legacy_recv_loop(self):
        """Legacy TCP receive loop."""
        buf = ""
        while self._running and self._legacy_socket:
            try:
                data = self._legacy_socket.recv(4096).decode('utf-8')
                if not data:
                    break
                buf += data
                while '\n' in buf:
                    line, buf = buf.split('\n', 1)
                    if line.strip():
                        try:
                            msg = json.loads(line)
                            self._handle_message(msg)
                        except json.JSONDecodeError:
                            pass
            except Exception:
                break
        self.connected = False

    def _handle_message(self, msg: dict):
        """Handle a received message."""
        mtype = msg.get('type', '')
        handler = self._handlers.get(mtype)
        if handler:
            handler(msg)

    def register_handler(self, msg_type: str, handler: Callable):
        """Register a handler for a message type."""
        self._handlers[msg_type] = handler

    @property
    def active_protocol(self):
        return self._actual_protocol

    # ── API Methods ────────────────────────────────────────────────────
    def create_game(self, difficulty=2):
        self._send({'type': 'create_game', 'difficulty': difficulty})

    def join_game(self, game_id):
        self.game_id = game_id
        self._send({'type': 'join_game', 'game_id': game_id})

    def list_games(self):
        self._send({'type': 'list_games'})

    def start_game(self):
        self._send({'type': 'start_game', 'game_id': self.game_id})

    def send_action(self, action: str, **kwargs):
        msg = {'type': 'game_action', 'action': action, 'game_id': self.game_id}
        msg.update(kwargs)
        self._send(msg)

    def send_chat(self, recipient: str, text: str):
        self._send({'type': 'send_message', 'recipient': recipient, 'text': text})

    def leave_game(self):
        self._send({'type': 'leave_game', 'game_id': self.game_id})
        self.game_id = ""

    # ── Convenience ────────────────────────────────────────────────────
    def move_next(self):
        self.send_action('move_next')

    def move_complete(self, success):
        self.send_action('move_complete', success=success)

    def buy_planet(self, position):
        self.send_action('buy_planet', position=position)

    def buy_ship_resource(self, resource, amount):
        self.send_action('buy_ship_resource', resource=resource, amount=amount)

    def buy_planet_resource(self, position, resource, amount):
        self.send_action('buy_planet_resource', position=position,
                         resource=resource, amount=amount)

    def return_planet(self, position):
        self.send_action('return_planet', position=position)

    def use_sos(self):
        self.send_action('sos')

    def teleport(self, destination):
        self.send_action('teleport', destination=destination)

    def bank_send(self, amount):
        self.send_action('bank_send', amount=amount)

    def bank_get(self, amount):
        self.send_action('bank_get', amount=amount)

    def loan_get(self, amount):
        self.send_action('loan_get', amount=amount)

    def loan_repay(self, amount):
        self.send_action('loan_repay', amount=amount)

    def exchange(self):
        self.send_action('exchange')

    def enemy_attack_result(self, enemy_type, won):
        self.send_action('enemy_attack', enemy_type=enemy_type, won=won)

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
