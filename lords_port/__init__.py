"""
Lords of the Galaxy - Python Port
==================================
Reverse-engineered port of the "Lords of the Galaxy" audio game
(originally by Igor & Alina Khmelevtsov, vipgameszone.com, 2007).

This port was created by decompiling lords.exe with rea + Ghidra 12.2
and reading the complete game documentation (help.txt).

Key findings from reverse engineering:
  - The game is an economic strategy audio game for blind players
  - 65 planets arranged in a circle (positions 0-64)
  - 6 players (1 human + 5 AI or online partners)
  - Each player starts with 3000 coins
  - 15 planet types, 6 resources, 5 movement mini-games, 3 enemy types
  - .vgz audio files are WAV files with each byte + 0x7d (decoded to .wav)
  - Registration system (vipgameszone.com/lords/demo2.php) has been REMOVED

Modules:
  config       - Game constants and configuration
  audio        - Audio manager (WAV playback + TTS fallback)
  game_model   - Core game state, players, planets, economy
  planets      - Planet type definitions and logic
  movement     - Movement mini-games (meteorites, beacons, maze, etc.)
  enemies      - Enemy combat (monsters, pirates, robots)
  menus        - Menu system (main, planet, ship, money)
  game_manager - Main game loop and state machine
  client       - Pygame client entry point
  network      - Network client for multiplayer
  porthelper   - wxPython config helper (server address settings)
"""

__version__ = "1.0.0"
__author__ = "Ported with rea + Ghidra"
