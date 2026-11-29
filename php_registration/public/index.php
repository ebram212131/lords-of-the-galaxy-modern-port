<?php
/**
 * Lords of the Galaxy - Registration Server (PHP)
 * ================================================
 *
 * This PHP server replaces the original vipgameszone.com registration system.
 * It returns responses that the original Windows binaries expect.
 *
 * RESPONSE FORMAT (discovered by decompiling lordsReg.exe at 0x404494):
 *
 * register2.php:
 *   - Success: "<product_id>*<user_id>*<login>" (contains '*', first part = product_id)
 *     -> Game shows: "Your copy was registered successfully"
 *   - Login exists: "fail" (exactly 4 chars)
 *     -> Game shows: "Login %s already exists in database"
 *   - Error: empty or anything else
 *     -> Game shows: "Your copy wasn't registered"
 *
 * unregister.php:
 *   - Success: "ok" (2+ chars, not "fail")
 *   - Not registered: "no" or empty
 *
 * demo2.php:
 *   - Success: any non-empty response with product_id
 *
 * top1.php:
 *   - Success: any non-empty response
 *
 * Installation:
 *   php -S 0.0.0.0:80 -t public/ public/router.php
 *
 * Or with Apache/Nginx: point document root to public/
 */

$DB_FILE = __DIR__ . '/../registrations.json';

function load_db($file) {
    if (file_exists($file)) {
        $data = @file_get_contents($file);
        if ($data) return json_decode($data, true) ?: ['registrations' => [], 'scores' => []];
    }
    return ['registrations' => [], 'scores' => []];
}

function save_db($file, $data) {
    @file_put_contents($file, json_encode($data, JSON_PRETTY_PRINT));
}

function log_request($endpoint, $params) {
    $log = date('Y-m-d H:i:s') . " $endpoint " . json_encode($params) . "\n";
    @file_put_contents(__DIR__ . '/../requests.log', $log, FILE_APPEND);
}

// Set content type to text/plain for all responses
header('Content-Type: text/plain; charset=utf-8');

$params = array_merge($_GET, $_POST);
$script = basename($_SERVER['SCRIPT_NAME'] ?? 'index.php', '.php');
$dir = basename(dirname($_SERVER['SCRIPT_NAME'] ?? '/'));

log_request($_SERVER['REQUEST_URI'] ?? '/', $params);

// ─── demo2.php: Demo mode activation ─────────────────────────────────
// Original: http://vipgameszone.com/lords/demo2.php?product_id=24551711&user_id=%s
// Response: any non-empty with product_id = success
if ($script === 'demo2') {
    $product_id = $params['product_id'] ?? '24551711';
    $user_id = $params['user_id'] ?? '';
    // Return product_id*user_id to indicate success
    echo "{$product_id}*{$user_id}*demo";
    exit;
}

// ─── register2.php: Register a copy ──────────────────────────────────
// Original: http://vipgameszone.com/lords/register2.php?product_id=%s&user_id=%s&login=%s&np=1
// Response format (from decompilation):
//   - Success: "<product_id>*<user_id>*<login>" (contains '*')
//   - Login exists: "fail" (exactly 4 chars)
if ($script === 'register2') {
    $product_id = $params['product_id'] ?? '';
    $user_id = $params['user_id'] ?? '';
    $login = $params['login'] ?? '';

    $db = load_db($DB_FILE);

    // Check if already registered with this user_id
    foreach ($db['registrations'] as $reg) {
        if ($reg['user_id'] === $user_id) {
            // Already registered - return success (game shows "already registered")
            echo "{$product_id}*{$user_id}*{$login}";
            exit;
        }
        if ($reg['login'] === $login) {
            // Login exists - return "fail" (exactly 4 chars)
            echo "fail";
            exit;
        }
    }

    // Register new
    $db['registrations'][] = [
        'product_id' => $product_id,
        'user_id' => $user_id,
        'login' => $login,
        'registered_at' => date('Y-m-d H:i:s'),
    ];
    save_db($DB_FILE, $db);

    // Return success: product_id*user_id*login (contains '*')
    echo "{$product_id}*{$user_id}*{$login}";
    exit;
}

