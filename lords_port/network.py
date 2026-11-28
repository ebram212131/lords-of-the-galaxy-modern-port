"""
Network client for multiplayer mode.

Connects to the Lords of the Galaxy server for online games.
The server address is configurable via the PortHelper (wxPython) tool
and stored in config.json.
"""

import socket
import json
import threading
from typing import Optional, Callable
import config as cfg


class NetworkClient:
    """Client for connecting to the multiplayer server."""

    def __init__(self, server_address: str = None):
        self.server_address = server_address or cfg.DEFAULT_SERVER_ADDR
        self.socket: Optional[socket.socket] = None
        self.connected = False
        self.player_name = ""
        self.game_id = ""
        self._recv_thread = None
        self._running = False
        self._message_handlers = {}

    def connect(self, player_name: str) -> bool:
        """Connect to the server."""
        self.player_name = player_name
        host, port = self._parse_address(self.server_address)

        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(10)
            self.socket.connect((host, port))
            self.socket.settimeout(None)
            self.connected = True
            self._running = True

            # Start receiver thread
            self._recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
            self._recv_thread.start()

            # Send login
            self._send({
                'type': 'login',
                'player_name': player_name,
            })
            return True
        except Exception as e:
            print(f"[Network] Connect failed: {e}")
            self.connected = False
            return False

    def disconnect(self):
        """Disconnect from the server."""
        self._running = False
        self.connected = False
        if self.socket:
            try:
                self.socket.close()
            except Exception:
                pass
            self.socket = None

    def _parse_address(self, addr: str):
        """Parse 'host:port' string."""
        if ':' in addr:
            host, port = addr.rsplit(':', 1)
            return host, int(port)
        return addr, cfg.DEFAULT_SERVER_PORT

    def _send(self, data: dict):
        """Send a JSON message to the server."""
        if not self.socket or not self.connected:
            return
        try:
            msg = json.dumps(data) + '\n'
            self.socket.sendall(msg.encode('utf-8'))
        except Exception as e:
            print(f"[Network] Send failed: {e}")
            self.connected = False

    def _recv_loop(self):
        """Receive loop running in a separate thread."""
        buf = ""
        while self._running and self.socket:
            try:
                data = self.socket.recv(4096).decode('utf-8')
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
            except Exception as e:
                print(f"[Network] Recv error: {e}")
                break
        self.connected = False

    def _handle_message(self, msg: dict):
        """Handle a message from the server."""
        msg_type = msg.get('type', '')
        handler = self._message_handlers.get(msg_type)
        if handler:
            handler(msg)

    def register_handler(self, msg_type: str, handler: Callable):
        """Register a handler for a message type."""
        self._message_handlers[msg_type] = handler

    # ── API Methods ────────────────────────────────────────────────────
    def create_game(self):
        """Create a new online game."""
        self._send({'type': 'create_game'})

    def join_game(self, game_id: str):
        """Join an existing online game."""
        self.game_id = game_id
        self._send({'type': 'join_game', 'game_id': game_id})

    def list_games(self):
        """Request the list of available games."""
        self._send({'type': 'list_games'})

    def send_action(self, action: str, **kwargs):
        """Send a game action to the server."""
        msg = {'type': 'game_action', 'action': action, 'game_id': self.game_id}
        msg.update(kwargs)
        self._send(msg)

    def send_message(self, recipient: str, text: str):
        """Send a chat message to another player."""
        self._send({
            'type': 'send_message',
            'recipient': recipient,
            'text': text,
        })

    def leave_game(self):
        """Leave the current game."""
        self._send({'type': 'leave_game', 'game_id': self.game_id})
        self.game_id = ""

    # ── Convenience Actions ────────────────────────────────────────────
    def move_next(self):
        self.send_action('move_next')

    def buy_planet(self, position: int):
        self.send_action('buy_planet', position=position)

    def buy_ship_resource(self, resource: str, amount: int):
        self.send_action('buy_ship_resource', resource=resource, amount=amount)

    def buy_planet_resource(self, position: int, resource: str, amount: int):
        self.send_action('buy_planet_resource', position=position,
                         resource=resource, amount=amount)

    def return_planet(self, position: int):
        self.send_action('return_planet', position=position)

    def use_sos(self):
        self.send_action('sos')

    def teleport(self, destination: str):
        self.send_action('teleport', destination=destination)

    def bank_send(self, amount: int):
        self.send_action('bank_send', amount=amount)

    def bank_get(self, amount: int):
        self.send_action('bank_get', amount=amount)

    def loan_get(self, amount: int):
        self.send_action('loan_get', amount=amount)

    def loan_repay(self, amount: int):
        self.send_action('loan_repay', amount=amount)
