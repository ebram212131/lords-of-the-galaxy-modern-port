<?php
/**
 * Lords of the Galaxy - Registration Server (PHP)
 * ================================================
 *
 * This PHP server stub replaces the original vipgameszone.com registration
 * system. It returns success responses so that old clients (lordsReg.exe,
 * lordsunReg.exe, GameManager.exe, lords.exe) that check registration
 * will work without contacting the original (now defunct) server.
 *
 * The new Python port does NOT use this server - it has registration
 * completely removed. This is only for compatibility with the original
 * Windows binaries.
 *
 * Endpoints (matching original URLs):
 *   /lords/demo2.php          - Demo mode check
 *   /lords/register2.php      - Register a copy
 *   /lords/unregister.php     - Unregister a copy
 *   /lords/top1.php           - Submit score
 *   /lords/game/*.php         - Online game APIs
 *   /lords/gm/*.php           - Game manager APIs
 *   /lords/msg/*.php          - Message APIs
 *
 * Installation:
 *   1. Install PHP 7.4+ and a web server (Apache/Nginx) with PHP support
 *   2. Copy this directory to your web root
 *   3. Point your hosts file or the game's server config to this server
 *   4. Or run: php -S 0.0.0.0:80 -t public/
 */

// Database file for storing registrations (simple JSON)
$DB_FILE = __DIR__ . '/registrations.json';

// Load registrations
function load_db($file) {
    if (file_exists($file)) {
        $data = @file_get_contents($file);
        if ($data) return json_decode($data, true) ?: [];
    }
    return [];
}

// Save registrations
function save_db($file, $data) {
    @file_put_contents($file, json_encode($data, JSON_PRETTY_PRINT));
}

// Log all requests
function log_request($endpoint, $params) {
    $log = date('Y-m-d H:i:s') . " $endpoint " . json_encode($params) . "\n";
    @file_put_contents(__DIR__ . '/requests.log', $log, FILE_APPEND);
}

// Get request parameters (both GET and POST)
function get_params() {
    return array_merge($_GET, $_POST);
}

$params = get_params();
$script = basename($_SERVER['SCRIPT_NAME'] ?? 'unknown', '.php');
$dir = basename(dirname($_SERVER['SCRIPT_NAME'] ?? '/'));

log_request($_SERVER['REQUEST_URI'] ?? '/', $params);

// ─── demo2.php: Demo mode activation ─────────────────────────────────
// Original: http://vipgameszone.com/lords/demo2.php?product_id=24551711&user_id=%s
// Returns: success message for demo activation
if ($script === 'demo2') {
    $product_id = $params['product_id'] ?? '';
    $user_id = $params['user_id'] ?? '';
    // Return success - demo mode activated
    echo "DEMO_OK\n";
    echo "Demo mode activated successfully.\n";
    echo "You can play for 20 minutes.\n";
    exit;
}

// ─── register2.php: Register a copy ──────────────────────────────────
// Original: http://vipgameszone.com/lords/register2.php?product_id=%s&user_id=%s&login=%s&np=1
// Returns: "Your copy was registered successfully"
if ($script === 'register2') {
    $product_id = $params['product_id'] ?? '';
    $user_id = $params['user_id'] ?? '';
    $login = $params['login'] ?? '';

    $db = load_db($DB_FILE);
    if (!isset($db['registrations'])) $db['registrations'] = [];

    // Check if already registered
    foreach ($db['registrations'] as $reg) {
        if ($reg['user_id'] === $user_id) {
            echo "Your copy is already registered\n";
            exit;
        }
        if ($reg['login'] === $login) {
            echo "Login $login already exists in database.\n";
            echo "Please use another login.\n";
            exit;
        }
    }

    // Register
    $db['registrations'][] = [
        'product_id' => $product_id,
        'user_id' => $user_id,
        'login' => $login,
        'registered_at' => date('Y-m-d H:i:s'),
    ];
    save_db($DB_FILE, $db);

    echo "Your copy was registered successfully\n";
    exit;
}

// ─── unregister.php: Unregister a copy ───────────────────────────────
// Original: http://vipgameszone.com/lords/unregister.php?product_id=%s&user_id=%s&login=%s
// Returns: "Your copy was unregistered successfully"
if ($script === 'unregister') {
    $product_id = $params['product_id'] ?? '';
    $user_id = $params['user_id'] ?? '';
    $login = $params['login'] ?? '';

    $db = load_db($DB_FILE);
    if (!isset($db['registrations'])) $db['registrations'] = [];

    $found = false;
    $db['registrations'] = array_filter($db['registrations'], function($reg) use ($user_id, &$found) {
        if ($reg['user_id'] === $user_id) {
            $found = true;
            return false; // remove
        }
        return true;
    });
    save_db($DB_FILE, $db);

    if ($found) {
        echo "Your copy was unregistered successfully\n";
    } else {
        echo "Your copy is not registered\n";
    }
    exit;
}

