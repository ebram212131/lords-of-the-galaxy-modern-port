# Decompilation Analysis - All Executables

This directory contains the reverse engineering analysis of all 5 executables
from the Lords of the Galaxy game, performed with **rea 6.10.1** + **Ghidra 12.2**.

## Files Analyzed

| File | Type | Procedures | Strings | Purpose |
|------|------|-----------|---------|---------|
| `lords.exe` | PE32 x86 C++ | 3,107 | 1,456 | Main game (audio game engine) |
| `GameManager.exe` | PE32 x86 C++ | 2,508 | 1,064 | Game manager (offline/online) |
| `lordsCfg.exe` | PE32 x86 C++ | 2,296 | 852 | Configuration program |
| `lordsReg.exe` | PE32 x86 C++ | 2,407 | 906 | Registration program |
| `lordsunReg.exe` | PE32 x86 C++ | 2,411 | 904 | Unregistration program |

All are native Win32 C++ applications (MFC-based), compiled with Visual Studio 2003.

## 1. lords.exe (Main Game)

- **PDB**: `monopoly.pdb` (internal codename)
- **Compiled**: Fri Jul 20 18:11:44 2007
- **Imports**: DSOUND.dll, WININET.dll, WINMM.dll, KERNEL32, USER32, GDI32, etc.

### Key Functions Decompiled

#### Audio Loader (0x440d40) - VGZ Format
```c
void FUN_00440d40(char *filename) {
    // Build path: data_dir + filename
    _sprintf(path, "%s%s", DAT_004835f4, filename);
    hFile = CreateFileA(path, GENERIC_READ, ...);
    if (hFile == INVALID_HANDLE_VALUE) return;
    
    // Read entire file into static buffer
    ReadFile(hFile, &DAT_00485358, 10000000, &bytesRead, NULL);
    CloseHandle(hFile);
    
    // DECRYPT: subtract 0x7d from each byte
    for (i = 0; i < bytesRead; i++) {
        buffer[i] = buffer[i] - 0x7d;
    }
}
```
**Result**: .vgz = WAV with each byte + 0x7d

#### Enemy Sound Loader (0x403de0)
Loads 13 enemy sound files into a static array for quick playback.

### Registration System (REMOVED in port)
- **Demo URL**: `http://vipgameszone.com/lords/demo2.php?product_id=24551711&user_id=%s`
- **Demo product ID**: `24551711`
- **Score submission**: `http://vipgameszone.com/lords/top1.php?first_name=...&score=...`
- **Online game APIs** (all at vipgameszone.com/lords/game/):
  - `whole_game.php?log=` - Full game data
  - `gamer_data.php?log=` - Player data
  - `get_rent.php?log=` - Get rent
  - `send_money.php?log=` - Send money
  - `buy_planet.php?log=` - Buy planet
  - `return_planet.php?log=` - Return planet
  - `planet_data.php?log=` - Planet data
  - `planets_data.php?log=` - All planets
  - `check_circle.php?log=` - Check circle
  - `add_circle.php?log=` - Add circle

### Demo Mode
- Window title: "Lords of the galaxy demo"
- 20-minute time limit
- 3-day expiration
- No save/load
- Online check required even for offline play

## 2. GameManager.exe

- **Purpose**: Manage offline/online games, partners, messages
- **Saves**: `game.dat` files
- **Registration**: Same demo2.php check

### GameManager Online APIs (vipgameszone.com/lords/)
- `gm/createg.php?log=` - Create game
- `gm/listg.php?log=` - List games (created)
- `gm/listg2.php?log=` - List games (joined)
- `gm/delg.php?log=` - Delete game
- `gm/listp.php?log=` - List partners
- `gm/addp.php?log=` - Add partner
- `gm/delp.php?log=` - Remove partner
- `gm/delp2.php?log=` - Remove partner (alt)
- `gm/listpl1.php?log=` - All planets list
- `gm/listpl2.php?log=` - Your planets list
- `gm/listpl3.php?log=` - Your planets report
- `gm/get_circles.php?log=` - Circles report
- `gm/money1.php?log=` - Money report
- `msg/check_msg.php?log=` - Check messages
- `msg/get_msg.php?log=` - Get message
- `msg/send_msg.php?log=` - Send message

## 3. lordsCfg.exe (Configuration)

### config.dat Format
Plain text, 4 lines:
```
<first_name>
<last_name>
<email>
<login>   (max 6 chars, alphanumeric only)
```

### Config Save Function (0x402cf0)
```c
void SaveConfig(void *data) {
    CFile file;
    file.Open("config.dat", CREATE | WRITE);
    sprintf(buffer, "%s", data);
    file.Write(buffer, strlen(data));
    file.Close();
    MessageBox("Your data was saved successfully", "All right!");
}
```

### Validation
- First name: not blank
- Last name: not blank
- Email: not blank
- Login: alphanumeric only, max 6 chars, not blank

## 4. lordsReg.exe (Registration)

### Registration URL
```
http://vipgameszone.com/lords/register2.php?product_id=%s&user_id=%s&login=%s&np=1
```

### Device ID Generation
Uses WMI queries:
- `Select * from Win32_IDEController`
- `Select * from Win32_BIOS`
- `Select * from Win32_OperatingSystem`

### Responses
- "Your copy was registered successfully"
- "Your copy is already registered"
- "Your copy wasn't registered."
- "Login %s already exists in database."
- "Invalid product key"
- "Can't read data from server"

## 5. lordsunReg.exe (Unregistration)

### Unregistration URL
```
http://vipgameszone.com/lords/unregister.php?product_id=%s&user_id=%s&login=%s
```

### Limit
- "You can use this program 3 times only" (unregistration limit)

### Responses
- "Your copy was unregistered successfully"
- "Your copy is not registered"
- "Your copy wasn't unregistered."

## Port Implementation Notes

### Removed Features
1. **Registration system** - All vipgameszone.com registration removed
2. **Demo mode** - No time limits, no demo restrictions
3. **WMI DeviceID** - Not needed without registration
4. **Original online APIs** - Replaced with our own TCP/WebSocket server

### Ported Features
1. **Config.dat** - Compatible format (first/last/email/login)
2. **Game.dat** - Save/load offline games
3. **Score system** - Local leaderboard (no server submission)
4. **All game mechanics** - 65 planets, 6 players, 5 movements, 3 enemies
5. **All 751 audio files** - Decoded from .vgz to .wav

### New Features
1. **Legacy TCP server** - Compatible protocol for old-style clients
2. **WebSocket server** - Modern real-time multiplayer
3. **PHP registration stub** - Returns success for old clients that check registration
4. **Dual-mode client** - Connects to either legacy or WebSocket server
5. **wxPython PortHelper** - GUI configuration tool
