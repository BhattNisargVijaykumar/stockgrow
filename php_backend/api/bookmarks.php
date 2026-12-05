<?php
require_once __DIR__ . '/../config.php';

try {
    $db = getDB();
    $method = $_SERVER['REQUEST_METHOD'];

    if ($method === 'GET') {
        $clientId = (int)($_GET['client_id'] ?? 1);
        $stmt = $db->prepare('SELECT * FROM bookmarks WHERE client_id = ? ORDER BY display_order ASC, id ASC');
        $stmt->execute([$clientId]);
        jsonResponse(['ok' => true, 'bookmarks' => $stmt->fetchAll()]);
    }

    if ($method === 'POST') {
        $body = getJsonBody();
        $clientId = (int)($body['client_id'] ?? 1);
        $symbol = strtoupper(trim($body['symbol'] ?? ''));
        $name = trim($body['name'] ?? $symbol);
        $assetType = strtoupper(trim($body['asset_type'] ?? 'STOCK'));
        $exchange = strtoupper(trim($body['exchange'] ?? 'NSE'));

        if ($symbol === '') {
            jsonResponse(['ok' => false, 'error' => 'Symbol is required'], 400);
        }

        $stmt = $db->prepare(
            'INSERT INTO bookmarks (client_id, symbol, name, asset_type, exchange, display_order)
             VALUES (?, ?, ?, ?, ?, 0)
             ON DUPLICATE KEY UPDATE name = VALUES(name), exchange = VALUES(exchange)'
        );
        $stmt->execute([$clientId, $symbol, $name, $assetType, $exchange]);

        jsonResponse(['ok' => true, 'symbol' => $symbol], 201);
    }

    if ($method === 'DELETE') {
        $clientId = (int)($_GET['client_id'] ?? 1);
        $symbol = strtoupper(trim($_GET['symbol'] ?? ''));
        if ($symbol === '') {
            jsonResponse(['ok' => false, 'error' => 'Symbol is required'], 400);
        }
        $stmt = $db->prepare('DELETE FROM bookmarks WHERE client_id = ? AND symbol = ?');
        $stmt->execute([$clientId, $symbol]);
        jsonResponse(['ok' => true]);
    }

    jsonResponse(['ok' => false, 'error' => 'Method not allowed'], 405);
} catch (Throwable $e) {
    jsonResponse(['ok' => false, 'error' => $e->getMessage()], 500);
}