// ─── top1.php: Submit score ──────────────────────────────────────────
// Original: http://vipgameszone.com/lords/top1.php?first_name=...&score=...
// Returns: success message
if ($script === 'top1') {
    $first_name = $params['first_name'] ?? '';
    $score = $params['score'] ?? 0;

    $db = load_db($DB_FILE);
    if (!isset($db['scores'])) $db['scores'] = [];
    $db['scores'][] = [
        'name' => $first_name,
        'score' => intval($score),
        'date' => date('Y-m-d H:i:s'),
    ];
    // Sort by score descending, keep top 10
    usort($db['scores'], function($a, $b) { return $b['score'] - $a['score']; });
    $db['scores'] = array_slice($db['scores'], 0, 10);
    save_db($DB_FILE, $db);

    echo "SCORE_OK\n";
    echo "Your score has been submitted.\n";
    exit;
}

// ─── Game Manager APIs (/lords/gm/*.php) ─────────────────────────────
if ($dir === 'gm') {
    $log = $params['log'] ?? '';

    if ($script === 'createg') {
        $game_id = substr(md5(uniqid()), 0, 8);
        echo "CREATEG_OK\n$game_id\n";
        exit;
    }
    if ($script === 'listg' || $script === 'listg2') {
        echo "LISTG_OK\n"; // empty list
        exit;
    }
    if ($script === 'delg') {
        echo "DELG_OK\n";
        exit;
    }
    if ($script === 'listp') {
        echo "LISTP_OK\n";
        exit;
    }
    if ($script === 'addp') {
        echo "ADDP_OK\nPartner has been added successfully\n";
        exit;
    }
    if ($script === 'delp' || $script === 'delp2') {
        echo "DELP_OK\nPartner has been deleted successfully\n";
        exit;
    }
    if ($script === 'listpl1' || $script === 'listpl2' || $script === 'listpl3') {
        echo "LISTPL_OK\n";
        exit;
    }
    if ($script === 'get_circles') {
        echo "CIRCLES_OK\n0\n";
        exit;
    }
    if ($script === 'money1') {
        echo "MONEY_OK\n";
        exit;
    }
    echo "GM_OK\n";
    exit;
}

// ─── Message APIs (/lords/msg/*.php) ─────────────────────────────────
if ($dir === 'msg') {
    if ($script === 'check_msg') {
        echo "NO_MSG\nThere are not messages for you\n";
        exit;
    }
    if ($script === 'get_msg') {
        echo "NO_MSG\nThere are not messages for you\n";
        exit;
    }
    if ($script === 'send_msg') {
        echo "MSG_SENT\nMessage has been sent successfully\n";
        exit;
    }
    echo "MSG_OK\n";
    exit;
}

// ─── Online Game APIs (/lords/game/*.php) ────────────────────────────
if ($dir === 'game') {
    $log = $params['log'] ?? '';
    $money = $params['money'] ?? '';
    $score = $params['score'] ?? '';

    if ($script === 'whole_game') {
        echo "GAME_OK\n";
        exit;
    }
    if ($script === 'gamer_data') {
        echo "GAMER_OK\n";
        exit;
    }
    if ($script === 'get_rent') {
        echo "RENT_OK\n0\n";
        exit;
    }
    if ($script === 'send_money') {
        echo "MONEY_SENT\n";
        exit;
    }
    if ($script === 'buy_planet') {
        echo "PLANET_BOUGHT\n";
        exit;
    }
    if ($script === 'return_planet') {
        echo "PLANET_RETURNED\n";
        exit;
    }
    if ($script === 'planet_data') {
        echo "PLANET_DATA\n";
        exit;
    }
    if ($script === 'planets_data') {
        echo "PLANETS_DATA\n";
        exit;
    }
    if ($script === 'check_circle') {
        echo "CIRCLE_OK\n0\n";
        exit;
    }
    if ($script === 'add_circle') {
        echo "CIRCLE_ADDED\n";
        exit;
    }
    echo "GAME_OK\n";
    exit;
}

// Default response
echo "OK\n";
