<?php
require_once __DIR__ . '/../config.php';

try {
    $db = getDB();
    $method = $_SERVER['REQUEST_METHOD'];

    if ($method === 'GET') {
        if (!empty($_GET['share_token'])) {
            $stmt = $db->prepare('SELECT * FROM clients WHERE share_token = ? LIMIT 1');
            $stmt->execute([trim($_GET['share_token'])]);
            $client = $stmt->fetch();
            if (!$client) {
                jsonResponse(['ok' => false, 'error' => 'Shared portfolio not found'], 404);
            }
            jsonResponse(['ok' => true, 'client' => $client]);
        }

        $stmt = $db->query('SELECT * FROM clients ORDER BY id ASC');
        jsonResponse(['ok' => true, 'clients' => $stmt->fetchAll()]);
    }

    if ($method === 'POST') {
        $body = getJsonBody();
        $name = trim($body['name'] ?? '');
        if ($name === '') {
            jsonResponse(['ok' => false, 'error' => 'Client name is required'], 400);
        }
        $email = trim($body['email'] ?? '') ?: null;
        $phone = trim($body['phone'] ?? '') ?: null;
        $token = bin2hex(random_bytes(8));

        $stmt = $db->prepare('INSERT INTO clients (name, email, phone, share_token) VALUES (?, ?, ?, ?)');
        $stmt->execute([$name, $email, $phone, $token]);

        $id = (int)$db->lastInsertId();
        $stmt = $db->prepare('SELECT * FROM clients WHERE id = ?');
        $stmt->execute([$id]);
        jsonResponse(['ok' => true, 'client' => $stmt->fetch()], 201);
    }

    if ($method === 'DELETE') {
        $id = (int)($_GET['id'] ?? 0);
        if ($id <= 1) {
            jsonResponse(['ok' => false, 'error' => 'Cannot delete default portfolio'], 400);
        }
        $stmt = $db->prepare('DELETE FROM clients WHERE id = ?');
        $stmt->execute([$id]);
        jsonResponse(['ok' => true]);
    }

    jsonResponse(['ok' => false, 'error' => 'Method not allowed'], 405);
} catch (Throwable $e) {
    jsonResponse(['ok' => false, 'error' => $e->getMessage()], 500);
}
