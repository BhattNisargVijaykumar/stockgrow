<?php
require_once __DIR__ . '/../config.php';

try {
    $db = getDB();
    $method = $_SERVER['REQUEST_METHOD'];

    if ($method === 'GET') {
        $clientId = (int)($_GET['client_id'] ?? 1);
        $stmt = $db->prepare('SELECT * FROM portfolio_holdings WHERE client_id = ? ORDER BY created_at DESC, id DESC');
        $stmt->execute([$clientId]);
        jsonResponse(['ok' => true, 'holdings' => $stmt->fetchAll()]);
    }

    if ($method === 'POST') {
        $body = getJsonBody();
        $clientId = (int)($body['client_id'] ?? 1);
        $symbol = strtoupper(trim($body['symbol'] ?? ''));
        $assetName = trim($body['asset_name'] ?? $symbol);
        $assetType = strtoupper(trim($body['asset_type'] ?? 'STOCK'));
        $vendorOrExchange = trim($body['vendor_or_exchange'] ?? 'NSE');
        $quantity = (float)($body['quantity'] ?? 0);
        $buyPrice = (float)($body['buy_price'] ?? 0);
        $buyDate = trim($body['buy_date'] ?? date('Y-m-d'));
        $notes = trim($body['notes'] ?? '') ?: null;

        if ($symbol === '' || $quantity <= 0 || $buyPrice <= 0) {
            jsonResponse(['ok' => false, 'error' => 'Valid symbol, quantity, and buy_price are required'], 400);
        }

        $stmt = $db->prepare(
            'INSERT INTO portfolio_holdings (client_id, symbol, asset_name, asset_type, vendor_or_exchange, quantity, buy_price, buy_date, notes)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'
        );
        $stmt->execute([$clientId, $symbol, $assetName, $assetType, $vendorOrExchange, $quantity, $buyPrice, $buyDate, $notes]);
        $id = (int)$db->lastInsertId();

        $stmt = $db->prepare('SELECT * FROM portfolio_holdings WHERE id = ?');
        $stmt->execute([$id]);
        jsonResponse(['ok' => true, 'holding' => $stmt->fetch()], 201);
    }

    if ($method === 'PUT') {
        $body = getJsonBody();
        $id = (int)($body['id'] ?? 0);
        if ($id <= 0) {
            jsonResponse(['ok' => false, 'error' => 'Holding id is required'], 400);
        }
        $quantity = (float)($body['quantity'] ?? 0);
        $buyPrice = (float)($body['buy_price'] ?? 0);
        $buyDate = trim($body['buy_date'] ?? date('Y-m-d'));
        $notes = trim($body['notes'] ?? '') ?: null;

        $stmt = $db->prepare(
            'UPDATE portfolio_holdings SET quantity = ?, buy_price = ?, buy_date = ?, notes = ? WHERE id = ?'
        );
        $stmt->execute([$quantity, $buyPrice, $buyDate, $notes, $id]);
        jsonResponse(['ok' => true]);
    }

    if ($method === 'DELETE') {
        $id = (int)($_GET['id'] ?? 0);
        if ($id <= 0) {
            jsonResponse(['ok' => false, 'error' => 'Holding id is required'], 400);
        }
        $stmt = $db->prepare('DELETE FROM portfolio_holdings WHERE id = ?');
        $stmt->execute([$id]);
        jsonResponse(['ok' => true]);
    }

    jsonResponse(['ok' => false, 'error' => 'Method not allowed'], 405);
} catch (Throwable $e) {
    jsonResponse(['ok' => false, 'error' => $e->getMessage()], 500);
}
