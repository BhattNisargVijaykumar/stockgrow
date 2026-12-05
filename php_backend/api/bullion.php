<?php
require_once __DIR__ . '/../config.php';

try {
    $db = getDB();
    $method = $_SERVER['REQUEST_METHOD'];

    if ($method === 'GET') {
        $stmt = $db->query('SELECT * FROM bullion_rates ORDER BY FIELD(category, "MCX", "AHMEDABAD_LOCAL", "BRANDED"), id ASC');
        jsonResponse(['ok' => true, 'rates' => $stmt->fetchAll()]);
    }

    if ($method === 'POST') {
        $body = getJsonBody();
        $sourceName = trim($body['source_name'] ?? '');
        if ($sourceName === '') {
            jsonResponse(['ok' => false, 'error' => 'source_name is required'], 400);
        }
        $category = strtoupper(trim($body['category'] ?? 'AHMEDABAD_LOCAL'));
        $city = trim($body['city'] ?? 'Ahmedabad');
        $g24 = (float)($body['gold_24k_10g'] ?? 0);
        $g22 = (float)($body['gold_22k_10g'] ?? 0);
        $g18 = (float)($body['gold_18k_10g'] ?? 0);
        $s1kg = (float)($body['silver_1kg'] ?? 0);
        $note = trim($body['making_charge_note'] ?? '') ?: null;

        $stmt = $db->prepare(
            'INSERT INTO bullion_rates (source_name, category, city, gold_24k_10g, gold_22k_10g, gold_18k_10g, silver_1kg, making_charge_note)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?)
             ON DUPLICATE KEY UPDATE
               gold_24k_10g = VALUES(gold_24k_10g),
               gold_22k_10g = VALUES(gold_22k_10g),
               gold_18k_10g = VALUES(gold_18k_10g),
               silver_1kg = VALUES(silver_1kg),
               making_charge_note = COALESCE(VALUES(making_charge_note), making_charge_note)'
        );
        $stmt->execute([$sourceName, $category, $city, $g24, $g22, $g18, $s1kg, $note]);
        jsonResponse(['ok' => true]);
    }

    jsonResponse(['ok' => false, 'error' => 'Method not allowed'], 405);
} catch (Throwable $e) {
    jsonResponse(['ok' => false, 'error' => $e->getMessage()], 500);
}
