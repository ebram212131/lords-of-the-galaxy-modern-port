#!/usr/bin/env python3
"""
Port Review Script - reads the port code 10 times and checks for issues.

Each pass focuses on a different aspect:
1. Syntax/import errors
2. Game logic correctness (vs help.txt rules)
3. Menu system completeness
4. Movement mini-games
5. Enemy combat
6. Economy/banking
7. Network protocol consistency
8. Server compatibility (legacy vs websocket)
9. Audio file path correctness
10. Edge cases and missing features
"""

import os
import sys
import ast
import importlib
import json

PORT_DIR = '/home/z/my-project/work/port'
LORDS_DIR = os.path.join(PORT_DIR, 'lords_port')
SERVER_DIR = os.path.join(PORT_DIR, 'server')
TESTS_DIR = os.path.join(PORT_DIR, 'tests')

sys.path.insert(0, LORDS_DIR)
sys.path.insert(0, SERVER_DIR)
sys.path.insert(0, PORT_DIR)

issues = []

def log_issue(pass_num, file, issue):
    issues.append(f"Pass {pass_num} - {file}: {issue}")

# ── Pass 1: Syntax and import errors ──────────────────────────────────
print("Pass 1: Syntax and import errors...")
for root, dirs, files in os.walk(LORDS_DIR):
    for f in files:
        if f.endswith('.py'):
            path = os.path.join(root, f)
            rel = os.path.relpath(path, LORDS_DIR)
            try:
                with open(path) as fh:
                    ast.parse(fh.read())
            except SyntaxError as e:
                log_issue(1, rel, f"SyntaxError: {e}")

for root, dirs, files in os.walk(SERVER_DIR):
    for f in files:
        if f.endswith('.py'):
            path = os.path.join(root, f)
            rel = os.path.relpath(path, SERVER_DIR)
            try:
                with open(path) as fh:
                    ast.parse(fh.read())
            except SyntaxError as e:
                log_issue(1, rel, f"SyntaxError: {e}")

# ── Pass 2: Game logic vs help.txt rules ──────────────────────────────
print("Pass 2: Game logic correctness...")
import config as cfg

# Check board size
assert cfg.BOARD_SIZE == 65, "Board should be 65 planets"
# Check planet counts sum
total = sum(cfg.PLANET_COUNTS.values())
assert total == 65, f"Planet counts sum to {total}, should be 65"
# Check starting cash
assert cfg.STARTING_CASH == 3000, "Starting cash should be 3000"
# Check max players
assert cfg.MAX_PLAYERS == 6, "Max players should be 6"
# Check circle bonus
assert cfg.CIRCLE_COMPLETION_BONUS == 250, "Circle bonus should be 250"
# Check rent
assert cfg.RENT_PER_PLANET == 20, "Rent should be 20"
assert cfg.RENT_TELEPORT_TRUCK == 40, "Teleport/truck rent should be 40"
# Check SOS cost
assert cfg.SOS_COST == 100, "SOS cost should be 100"
# Check teleport/truck costs
assert cfg.TELEPORT_COST == 30, "Teleport cost should be 30"
assert cfg.TRUCK_COST == 50, "Truck cost should be 50"
# Check loan limits
assert cfg.MAX_LOAN == 3000, "Max loan should be 3000"
assert cfg.LOAN_CASH_LIMIT == 500, "Loan cash limit should be 500"
# Check bank transfer limits
assert cfg.BANK_TRANSFER_MIN == 100, "Bank transfer min should be 100"
assert cfg.BANK_TRANSFER_MAX == 1000, "Bank transfer max should be 1000"

# ── Pass 3: Menu system completeness ──────────────────────────────────
print("Pass 3: Menu system...")
from menus import MenuBuilder

# Main menu should have 8 items
mm = MenuBuilder.build_main_menu()
assert len(mm.items) == 8, f"Main menu has {len(mm.items)} items, should be 8"

# Check all main menu actions
actions = [item.action for item in mm.items]
expected = ['start_game', 'game_manager', 'learn_sounds', 'training',
            'send_score', 'test_speakers', 'get_id', 'quit']
for a in expected:
    assert a in actions, f"Missing main menu action: {a}"

# ── Pass 4: Movement mini-games ───────────────────────────────────────
print("Pass 4: Movement mini-games...")
from movement import (create_movement_game, MeteoritesGame, GalaxyCurvesGame,
                      MazeOfTimeGame, LightJumpGame, PulsarsGame, MOVEMENT_GAMES)
assert len(MOVEMENT_GAMES) == 5, f"Expected 5 movement games, got {len(MOVEMENT_GAMES)}"

# ── Pass 5: Enemy combat ──────────────────────────────────────────────
print("Pass 5: Enemy combat...")
from enemies import (create_combat, GalaxyMonsterCombat, GalaxyPirateCombat,
                     EnemyRobotCombat, COMBAT_CLASSES, random_enemy_type)
