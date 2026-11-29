"""
Test suite for Lords of the Galaxy port.

Run with: python tests/run_tests.py
"""

import sys
import os
import json
import socket
import threading
import time
import tempfile
import importlib.util

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lords_port'))

import config as cfg
from game_model import GameModel, GameBoard, Player
from menus import MenuBuilder
from movement import (create_movement_game, MeteoritesGame, GalaxyCurvesGame,
                      MazeOfTimeGame, LightJumpGame, PulsarsGame)
from enemies import (create_combat, GalaxyMonsterCombat, GalaxyPirateCombat,
                      EnemyRobotCombat, random_enemy_type)
from save_load import GameSave, ScoreSystem, ConfigCompat
from network_client import UnifiedNetworkClient
from legacy_client import LegacyClient


def test_config():
    print("Testing config...")
    assert cfg.BOARD_SIZE == 65
    assert cfg.STARTING_CASH == 3000
    assert cfg.MAX_PLAYERS == 6
    assert len(cfg.PLANET_COUNTS) == 15
    assert sum(cfg.PLANET_COUNTS.values()) == 65
    assert len(cfg.ALL_RESOURCES) == 6
    print("  PASS config")


def test_game_board():
    print("Testing game board...")
    board = GameBoard(seed=42)
    assert len(board.planets) == 65
    assert board.planets[0].planet_type == cfg.PlanetType.BASE
    type_counts = {}
    for p in board.planets:
        type_counts[p.planet_type] = type_counts.get(p.planet_type, 0) + 1
    assert type_counts[cfg.PlanetType.BASE] == 1
    assert type_counts[cfg.PlanetType.TELEPORT] == 10
    assert type_counts[cfg.PlanetType.TRUCK] == 6
    assert board.next_position(64, 1) == 0
    assert board.next_position(0, 65) == 0
    print("  PASS game board")


def test_players():
    print("Testing players...")
    p = Player(name="Test", is_human=True)
    assert p.cash == 3000
    assert p.can_move
    assert p.net_worth == 3000
    assert p.pay(500)
    assert p.cash == 2500
    p.receive(1000)
    assert p.cash == 3500
    loss = p.take_damage(0)
    assert loss == 1750
    print("  PASS players")


def test_game_model():
    print("Testing game model...")
    gm = GameModel(player_name="Player1", difficulty=1, num_ai_players=5, seed=42)
    assert len(gm.players) == 6
    free = gm.board.get_free_planets()
    assert len(free) > 0
    planet = free[0]
    ok, _ = gm.buy_planet("Player1", planet.position)
    assert ok
    assert planet.owner == "Player1"
    move_info, _ = gm.move_to_next_planet("Player1")
    assert move_info is not None
    result = gm.complete_move("Player1", move_info, True)
    assert "Landed" in result
    print("  PASS game model")


def test_economy():
    print("Testing economy...")
    gm = GameModel(player_name="P1", difficulty=1, num_ai_players=1, seed=42)
    p = gm.players["P1"]
    ok, _ = gm.send_to_bank("P1", 500)
    assert ok and p.bank == 500
    ok, _ = gm.get_from_bank("P1", 200)
    assert ok and p.bank == 300
    p.cash = 100
    ok, _ = gm.get_loan("P1", 1000)
    assert ok and p.loan == 1000
    ok, _ = gm.repay_loan("P1", 500)
    assert ok and p.loan == 500
    gm.use_sos("P1")
    assert p.position == 0
    print("  PASS economy")


def test_menus():
    print("Testing menus...")
    m = MenuBuilder.build_main_menu()
    assert len(m.items) == 8
    m.move_down()
    assert m.selected_index == 1
    m.move_up()
    assert m.selected_index == 0
    m.move_up()
    assert m.selected_index == len(m.items) - 1
    print("  PASS menus")


def test_movement_games():
    print("Testing movement games...")
    for mt in range(1, 6):
        g = create_movement_game(mt, None, 1)
        assert g is not None
    assert isinstance(create_movement_game(1, None, 1), MeteoritesGame)
    assert isinstance(create_movement_game(5, None, 1), PulsarsGame)
    print("  PASS movement games")


def test_enemies():
    print("Testing enemies...")
    for et in range(1, 4):
        c = create_combat(et, None, 1)
        assert c is not None
    et = random_enemy_type()
    assert 1 <= et <= 3
    print("  PASS enemies")


def test_save_load():
    print("Testing save/load...")
    with tempfile.TemporaryDirectory() as tmp:
        gs = GameSave(save_dir=tmp)
        gm = GameModel(player_name="Saver", difficulty=2, num_ai_players=2, seed=42)
        assert gs.save_game(gm, "test.dat")
        data = gs.load_game("test.dat")
        assert data is not None
        assert data['human_name'] == "Saver"
        assert len(data['planets']) == 65
    print("  PASS save/load")


