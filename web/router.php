<?php
declare(strict_types=1);
require_once __DIR__ . '/lib/analytics.php';

header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header("Content-Security-Policy: default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'");
header('Referrer-Policy: no-referrer');

function json_response(int $status, array $body): never {
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($body, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES);
    exit;
}
$port = getenv('DP_PORT') ?: '8766';
$host = $_SERVER['HTTP_HOST'] ?? '';
if (!in_array($host, ["127.0.0.1:$port", "localhost:$port"], true)) {
    json_response(403, ['error'=>'Loopback Host required']);
}
if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'GET') {
    header('Allow: GET');
    json_response(405, ['error'=>'Only GET is supported']);
}
$uri = $_SERVER['REQUEST_URI'] ?? '';
[$path, $query] = array_pad(explode('?', $uri, 2), 2, '');
if (strlen($uri) > 600 || !preg_match('~^/[a-zA-Z0-9/_.-]*$~D', $path)) {
    json_response(400, ['error'=>'Invalid request target']);
}
$assets = ['/' => ['index.html','text/html'], '/style.css'=>['style.css','text/css'],
           '/app.js'=>['app.js','text/javascript'],
           '/research'=>['research.html','text/html'], '/research.js'=>['research.js','text/javascript'],
           '/research.css'=>['research.css','text/css']];
if (array_key_exists($path, $assets)) {
    if ($query !== '') { json_response(400, ['error'=>'No query expected']); }
    [$file, $mime] = $assets[$path];
    header("Content-Type: $mime; charset=utf-8");
    readfile(__DIR__ . '/public/' . $file);
    exit;
}
if (!in_array($path, ['/api/health','/api/options','/api/report','/api/export','/api/research','/api/research/snapshot','/api/research/manifest'], true)) {
    json_response(404, ['error'=>'Not found']);
}
try {
    if (!in_array($path, ['/api/report','/api/export'], true) && $query !== '') { throw new InvalidArgumentException('No query expected'); }
    $db = open_warehouse(getenv('DP_DB') ?: '');
    if (in_array($path, ['/api/research','/api/research/snapshot','/api/research/manifest'], true)) {
        $payload = getenv('DP_RESEARCH_SNAPSHOT');
        $manifest = getenv('DP_RESEARCH_MANIFEST');
        if ($payload === false || $manifest === false ||
            strlen($payload) > 100000 || strlen($manifest) > 4096) {
            throw new RuntimeException('Missing or oversized research bundle');
        }
        $snapshot = json_decode($payload, true, 64, JSON_THROW_ON_ERROR);
        $metadata = json_decode($manifest, true, 32, JSON_THROW_ON_ERROR);
        $source = provenance($db)['source_sha256'];
        $file = $metadata['files']['snapshot.json'] ?? [];
        if (($snapshot['synthetic_only'] ?? false) !== true ||
            ($metadata['synthetic_only'] ?? false) !== true ||
            ($snapshot['schema_version'] ?? null) !== 1 ||
            ($metadata['schema_version'] ?? null) !== 1 ||
            ($snapshot['source_sha256'] ?? '') !== $source ||
            ($metadata['source_sha256'] ?? '') !== $source ||
            ($snapshot['parameters'] ?? null) !== ($metadata['parameters'] ?? null) ||
            ($file['bytes'] ?? null) !== strlen($payload) ||
            !is_string($file['sha256'] ?? null) ||
            !hash_equals(hash('sha256', $payload), $file['sha256'])) {
            throw new RuntimeException('Research bundle mismatch; restart the server');
        }
        header('Content-Type: application/json; charset=utf-8');
        if ($path === '/api/research/manifest') {
            header('Content-Disposition: attachment; filename="manifest.json"');
            echo $manifest;
        } else {
            if ($path === '/api/research/snapshot') {
                header('Content-Disposition: attachment; filename="snapshot.json"');
            }
            // Send the original canonical bytes; JSON re-encoding changes the digest.
            echo $payload;
        }
        exit;
    }
    if ($path === '/api/health') { json_response(200, ['healthy'=>true] + provenance($db)); }
    if ($path === '/api/options') {
        json_response(200, ['start'=>START,'end'=>END,'dimensions'=>DIMENSIONS] + provenance($db));
    }
    $data = report($db, filters($query));
    if ($path === '/api/export') {
        $fields = ['month', ...ADDITIVE, 'return_rate_bps', 'gross_margin_bps'];
        $csv = fopen('php://temp', 'w+');
        fputcsv($csv, $fields, ',', '"', '', "\n");
        foreach ($data['monthly'] as $row) {
            fputcsv($csv, array_map(fn($field) => $row[$field], $fields), ',', '"', '', "\n");
        }
        rewind($csv);
        header('Content-Type: text/csv; charset=utf-8');
        header('Content-Disposition: attachment; filename="datapulse-monthly.csv"');
        fpassthru($csv);
        fclose($csv);
        exit;
    }
    json_response(200, $data);
} catch (InvalidArgumentException $err) {
    json_response(400, ['error'=>$err->getMessage()]);
} catch (Throwable $err) {
    error_log('DataPulse API request failed: ' . get_class($err));
    json_response(503, ['error'=>'Warehouse or analytics unavailable']);
}
