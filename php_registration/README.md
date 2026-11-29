# PHP Registration Server for Classic Client

This PHP server replaces the original `vipgameszone.com` registration system
so the original Windows binaries (lordsReg.exe, lordsunReg.exe, GameManager.exe,
lords.exe) can register and play without contacting the original (defunct) server.

## Response Format (from decompilation)

Discovered by decompiling `lordsReg.exe` at address `0x404494` with rea + Ghidra:

### register2.php
The game checks the response as follows:
1. If response length == 4 → "Login already exists" (response was `"fail"`)
2. If response contains `*` → split by `*`, compare first part with product_id
   - If matches → "Your copy was registered successfully"
3. Otherwise → "Your copy wasn't registered"

**Success response**: `<product_id>*<user_id>*<login>`
**Login exists response**: `fail` (exactly 4 chars)

### unregister.php
- Any non-empty response = success
- Returns `"ok"` or `"no"`

### demo2.php
- Any non-empty response containing product_id = success
- Returns `<product_id>*<user_id>*demo`

### top1.php
- Any non-empty response = success
- Returns `"ok"`

## Installation

### Option 1: PHP built-in server
```bash
cd php_registration/public
php -S 0.0.0.0:80 router.php
```

### Option 2: Apache/Nginx
Point your web server's document root to `php_registration/public/`.
Make sure PHP is enabled.

### Option 3: Point game to your server
Edit your `hosts` file to redirect vipgameszone.com to your server:
```
127.0.0.1  vipgameszone.com
```

Or use a DNS override. Then run the PHP server on port 80.

## File Structure

```
php_registration/
├── public/
│   ├── index.php          # Main handler (all logic)
│   ├── router.php         # PHP built-in server router
│   └── lords/
│       ├── register2.php  # -> requires ../../index.php
│       ├── unregister.php
│       ├── demo2.php
│       ├── top1.php
│       ├── gm/            # Game manager APIs (14 files)
│       ├── msg/           # Message APIs (3 files)
│       └── game/          # Online game APIs (10 files)
├── registrations.json     # Registration database (auto-created)
└── requests.log           # Request log (auto-created)
```

## Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/lords/register2.php` | GET/POST | Register a copy |
| `/lords/unregister.php` | GET/POST | Unregister a copy |
| `/lords/demo2.php` | GET/POST | Demo mode activation |
| `/lords/top1.php` | GET/POST | Submit score |
| `/lords/gm/createg.php` | GET | Create online game |
| `/lords/gm/listg.php` | GET | List games |
| `/lords/gm/addp.php` | GET | Add partner |
| `/lords/gm/delp.php` | GET | Remove partner |
| `/lords/msg/check_msg.php` | GET | Check messages |
| `/lords/msg/send_msg.php` | GET | Send message |
| `/lords/game/whole_game.php` | GET | Get full game data |
| `/lords/game/buy_planet.php` | GET | Buy planet |
| ... | ... | ... |

All endpoints return text/plain responses.