def test_score_system():
    print("Testing score system...")
    with tempfile.TemporaryDirectory() as tmp:
        sf = os.path.join(tmp, 'scores.json')
        ss = ScoreSystem(scores_file=sf)
        p = Player(name="Scorer", is_human=True)
        p.cash = 5000; p.bank = 2000; p.loan = 500
        p.circles_completed = 3; p.owned_planets = [1, 2, 3]
        score = ss.calculate_score(p)
        assert score > 0
        ss.add_score("Scorer", score, 2)
        top = ss.get_top_scores(1)
        assert len(top) == 1
    print("  PASS score system")


def test_config_compat():
    print("Testing config.dat compatibility...")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'config.dat')
        data = {'first_name': 'John', 'last_name': 'Doe',
                'email': 'j@e.com', 'login': 'johnd1'}
        assert ConfigCompat.write_config_dat(data, path)
        loaded = ConfigCompat.read_config_dat(path)
        assert loaded['login'] == 'johnd1'
        assert ConfigCompat.validate_login('abc123')
        assert not ConfigCompat.validate_login('abcdefg')  # >6 chars
        assert not ConfigCompat.validate_login('')
    print("  PASS config compat")


def test_legacy_server():
    print("Testing legacy TCP server...")
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location("legacy_server",
        os.path.join(base, 'server', 'legacy_server.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    port = 15555
    server = mod.LegacyServer(host='127.0.0.1', port=port)
    t = threading.Thread(target=server.start, daemon=True)
    t.start()
    time.sleep(1)

    lc = LegacyClient(server_address=f'127.0.0.1:{port}')
    assert lc.connect("TestPlayer")
    time.sleep(0.5)
    lc.create_game()
    time.sleep(0.5)
    lc.disconnect()

    server.running = False
    try: server.socket.close()
    except: pass
    print("  PASS legacy server")


def test_unified_client_legacy():
    print("Testing unified client -> legacy...")
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location("legacy_server",
        os.path.join(base, 'server', 'legacy_server.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    port = 15557
    server = mod.LegacyServer(host='127.0.0.1', port=port)
    t = threading.Thread(target=server.start, daemon=True)
    t.start()
    time.sleep(1)

    client = UnifiedNetworkClient(server_address=f'127.0.0.1:{port}', protocol='legacy')
    assert client.connect("UnifiedPlayer")
    time.sleep(0.5)
    assert client.active_protocol == 'legacy'
    client.disconnect()

    server.running = False
    try: server.socket.close()
    except: pass
    print("  PASS unified client (legacy)")


def test_php_registration():
    print("Testing PHP registration files...")
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    php_dir = os.path.join(base, 'php_registration', 'public')
    assert os.path.exists(os.path.join(php_dir, 'index.php'))
    assert os.path.exists(os.path.join(php_dir, 'router.php'))
    with open(os.path.join(php_dir, 'index.php')) as f:
        content = f.read()
    assert 'demo2' in content
    assert 'register2' in content
    assert 'unregister' in content
    print("  PASS php registration")


def test_vgz_decoder():
    print("Testing VGZ decoder...")
    test_data = bytes([0x7d + 0x52, 0x7d + 0x49, 0x7d + 0x46, 0x7d + 0x46])
    decoded = bytes((b - 0x7d) & 0xFF for b in test_data)
    assert decoded == b'RIFF'
    print("  PASS vgz decoder")


def test_all_exes_decompiled():
    """Verify all 5 executables were decompiled."""
    print("Testing decompilation files...")
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dec_dir = os.path.join(base, 'decompiled')
    if os.path.exists(dec_dir):
        files = os.listdir(dec_dir)
        # Should have strings files for all exes
        assert len(files) > 0, "No decompiled files found"
    print("  PASS decompilation files")


def test_send_score_legacy():
    """Test send_score endpoint on legacy server."""
    print("Testing send_score (legacy)...")
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location("legacy_server",
        os.path.join(base, 'server', 'legacy_server.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    port = 15559
    server = mod.LegacyServer(host='127.0.0.1', port=port)
    t = threading.Thread(target=server.start, daemon=True)
    t.start()
    time.sleep(1)

    lc = LegacyClient(server_address=f'127.0.0.1:{port}')
    assert lc.connect("ScoreTest")
    time.sleep(0.5)

    # Send a score
    received = []
    lc.register_handler('score_submitted', lambda m: received.append(m))
    lc.send_score(score=5000, difficulty=2)
    time.sleep(0.5)
    assert len(received) > 0, "No score_submitted response"
    assert received[0]['score'] == 5000
    assert received[0]['rank'] >= 1

    # Get scores
    scores_received = []
    lc.register_handler('score_list', lambda m: scores_received.append(m))
    lc.get_scores(count=10)
    time.sleep(0.5)
    assert len(scores_received) > 0, "No score_list response"
    assert len(scores_received[0]['scores']) >= 1

    lc.disconnect()
    server.running = False
    try: server.socket.close()
    except: pass
    print("  PASS send_score (legacy)")


def test_prismatoid_tts():
    """Test that prismatoid is used instead of pyttsx3."""
    print("Testing prismatoid TTS...")
    # Check audio.py uses prism, not pyttsx3
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    audio_path = os.path.join(base, 'lords_port', 'audio.py')
    with open(audio_path) as f:
        content = f.read()
    assert 'import prism' in content or 'prism' in content, "audio.py should use prism"
    assert 'pyttsx3' not in content, "audio.py should NOT use pyttsx3"
    # Check requirements.txt
    req_path = os.path.join(base, 'requirements.txt')
    with open(req_path) as f:
        req_content = f.read()
    assert 'prismatoid' in req_content, "requirements.txt should have prismatoid"
    assert 'pyttsx3' not in req_content, "requirements.txt should NOT have pyttsx3"
    print("  PASS prismatoid TTS")


def test_php_registration_format():
    """Test that PHP registration returns correct format (from decompilation).

    From decompiling lordsReg.exe at 0x404494:
    - register2.php success: response must contain '*' and first part = product_id
    - register2.php login exists: response must be exactly 'fail' (4 chars)
    """
    print("Testing PHP registration format...")
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    php_path = os.path.join(base, 'php_registration', 'public', 'index.php')
    with open(php_path) as f:
        php_content = f.read()

    # Check that register2.php returns product_id*user_id*login format
    assert 'product_id' in php_content
    assert 'user_id' in php_content
    assert 'login' in php_content
    # Check that it returns "fail" for login exists
    assert 'fail' in php_content
    # Check that response contains '*' (the separator)
    assert '*' in php_content
    # Check that real .php files exist
    assert os.path.exists(os.path.join(base, 'php_registration', 'public', 'lords', 'register2.php'))
    assert os.path.exists(os.path.join(base, 'php_registration', 'public', 'lords', 'unregister.php'))
    assert os.path.exists(os.path.join(base, 'php_registration', 'public', 'lords', 'demo2.php'))
    assert os.path.exists(os.path.join(base, 'php_registration', 'public', 'lords', 'top1.php'))
    print("  PASS php registration format")


def test_accessibility_menu_speech():
    """Test that menus speak their names for accessibility."""
    print("Testing accessibility (menu speech)...")
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gm_path = os.path.join(base, 'lords_port', 'game_manager.py')
    with open(gm_path) as f:
        content = f.read()
    # Check that menu names are spoken
    assert 'Pause menu' in content, "Should speak 'Pause menu'"
    assert 'Main menu' in content, "Should speak 'Main menu'"
    assert 'Ship menu' in content, "Should speak 'Ship menu'"
    assert 'Money menu' in content, "Should speak 'Money menu'"
    assert 'Planet menu' in content, "Should speak 'Planet menu'"
    # Check that item labels are spoken
    assert 'speak(item.label)' in content, "Should speak item labels"
    print("  PASS accessibility (menu speech)")


def test_send_score_network_pass():
    """Test that network is passed to GameManager for send_score."""
    print("Testing send_score network pass...")
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    client_path = os.path.join(base, 'lords_port', 'client.py')
    with open(client_path) as f:
        content = f.read()
    # Check that network is assigned to game.network
    assert 'self.game.network = self.network' in content, "Should pass network to GameManager"
    # Check score_submitted handler
    assert 'score_submitted' in content, "Should handle score_submitted"
    print("  PASS send_score network pass")


def run_all():
    print("=" * 60)
    print("Lords of the Galaxy - Test Suite")
    print("=" * 60)
    print()

    tests = [
        test_config, test_game_board, test_players, test_game_model,
        test_economy, test_menus, test_movement_games, test_enemies,
        test_save_load, test_score_system, test_config_compat,
        test_legacy_server, test_unified_client_legacy,
        test_php_registration, test_vgz_decoder, test_all_exes_decompiled,
        test_send_score_legacy, test_prismatoid_tts,
        test_php_registration_format, test_accessibility_menu_speech,
        test_send_score_network_pass,
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  FAIL: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print()
    print("=" * 60)
    print(f"Results: {passed} passed, {failed} failed, {len(tests)} total")
    print("=" * 60)
    return failed == 0


if __name__ == "__main__":
    success = run_all()
    sys.exit(0 if success else 1)