assert len(COMBAT_CLASSES) == 3, f"Expected 3 enemy types, got {len(COMBAT_CLASSES)}"

# ── Pass 6: Economy and banking ───────────────────────────────────────
print("Pass 6: Economy...")
from game_model import GameModel
gm = GameModel(player_name="Test", difficulty=1, num_ai_players=1, seed=42)
p = gm.players["Test"]
assert p.cash == 3000
assert p.bank == 0
assert p.loan == 0

# Test all banking operations
ok, _ = gm.send_to_bank("Test", 500)
assert ok and p.bank == 500
ok, _ = gm.get_from_bank("Test", 200)
assert ok and p.bank == 300
p.cash = 100
ok, _ = gm.get_loan("Test", 1000)
assert ok and p.loan == 1000
ok, _ = gm.repay_loan("Test", 500)
assert ok and p.loan == 500

# Test exchange
ok, msg = gm.exchange_money("Test")
assert ok

# ── Pass 7: Network protocol consistency ──────────────────────────────
print("Pass 7: Network protocol...")
from network_client import UnifiedNetworkClient
from legacy_client import LegacyClient
# Both should have same API methods
unified_methods = [m for m in dir(UnifiedNetworkClient) if not m.startswith('_')]
legacy_methods = [m for m in dir(LegacyClient) if not m.startswith('_')]
for m in ['connect', 'disconnect', 'create_game', 'join_game', 'list_games',
          'send_action', 'send_chat', 'leave_game', 'register_handler']:
    assert m in unified_methods, f"Unified client missing: {m}"
    assert m in legacy_methods, f"Legacy client missing: {m}"

# ── Pass 8: Server compatibility ──────────────────────────────────────
print("Pass 8: Server compatibility...")
# Check legacy server
import importlib.util
spec = importlib.util.spec_from_file_location("legacy_server",
    os.path.join(SERVER_DIR, 'legacy_server.py'))
legacy_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy_mod)
assert hasattr(legacy_mod, 'LegacyServer')

spec = importlib.util.spec_from_file_location("websocket_server",
    os.path.join(SERVER_DIR, 'websocket_server.py'))
ws_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ws_mod)
assert hasattr(ws_mod, 'WebSocketServer')

# ── Pass 9: Audio file paths ──────────────────────────────────────────
print("Pass 9: Audio file paths...")
audio_dir = os.path.join(PORT_DIR, 'audio')
if os.path.exists(audio_dir):
    wav_count = 0
    for root, dirs, files in os.walk(audio_dir):
        for f in files:
            if f.endswith('.wav') or f.endswith('.WAV'):
                wav_count += 1
    assert wav_count > 100, f"Only {wav_count} audio files, expected >100"

# Check that key audio files exist
key_files = [
    'menu/game.wav', 'menu/QUIT.wav', 'menu/learn.wav',
    'game/game_over.wav', 'game/made_it.wav', 'game/not_enough.wav',
]
for kf in key_files:
    path = os.path.join(audio_dir, kf)
    if not os.path.exists(path):
        # Try case-insensitive
        parts = kf.split('/')
        cur = audio_dir
        found = True
        for part in parts:
            match = None
            if os.path.isdir(cur):
                for f in os.listdir(cur):
                    if f.lower() == part.lower():
                        match = os.path.join(cur, f)
                        break
            if match:
                cur = match
            else:
                found = False
                break
        if not found:
            log_issue(9, kf, "Audio file missing")

# ── Pass 10: Edge cases and missing features ──────────────────────────
print("Pass 10: Edge cases...")

# Check that game_over menu exists
gom = MenuBuilder.build_game_over_menu()
assert len(gom.items) >= 3, "Game over menu should have at least 3 items"

# Check pause menu
pm = MenuBuilder.build_pause_menu()
assert len(pm.items) >= 2, "Pause menu should have at least 2 items"

# Check difficulty menu
dm = MenuBuilder.build_difficulty_menu()
assert len(dm.items) == 4, "Difficulty menu should have 4 items (3 difficulties + cancel)"

# Check save/load
from save_load import GameSave, ScoreSystem, ConfigCompat
gs = GameSave(save_dir='/tmp/test_saves')
assert gs is not None

# Check config compat
assert ConfigCompat.validate_login('abc123')
assert not ConfigCompat.validate_login('')
assert not ConfigCompat.validate_login('abcdefg')

# ── Summary ───────────────────────────────────────────────────────────
print()
print("=" * 60)
if issues:
    print(f"Found {len(issues)} issues:")
    for issue in issues:
        print(f"  - {issue}")
else:
    print("All 10 passes completed with no issues found!")
print("=" * 60)
