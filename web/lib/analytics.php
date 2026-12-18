<?php
declare(strict_types=1);

/** Read-only SQL analytics for the audited local fictional dataset. */
const START = '2024-01-01';
const END = '2025-12-31';
const ADDITIVE = ['sales_lines','gross_units','returned_units','net_units',
                  'net_revenue_cents','net_cost_cents','gross_profit_cents'];
const DIMENSIONS = [
    'store_id' => ['S01','S02','S03','S04'],
    'region' => ['North','South','East','West'],
    'product_id' => ['P001','P002','P003','P004','P005','P006'],
    'category' => ['Accessories','Home','Office'],
    'channel' => ['online','store'],
];

function filters(string $query): array {
    $result = ['start'=>START,'end'=>END];
    foreach (DIMENSIONS as $key => $_) { $result[$key] = null; }
    if (strlen($query) > 512) { throw new InvalidArgumentException('Query too long'); }
    $seen = [];
    if ($query !== '') {
        foreach (explode('&', $query) as $pair) {
            if (!str_contains($pair, '=') || preg_match('/%(?![0-9A-Fa-f]{2})/', $pair)) {
                throw new InvalidArgumentException('Malformed query');
            }
            [$key, $value] = array_map('urldecode', explode('=', $pair, 2));
            if (!array_key_exists($key, $result) || isset($seen[$key]) || $value === '') {
                throw new InvalidArgumentException('Unknown, duplicate or empty filter');
            }
            $seen[$key] = true;
            $result[$key] = $value;
        }
    }
    foreach (['start','end'] as $key) {
        $value = $result[$key];
        if (!preg_match('/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/D', $value)) {
            throw new InvalidArgumentException('Invalid date filter');
        }
        $date = DateTimeImmutable::createFromFormat('!Y-m-d', $value);
        if (!$date || $date->format('Y-m-d') !== $value || $value < START || $value > END) {
            throw new InvalidArgumentException('Invalid date filter');
        }
    }
    if ($result['start'] > $result['end']) { throw new InvalidArgumentException('Invalid date range'); }
    foreach (DIMENSIONS as $key => $allowed) {
        if ($result[$key] !== null && !in_array($result[$key], $allowed, true)) {
            throw new InvalidArgumentException('Unknown dimension filter');
        }
    }
    return $result;
}

function open_warehouse(string $path): PDO {
    if (PHP_INT_SIZE < 8 || !is_file($path) || !is_readable($path)) {
        throw new RuntimeException('Warehouse unavailable');
    }
    $db = new PDO('sqlite:' . $path, null, null, [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::SQLITE_ATTR_OPEN_FLAGS => PDO::SQLITE_OPEN_READONLY,
    ]);
    $db->exec('PRAGMA query_only=ON');
    $db->exec('PRAGMA trusted_schema=OFF');
    $db->exec('PRAGMA busy_timeout=3000');
    if ((int)$db->query('PRAGMA application_id')->fetchColumn() !== 0x44504C53 ||
        (int)$db->query('PRAGMA user_version')->fetchColumn() !== 1) {
        throw new RuntimeException('Unsupported warehouse');
    }
    return $db;
}

function provenance(PDO $db): array {
    $row = $db->query('SELECT source_sha256, manifest_json FROM source_dataset WHERE id=1')->fetch();
    if (!$row) { throw new RuntimeException('Missing source'); }
    $data = json_decode($row['manifest_json'], true, 32, JSON_THROW_ON_ERROR);
    if (($data['synthetic_only'] ?? false) !== true || ($data['currency'] ?? '') !== 'USD' ||
        ($data['sha256'] ?? '') !== $row['source_sha256'] ||
        !preg_match('/^[a-f0-9]{64}$/D', $row['source_sha256'])) {
        throw new RuntimeException('Invalid source manifest');
    }
    return ['synthetic_only'=>true,'currency'=>'USD','source_sha256'=>$row['source_sha256']];
}

function bps(int $n, int $d): ?int {
    return $d === 0 ? null : ($n < 0 ? -1 : 1) * intdiv(abs($n) * 20000 + $d, 2 * $d);
}
function metrics(array $row): array {
    $result = [];
    foreach (ADDITIVE as $key) { $result[$key] = (int)$row[$key]; }
    return $result + [
        'return_rate_bps'=>bps($result['returned_units'], $result['gross_units']),
        'gross_margin_bps'=>bps($result['gross_profit_cents'], $result['net_revenue_cents']),
    ];
}
function aggregate(PDO $db, array $filters, ?string $group = null): array {
    $parts = ['sold_on BETWEEN ? AND ?'];
    $params = [$filters['start'], $filters['end']];
    foreach (DIMENSIONS as $key => $_) {
        if ($filters[$key] !== null) { $parts[] = "$key = ?"; $params[] = $filters[$key]; }
    }
    $expr = ['month'=>"substr(sold_on,1,7)"];
    foreach (DIMENSIONS as $key => $_) { $expr[$key] = $key; }
    if ($group !== null && !array_key_exists($group, $expr)) {
        throw new InvalidArgumentException('Invalid grouping');
    }
    $select = 'COUNT(*) AS sales_lines';
    foreach (array_slice(ADDITIVE, 1) as $key) {
        $select .= ", COALESCE(SUM($key),0) AS $key";
    }
    $groupSql = $group === null ? '' : $expr[$group];
    $prefix = $group === null ? '' : "$groupSql AS bucket, ";
    $suffix = $group === null ? '' : " GROUP BY $groupSql ORDER BY $groupSql";
    $stmt = $db->prepare("SELECT $prefix$select FROM sales_line_metrics WHERE " .
                         implode(' AND ', $parts) . $suffix);
    $stmt->execute($params);
    if ($group === null) { return metrics($stmt->fetch()); }
    $result = [];
    foreach ($stmt as $row) { $result[$row['bucket']] = metrics($row); }
    return $result;
}

function report(PDO $db, array $filters): array {
    $db->beginTransaction();
    try {
        $provenance = provenance($db);
        $kpis = aggregate($db, $filters);
        $groups = aggregate($db, $filters, 'month');
        $monthly = [];
        $zero = metrics(array_fill_keys(ADDITIVE, 0));
        $date = new DateTimeImmutable(substr($filters['start'],0,7) . '-01');
        $last = substr($filters['end'],0,7);
        while ($date->format('Y-m') <= $last) {
            $month = $date->format('Y-m');
            $monthly[] = ['month'=>$month] + ($groups[$month] ?? $zero);
            $date = $date->modify('+1 month');
        }
        $breakdowns = [];
        foreach (DIMENSIONS as $key => $_) {
            $breakdowns[$key] = [];
            foreach (aggregate($db, $filters, $key) as $value => $row) {
                $breakdowns[$key][] = ['value'=>$value] + $row;
            }
        }
        foreach (array_merge([$monthly], array_values($breakdowns)) as $rows) {
            foreach (ADDITIVE as $key) {
                if (array_sum(array_column($rows, $key)) !== $kpis[$key]) {
                    throw new RuntimeException('Aggregation failed reconciliation');
                }
            }
        }
        $db->commit();
        return ['schema_version'=>1] + $provenance + [
            'filters'=>$filters,'kpis'=>$kpis,'monthly'=>$monthly,'breakdowns'=>$breakdowns,
        ];
    } catch (Throwable $err) {
        if ($db->inTransaction()) { $db->rollBack(); }
        throw $err;
    }
}