// ─── unregister.php: Unregister a copy ───────────────────────────────
// Original: http://vipgameszone.com/lords/unregister.php?product_id=%s&user_id=%s&login=%s
// Response: "ok" or anything non-empty = success
if ($script === 'unregister') {
    $product_id = $params['product_id'] ?? '';
    $user_id = $params['user_id'] ?? '';
    $login = $params['login'] ?? '';

    $db = load_db($DB_FILE);
    $found = false;
    $db['registrations'] = array_values(array_filter($db['registrations'],
        function($reg) use ($user_id, &$found) {
            if ($reg['user_id'] === $user_id) {
                $found = true;
                return false;
            }
            return true;
        }
    ));
    save_db($DB_FILE, $db);

    // Return "ok" for success
    echo $found ? "ok" : "no";
    exit;
}

// ─── top1.php: Submit score ──────────────────────────────────────────
// Original: http://vipgameszone.com/lords/top1.php?first_name=...&score=...
// Response: any non-empty = success
if ($script === 'top1') {
    $first_name = $params['first_name'] ?? '';
    $score = $params['score'] ?? 0;

    $db = load_db($DB_FILE);
    $db['scores'][] = [
        'name' => $first_name,
        'score' => intval($score),
        'date' => date('Y-m-d H:i:s'),
    ];
    usort($db['scores'], function($a, $b) { return $b['score'] - $a['score']; });
    $db['scores'] = array_slice($db['scores'], 0, 10);
    save_db($DB_FILE, $db);

    // Return success
    echo "ok";
    exit;
}

// ─── Game Manager APIs (/lords/gm/*.php) ─────────────────────────────
if ($dir === 'gm') {
    if ($script === 'createg') {
        $game_id = substr(md5(uniqid()), 0, 8);
        echo $game_id;
        exit;
    }
    if ($script === 'listg' || $script === 'listg2') {
        echo ""; // empty list
        exit;
    }
    if ($script === 'delg') { echo "ok"; exit; }
    if ($script === 'listp') { echo ""; exit; }
    if ($script === 'addp') { echo "ok"; exit; }
    if ($script === 'delp' || $script === 'delp2') { echo "ok"; exit; }
    if ($script === 'listpl1' || $script === 'listpl2' || $script === 'listpl3') {
        echo ""; exit;
    }
    if ($script === 'get_circles') { echo "0"; exit; }
    if ($script === 'money1') { echo ""; exit; }
    echo "ok";
    exit;
}

// ─── Message APIs (/lords/msg/*.php) ─────────────────────────────────
if ($dir === 'msg') {
    if ($script === 'check_msg') { echo ""; exit; } // empty = no messages
    if ($script === 'get_msg') { echo ""; exit; }
    if ($script === 'send_msg') { echo "ok"; exit; }
    echo "ok";
    exit;
}

// ─── Online Game APIs (/lords/game/*.php) ────────────────────────────
if ($dir === 'game') {
    if ($script === 'whole_game') { echo "ok"; exit; }
    if ($script === 'gamer_data') { echo "ok"; exit; }
    if ($script === 'get_rent') { echo "0"; exit; }
    if ($script === 'send_money') { echo "ok"; exit; }
    if ($script === 'buy_planet') { echo "ok"; exit; }
    if ($script === 'return_planet') { echo "ok"; exit; }
    if ($script === 'planet_data') { echo ""; exit; }
    if ($script === 'planets_data') { echo ""; exit; }
    if ($script === 'check_circle') { echo "0"; exit; }
    if ($script === 'add_circle') { echo "ok"; exit; }
    echo "ok";
    exit;
}

// Default
echo "ok";
