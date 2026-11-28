"""
Network protocol definitions for the Lords of the Galaxy multiplayer server.

Messages are JSON objects separated by newlines, sent over TCP.

Message types:
  Client -> Server:
    login           - {type, player_name}
    create_game     - {type}
    join_game       - {type, game_id}
    list_games      - {type}
    game_action     - {type, game_id, action, ...}
    send_message    - {type, recipient, text}
    leave_game      - {type, game_id}

  Server -> Client:
    login_ok        - {type, player_id}
    game_created    - {type, game_id}
    game_list       - {type, games: [...]}
    game_state      - {type, state: {...}}
    chat            - {type, sender, text}
    error           - {type, text}
    player_joined   - {type, player_name, game_id}
    player_left     - {type, player_name, game_id}
"""

import json
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


def encode_message(msg: Dict[str, Any]) -> bytes:
    """Encode a message dict to bytes (JSON + newline)."""
    return (json.dumps(msg) + '\n').encode('utf-8')


def decode_message(data: bytes) -> Optional[Dict[str, Any]]:
    """Decode bytes to a message dict."""
    try:
        return json.loads(data.decode('utf-8').strip())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


# ── Message builders ───────────────────────────────────────────────────
def msg_login(player_name: str) -> dict:
    return {'type': 'login', 'player_name': player_name}

def msg_login_ok(player_id: str) -> dict:
    return {'type': 'login_ok', 'player_id': player_id}

def msg_create_game() -> dict:
    return {'type': 'create_game'}

def msg_game_created(game_id: str) -> dict:
    return {'type': 'game_created', 'game_id': game_id}

def msg_join_game(game_id: str) -> dict:
    return {'type': 'join_game', 'game_id': game_id}

def msg_list_games() -> dict:
    return {'type': 'list_games'}

def msg_game_list(games: list) -> dict:
    return {'type': 'game_list', 'games': games}

def msg_game_action(game_id: str, action: str, **kwargs) -> dict:
    msg = {'type': 'game_action', 'game_id': game_id, 'action': action}
    msg.update(kwargs)
    return msg

def msg_game_state(state: dict) -> dict:
    return {'type': 'game_state', 'state': state}

def msg_send_message(recipient: str, text: str) -> dict:
    return {'type': 'send_message', 'recipient': recipient, 'text': text}

def msg_chat(sender: str, text: str) -> dict:
    return {'type': 'chat', 'sender': sender, 'text': text}

def msg_leave_game(game_id: str) -> dict:
    return {'type': 'leave_game', 'game_id': game_id}

def msg_player_joined(player_name: str, game_id: str) -> dict:
    return {'type': 'player_joined', 'player_name': player_name, 'game_id': game_id}

def msg_player_left(player_name: str, game_id: str) -> dict:
    return {'type': 'player_left', 'player_name': player_name, 'game_id': game_id}

def msg_error(text: str) -> dict:
    return {'type': 'error', 'text': text}
