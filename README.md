# Lords of the Galaxy - Modern Python Port

A faithful Python port of **"Lords of the Galaxy"** (audio game, 2007), reverse-engineered from all 5 original Windows executables using [rea](https://github.com/morluto/rea) 6.10.1 + [Ghidra](https://ghidra-sre.org/) 12.2.

## What's New (vs first port)

- **Decompiled ALL 5 executables**: lords.exe, GameManager.exe, lordsCfg.exe, lordsReg.exe, lordsunReg.exe
- **Two servers**: Legacy TCP server + modern WebSocket server
- **Dual-protocol client**: Connects to either legacy or WebSocket server
- **Legacy-only client**: Backward-compatible client for old server
- **PHP registration stub**: For old Windows binaries that check vipgameszone.com
- **Save/Load system**: game.dat format
- **Score system**: Local leaderboard (replaces top1.php)
- **Config.dat compatibility**: Reads/writes original format
- **Full test suite**: 16 tests, all passing
- **Complete decompilation analysis** in `decompiled/`

## Repository Structure

```
lords-of-the-galaxy-modern-port/
├── lords_port/                  # Main game package
│   ├── __init__.py
│   ├── config.py                # Game constants
│   ├── audio.py                 # Audio manager
│   ├── game_model.py            # Core game state
│   ├── movement.py              # 5 movement mini-games
│   ├── enemies.py               # 3 enemy combat types
│   ├── menus.py                 # Menu system
│   ├── game_manager.py          # Main game loop
│   ├── client.py                # Pygame client (main)
│   ├── save_load.py             # Save/load + score system
│   ├── network_client.py        # Unified client (legacy + websocket)
│   ├── legacy_client.py         # Legacy-only client
│   ├── network.py               # Old network client (kept for compat)
│   └── porthelper.py            # wxPython config tool
├── server/                      # Multiplayer servers
│   ├── __init__.py
│   ├── protocol.py              # Shared protocol
│   ├── server.py                # Old server (kept for compat)
│   ├── legacy_server.py         # Legacy TCP server (NEW)
│   └── websocket_server.py      # WebSocket server (NEW)
├── php_registration/            # PHP registration stub (NEW)
│   └── public/
│       ├── index.php            # All endpoints
│       └── router.php           # PHP built-in server router
├── decompiled/                  # Reverse engineering analysis (NEW)
│   ├── ANALYSIS.md              # Full analysis of all 5 exes
│   ├── config.dat               # Sample config
│   ├── lords/strings.txt        # 1456 strings from lords.exe
│   ├── cfg/strings.txt          # 852 strings from lordsCfg.exe
│   ├── gm/strings.txt           # 1064 strings from GameManager.exe
│   ├── reg/strings.txt          # 906 strings from lordsReg.exe
│   └── unreg/strings.txt        # 904 strings from lordsunReg.exe
├── audio/                       # 752 decoded WAV files
├── tools/
│   └── decode_vgz.py            # VGZ audio decoder
├── tests/
│   └── run_tests.py             # 16 tests (all passing)
├── docs/
│   ├── help.txt                 # Original game docs
│   └── help.htm
├── requirements.txt
├── config.json
└── README.md
```

## Reverse Engineering Summary

### Tools Used
- **rea 6.10.1** (Reverse Engineer Anything) by morluto
- **Ghidra 12.2** (NSA) with JDK 25
- **7-Zip 24.08** for extraction

### Decompiled Executables

| File | Procedures | Strings | Key Findings |
|------|-----------|---------|--------------|
| lords.exe | 3,107 | 1,456 | VGZ format (byte - 0x7d), PDB: monopoly.pdb |
| GameManager.exe | 2,508 | 1,064 | Online game APIs, message system |
| lordsCfg.exe | 2,296 | 852 | config.dat format (4 lines) |
| lordsReg.exe | 2,407 | 906 | register2.php, WMI DeviceID |
| lordsunReg.exe | 2,411 | 904 | unregister.php, 3-use limit |

### Key Discoveries

1. **VGZ format**: `.vgz` = WAV with each byte + 0x7d (found at 0x440d40)
2. **config.dat**: 4 lines (first_name, last_name, email, login)
3. **Registration URLs**: 
   - `register2.php?product_id=X&user_id=Y&login=Z&np=1`
   - `unregister.php?product_id=X&user_id=Y&login=Z`
   - `demo2.php?product_id=24551711&user_id=X`
4. **Online game**: 10 PHP APIs at vipgameszone.com/lords/game/
5. **Game manager**: 14 PHP APIs at vipgameszone.com/lords/gm/ and /msg/

## Running

### Install
```bash
pip install -r requirements.txt
```

### Run Tests
```bash
python tests/run_tests.py
```

### Start Servers
```bash
# Legacy TCP server (port 5555) - for old clients
python server/legacy_server.py --host 0.0.0.0 --port 5555

# WebSocket server (port 5556) - for new clients
python server/websocket_server.py --host 0.0.0.0 --port 5556
```

### Start Client
```bash
python lords_port/client.py
```

### Configure (wxPython GUI)
```bash
python lords_port/porthelper.py
```

### PHP Registration Stub (for old Windows binaries)
```bash
cd php_registration/public
php -S 0.0.0.0:80 router.php
```
Then point your hosts file or game config to this server instead of vipgameszone.com.

## Game Rules (from help.txt)

- **65 planets** in a circle (positions 0-64)
- **6 players**, each starts with **3000 coins** at the Base
- **15 planet types**, **6 resources**
- **5 movement mini-games**: Meteorites, Galaxy Curves, Maze of Time, Light Jump, Pulsars
- **3 enemy types**: Galaxy Monsters, Pirates, Robots
- Win by having the most money when all planets are sold

See `docs/help.txt` for the complete original documentation.

## Differences from Original

1. **No registration** - All vipgameszone.com registration removed
2. **No demo mode** - No time limits
3. **Cross-platform** - Linux, macOS, Windows
4. **Two server protocols** - Legacy TCP + WebSocket
5. **PHP stub** - For old binaries that check registration
6. **Visual feedback** - Added for accessibility
7. **Local scores** - No server submission

## Test Results

```
============================================================
Results: 16 passed, 0 failed, 16 total
============================================================
```

Tests cover: config, game board, players, game model, economy, menus, 
movement games, enemies, save/load, scores, config compat, legacy server, 
unified client, PHP registration, VGZ decoder, and decompilation files.
