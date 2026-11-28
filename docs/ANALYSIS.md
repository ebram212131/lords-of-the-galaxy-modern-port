# Reverse Engineering Analysis: Lords of the Galaxy

## Overview

This document records the complete reverse engineering process used to create the Python port of "Lords of the Galaxy".

## Tools Used

| Tool | Version | Purpose |
|------|---------|---------|
| [rea](https://github.com/morluto/rea) | 6.10.1 | Reverse Engineer Anything - AI-assisted binary analysis |
| [Ghidra](https://ghidra-sre.org/) | 12.2 | NSA's reverse engineering framework (headless) |
| JDK | 25.0.5 | Required by Ghidra 12.2 |
| [ILSpy](https://github.com/icsharpcode/ILSpy) | 8.2 | .NET decompiler (ilspycmd) |
| 7-Zip | 24.08 | Archive extraction |
| pefile | Python | PE32 binary parsing |
| dnfile | Python | .NET assembly parsing |

## Source Material

### Game Archive
- **File**: `Lords of the galaxy.zip` (95.8 MB)
- **Source**: Nextcloud share at `cloud.gumerov-amir.ru`
- **Download method**: WebDAV with public share token authentication (empty password)
- **Extraction**: 7-Zip, 767 files, 46 folders, 114 MB uncompressed

### Game Files
| File | Size | Description |
|------|------|-------------|
| `lords.exe` | 1,171,456 | Main game executable (PE32, i386, 2007-07-20) |
| `GameManager.exe` | 360,448 | Game manager (offline/online game management) |
| `lordsCfg.exe` | 299,008 | Configuration program |
| `lordsReg.exe` | 315,392 | Registration program |
| `lordsunReg.exe` | 315,392 | Unregistration program |
| `config.dat` | 48 | Player configuration (name, email, login) |
| `help.txt` | 56,148 | Complete game documentation |
| `*.vgz` | 751 files | Encrypted audio files |

## Binary Analysis

### lords.exe Structure
- **Format**: PE32 executable (GUI), Intel i386, Windows 4.00
- **Compilation**: Fri Jul 20 18:11:44 2007
- **PDB**: `monopoly.pdb` (GUID: fb8cae6d-b918-4a6d-9bb9-575148002abd)
- **Image base**: 0x400000
- **Sections**: .text (423KB), .rdata (67KB), .data (10MB), .rsrc (657KB)
- **Procedures**: 3,107 (identified by Ghidra)
- **Strings**: 1,551 (defined strings)

### Imports
- `DSOUND.dll` - DirectSound (audio playback)
- `WININET.dll` - Internet functions (online game, registration)
- `WINMM.dll` - Windows multimedia
- `KERNEL32.dll` - Core Windows API
- `USER32.dll` - Window management
- `GDI32.dll` - Graphics
- `comdlg32.dll` - Common dialogs
- `WINSPOOL.DRV` - Printing
- `ADVAPI32.dll` - Registry, security
- `SHLWAPI.dll` - Shell utilities
- `ole32.dll`, `OLEAUT32.dll` - OLE/COM

## Key Discoveries

### 1. VGZ Audio Format (CRITICAL)

The `.vgz` files are standard WAV files encrypted by adding 0x7d to each byte.

**Discovery method**: Decompiled the audio loading function at address `0x440d40`:

```c
void FUN_00440d40(char *param_1) {
    HANDLE hFile;
    uint uVar1;
    uint uStack_3e0;
    
    // Build file path and open
    _sprintf(path, "%s%s", data_dir, param_1);
    hFile = CreateFileA(path, GENERIC_READ, ...);
    if (hFile == INVALID_HANDLE_VALUE) return;
    
    // Read entire file into buffer at 0x485358
    ReadFile(hFile, &DAT_00485358, 10000000, &uStack_3e0, NULL);
    CloseHandle(hFile);
    
    // DECRYPT: subtract 0x7d from each byte
    uVar1 = 0;
    if (uStack_3e0 != 0) {
        do {
            (&DAT_00485358)[uVar1] = (&DAT_00485358)[uVar1] + -0x7d;
            uVar1 = uVar1 + 1;
        } while (uVar1 < uStack_3e0);
    }
}
```

**Verification**: Decoding `menu/game.vgz`:
- Original bytes: `cf c6 c3 c3 75 4c 7d 7d d4 be d3 c2 e3 ea f1 9d`
- Decoded bytes:  `52 49 46 46 f8 cf 00 00 57 41 56 45 66 6d 74 20`
- Decoded text:   `RIFF....WAVEfmt ` ← Standard WAV header!

All 751 .vgz files were successfully decoded to WAV (stereo, 16-bit, 22050 Hz).

### 2. Registration System

The original game uses an online registration system:

**Registration URL**: `http://vipgameszone.com/lords/demo2.php?product_id=24551711&user_id=%s`

**Demo mode product ID**: `24551711`

**Online game APIs** (at `vipgameszone.com/lords/game/`):
- `whole_game.php` - Full game data
- `gamer_data.php` - Player data
- `get_rent.php` - Get rent
- `send_money.php` - Send money
- `buy_planet.php` - Buy planet
- `return_planet.php` - Return planet
- `planet_data.php` - Planet data
- `planets_data.php` - All planets data
- `check_circle.php` - Check circle completion
- `add_circle.php` - Add circle

**Score submission**: `http://vipgameszone.com/lords/top1.php?first_name=...`

**Action taken**: All registration/demo/online-API code has been removed from the port. The port uses its own TCP server for multiplayer instead.

### 3. Config Format (config.dat)

```
nikita              ← First name
kolokolchicov       ← Last name
ljsadhfjkdshlkfjds@a.s  ← Email
nkmc                ← Login (max 6 chars)
```

### 4. Game Structure from Strings

The 1,456 strings in lords.exe reveal the complete file structure:
- `enemy/1/` - Galaxy monster sounds (13 files)
- `enemy/2/` - Galaxy monster 2 sounds
- `enemy/3/` - Galaxy pirate sounds
- `game/` - Game state sounds (game_over, not_enough, etc.)
- `help/` - Help system sounds (organized by category)
- `Learn/` - Learning sounds (coins, robots, black holes, etc.)
- `level/1-15/` - Level-specific sounds
- `map/` - Map navigation sounds
- `menu/` - Main menu sounds (game, quit, learn, train, etc.)
- `move/1-5/` - Movement mini-game sounds:
  - `move/1/` - Meteorites (meteor1-6, coins)
  - `move/2/` - Galaxy curves (beacon1-2, s)
  - `move/3/` - Maze of time (sh1-3)
  - `move/4/` - Light jump (coin, s)
  - `move/5/` - Pulsars (puls1-3)
- `score/` - Score announcement sounds (digits 0-9, letters, HUNDRED, THOUSAND, MILLION)
- `testspk/` - Speaker test sounds (front left/right)
- `training/` - Training mode sounds

### 5. Game Mechanics (from help.txt)

The complete game documentation (56KB) describes:

**Board**: 65 planets in a circle (positions 0-64)
- Position 0 = Base (cannot be bought)
- 10 Teleport stations, 6 Truck stations, 4 Markets
- 11 home planet types × 4 each = 44 home planets

**Players**: 6 total (1 human + 5 AI/offline, or 2-6 online)
- Start: 3000 coins each
- Start position: Base (0)

**Resources** (6 types):
1. Fuel
2. Machines
3. Oxygen
4. Water
5. Food
6. Weapons

**Ship resource costs**:
- Base/own planets: 1 coin/point
- Market: 2 coins/point
- Other planets: 3 coins/point (only 2 types available)

**Circle completion**:
- 250 coins bonus to cash
- Planet earnings: 2 coins per resource point consumed (25 per type)

**Rent**:
- Home planets: 20 coins
- Teleport/Truck: 40 coins (fixed)

**Teleport**: 30 coins (free if owner)
**Truck**: 50 coins (free if owner)
**S.O.S**: 100 coins (return to base)

**Bank**:
- Max loan: 3000 coins
- Can't get loan if cash > 500
- Transfer: 100-1000 coins

**Movement mini-games** (5 types):
1. Meteorites - dodge with arrows
2. Galaxy Curves - steer between beacons + engine power 1-4
3. Maze of Time - turn based on horn direction
4. Light Jump - black holes, power 1-3
5. Pulsars - shield direction

**Enemies** (3 types):
1. Galaxy Monsters - target + shoot
2. Galaxy Pirates - target + laser power 1-3
3. Enemy Robots - Enter N times

## Port Implementation

All game mechanics have been faithfully ported to Python:

| Module | Original | Port |
|--------|----------|------|
| Game loop | lords.exe (C/Win32) | `game_manager.py` |
| Game board | Native code | `game_model.py` |
| Menus | Native Win32 | `menus.py` |
| Movement | DirectSound + Win32 input | `movement.py` (pygame) |
| Combat | DirectSound + Win32 input | `enemies.py` (pygame) |
| Audio | DirectSound + .vgz | `audio.py` (pygame.mixer + WAV) |
| Online game | WININET + PHP APIs | `server/` (TCP + JSON) |
| Registration | demo2.php | **REMOVED** |
| Config | lordsCfg.exe (Win32 GUI) | `porthelper.py` (wxPython) |

## Verification Checklist

- [x] 65-planet board with 15 planet types
- [x] 6 players (1 human + 5 AI)
- [x] 3000 starting coins
- [x] 6 resources with correct pricing
- [x] Circle completion (250 bonus + planet earnings)
- [x] Rent system (20/40 coins)
- [x] Bank/loan system (max 3000, 500 cash limit)
- [x] Teleport (30 coins), Truck (50 coins), S.O.S (100 coins)
- [x] 5 movement mini-games
- [x] 3 enemy types with combat
- [x] All 751 audio files decoded
- [x] Main menu (8 items)
- [x] Planet menu (buy/sell/resources/status)
- [x] Ship menu (move/buy/sos/teleport/truck)
- [x] Money menu (cash/bank/loan/exchange)
- [x] Registration system REMOVED
- [x] Multiplayer server (TCP/JSON)
- [x] PortHelper (wxPython config tool)
- [x] Galaxy map (F2), owned planets (F3), free planets (F4)
