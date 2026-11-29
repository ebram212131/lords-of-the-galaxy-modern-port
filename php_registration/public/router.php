<?php
/**
 * PHP built-in server router.
 * Routes all requests to the appropriate .php file.
 *
 * Usage: php -S 0.0.0.0:80 -t public/ public/router.php
 */

$uri = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);

// Serve actual files (css, js, images) directly
$file = __DIR__ . $uri;
if ($uri !== '/' && file_exists($file) && is_file($file)) {
    return false; // let PHP serve the file
}

// If no file exists at the URI, route to index.php
require __DIR__ . '/index.php';
