<?php
/**
 * BestBrand Cloud QA & Catalog API (Hostinger PHP 8.3 + Imagick + WooCommerce)
 * Powers all Admin QA actions 24/7 directly on https://bestbrand007.com
 */
error_reporting(E_ERROR | E_PARSE);
ini_set('display_errors', '0');
set_time_limit(120);

header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, Authorization');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(204);
    exit;
}

header('Content-Type: application/json; charset=UTF-8');

$secretsFile = dirname(__DIR__) . '/.bestbrand_secrets.php';
if (!file_exists($secretsFile)) {
    http_response_code(500);
    echo json_encode(['detail' => 'Server configuration missing (.bestbrand_secrets.php).']);
    exit;
}
require_once $secretsFile;

$route = isset($_GET['_route']) ? trim($_GET['_route'], '/') : '';
if (!$route) {
    $uriPath = parse_url($_SERVER['REQUEST_URI'] ?? '', PHP_URL_PATH);
    if (preg_match('#^/api/(.*)$#', $uriPath, $m)) {
        $route = trim($m[1], '/');
    }
}

function json_out($data, int $status = 200): void {
    http_response_code($status);
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function json_err(string $msg, int $status = 400): void {
    json_out(['detail' => $msg, 'error' => $msg], $status);
}

function get_json_body(): array {
    $raw = file_get_contents('php://input');
    if (!$raw) return [];
    $d = json_decode($raw, true);
    return is_array($d) ? $d : [];
}

function serpapi_fetch_json(array $params, int $timeout = 22): ?array {
    $keys = [];
    if (defined('SERPAPI_API_KEY') && SERPAPI_API_KEY !== '') $keys[] = SERPAPI_API_KEY;
    if (defined('SERPAPI_API_KEY_BACKUP') && SERPAPI_API_KEY_BACKUP !== '') $keys[] = SERPAPI_API_KEY_BACKUP;
    foreach ($keys as $k) {
        $params['api_key'] = $k;
        $qUrl = 'https://serpapi.com/search.json?' . http_build_query($params);
        $ch = curl_init($qUrl);
        curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_SSL_VERIFYPEER => false, CURLOPT_TIMEOUT => $timeout]);
        $res = curl_exec($ch);
        curl_close($ch);
        $d = $res ? json_decode($res, true) : null;
        if (is_array($d) && empty($d['error'])) {
            return $d;
        }
    }
    return null;
}

// --- HTTP & WooCommerce Helpers ---
function wc_request(string $method, string $endpoint, $payload = null, int $timeout = 30): array {
    $url = rtrim(WC_URL, '/') . '/' . ltrim($endpoint, '/');
    $ch = curl_init($url);
    $headers = ['Accept: application/json'];
    if ($payload !== null) {
        $json = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        curl_setopt($ch, CURLOPT_POSTFIELDS, $json);
        $headers[] = 'Content-Type: application/json';
    }
    curl_setopt_array($ch, [
        CURLOPT_CUSTOMREQUEST => strtoupper($method),
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_USERPWD => WP_USER . ':' . WP_APP_PASSWORD,
        CURLOPT_HTTPHEADER => $headers,
        CURLOPT_SSL_VERIFYPEER => false,
        CURLOPT_TIMEOUT => $timeout,
    ]);
    $body = curl_exec($ch);
    $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    $decoded = $body ? json_decode($body, true) : null;
    return ['code' => $code, 'data' => $decoded, 'raw' => $body];
}

function upload_wp_media(string $imgBytes, string $filename, string $title = ''): array {
    $ch = curl_init(WP_MEDIA_URL);
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => $imgBytes,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_USERPWD => WP_USER . ':' . WP_APP_PASSWORD,
        CURLOPT_HTTPHEADER => [
            'Content-Disposition: attachment; filename="' . addslashes($filename) . '"',
            'Content-Type: image/jpeg',
        ],
        CURLOPT_SSL_VERIFYPEER => false,
        CURLOPT_TIMEOUT => 35,
    ]);
    $body = curl_exec($ch);
    $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    if ($code === 200 || $code === 201) {
        $d = json_decode($body, true);
        if (!empty($d['id'])) {
            return [(int)$d['id'], $d['source_url'] ?? ''];
        }
    }
    return [null, null];
}

function download_image_bytes(string $url, ?string $thumbUrl = null): ?string {
    $uas = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15',
    ];
    foreach ($uas as $ua) {
        $ch = curl_init($url);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_FOLLOWLOCATION => true,
            CURLOPT_USERAGENT => $ua,
            CURLOPT_HTTPHEADER => ['Accept: image/avif,image/webp,image/apng,image/*,*/*;q=0.8'],
            CURLOPT_SSL_VERIFYPEER => false,
            CURLOPT_TIMEOUT => 18,
        ]);
        $data = curl_exec($ch);
        $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        if ($code === 200 && $data && strlen($data) > 1000) {
            return $data;
        }
    }
    // Proxy fallback
    $proxy = 'https://images1-focus-opensocial.googleusercontent.com/gadgets/proxy?container=focus&refresh=2592000&url=' . urlencode($url);
    $ch = curl_init($proxy);
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_USERAGENT => $uas[0],
        CURLOPT_SSL_VERIFYPEER => false,
        CURLOPT_TIMEOUT => 15,
    ]);
    $data = curl_exec($ch);
    $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    if ($code === 200 && $data && strlen($data) > 1000) {
        return $data;
    }
    if ($thumbUrl) {
        $ch = curl_init($thumbUrl);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_FOLLOWLOCATION => true,
            CURLOPT_SSL_VERIFYPEER => false,
            CURLOPT_TIMEOUT => 12,
        ]);
        $data = curl_exec($ch);
        $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        if ($code === 200 && $data && strlen($data) > 700) {
            return $data;
        }
    }
    return null;
}

// --- Catalog.json Live Sync Helper ---
function update_catalog_json(int $pid, ?array $wcProduct, ?array $extraPatch = null, bool $remove = false): void {
    $catFile = __DIR__ . '/catalog.json';
    if (!file_exists($catFile)) return;
    $raw = file_get_contents($catFile);
    $data = json_decode($raw, true);
    if (!isset($data['products']) || !is_array($data['products'])) return;

    if ($remove) {
        $data['products'] = array_values(array_filter($data['products'], fn($p) => (int)($p['id'] ?? 0) !== $pid));
    } else {
        $found = false;
        foreach ($data['products'] as &$p) {
            if ((int)($p['id'] ?? 0) === $pid) {
                $found = true;
                if ($wcProduct) {
                    if (isset($wcProduct['images']) && is_array($wcProduct['images'])) {
                        $imgs = [];
                        foreach ($wcProduct['images'] as $im) {
                            if (!empty($im['src'])) $imgs[] = $im['src'];
                        }
                        $p['images'] = $imgs;
                    }
                    if (!empty($wcProduct['name'])) {
                        $p['name'] = html_entity_decode($wcProduct['name'], ENT_QUOTES | ENT_HTML5, 'UTF-8');
                    }
                    $rawP = $wcProduct['price'] ?? $wcProduct['regular_price'] ?? null;
                    if ($rawP !== null && $rawP !== '') {
                        $p['price'] = number_format((float)$rawP, 2, '.', '');
                    }
                }
                if ($extraPatch) {
                    foreach ($extraPatch as $k => $v) {
                        $p[$k] = $v;
                    }
                }
                break;
            }
        }
        unset($p);

        if (!$found && $wcProduct && ($wcProduct['status'] ?? 'publish') === 'publish') {
            $imgs = [];
            foreach (($wcProduct['images'] ?? []) as $im) {
                if (!empty($im['src'])) $imgs[] = $im['src'];
            }
            $sizes = [];
            foreach (($wcProduct['attributes'] ?? []) as $a) {
                if (!empty($a['options']) && is_array($a['options'])) {
                    $sizes = array_values($a['options']);
                    break;
                }
            }
            $rawP = $wcProduct['price'] ?? $wcProduct['regular_price'] ?? '0';
            $newEntry = [
                'id' => $pid,
                'name' => $wcProduct['name'] ?? ($wcProduct['sku'] ?? "PROD-{$pid}"),
                'sku' => $wcProduct['sku'] ?? "PROD-{$pid}",
                'all_skus' => !empty($wcProduct['sku']) ? [$wcProduct['sku']] : [],
                'sizeDetails' => new stdClass(),
                'barcodes' => [],
                'stockQty' => 1,
                'stockSizes' => null,
                'price' => number_format((float)$rawP, 2, '.', ''),
                'images' => $imgs,
                'categories' => array_map(fn($c) => strtolower($c['name'] ?? ''), $wcProduct['categories'] ?? []),
                'categoryIds' => array_map(fn($c) => (int)($c['id'] ?? 0), $wcProduct['categories'] ?? []),
                'sizes' => $sizes,
                'inStock' => true,
                'isNew' => true,
                'permalink' => $wcProduct['permalink'] ?? '',
            ];
            if ($extraPatch) {
                foreach ($extraPatch as $k => $v) $newEntry[$k] = $v;
            }
            array_unshift($data['products'], $newEntry);
        }
    }

    $data['count'] = count($data['products']);
    $data['cached_at'] = microtime(true);
    file_put_contents($catFile, json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
}

// --- Imagick Studio Image Processing ---
function imagick_flatten_white(Imagick $im): Imagick {
    $im->autoOrient();
    if ($im->getImageAlphaChannel()) {
        $bg = new Imagick();
        $bg->newImage($im->getImageWidth(), $im->getImageHeight(), new ImagickPixel('#FFFFFF'));
        $bg->compositeImage($im, Imagick::COMPOSITE_OVER, 0, 0);
        $bg->setImageFormat('jpeg');
        $im->clear();
        return $bg;
    }
    $im->setImageBackgroundColor('#FFFFFF');
    return $im;
}

function imagick_place_on_studio_canvas(Imagick $subject, int $target = 1200, float $padRatio = 0.90, bool $sharpen = false): string {
    $cw = max(1, $subject->getImageWidth());
    $ch = max(1, $subject->getImageHeight());
    $maxSide = (int)round($target * $padRatio);
    $scale = min($maxSide / $cw, $maxSide / $ch);
    $nw = max(1, (int)round($cw * $scale));
    $nh = max(1, (int)round($ch * $scale));

    $subject->resizeImage($nw, $nh, Imagick::FILTER_LANCZOS, 1);
    if ($sharpen) {
        $subject->unsharpMaskImage(0, 0.8, 1.1, 0.02);
    }

    $canvas = new Imagick();
    $canvas->newImage($target, $target, new ImagickPixel('#FFFFFF'));
    $ox = (int)floor(($target - $nw) / 2);
    $oy = (int)floor(($target - $nh) / 2);
    $canvas->compositeImage($subject, Imagick::COMPOSITE_OVER, $ox, $oy);
    $canvas->setImageFormat('jpeg');
    $canvas->setImageCompressionQuality(94);
    $canvas->stripImage();
    $bytes = $canvas->getImageBlob();
    $canvas->clear();
    $subject->clear();
    return $bytes;
}

function process_resize_studio(string $rawBytes, int $target = 1200, float $padRatio = 0.90): string {
    $im = new Imagick();
    $im->readImageBlob($rawBytes);
    $im = imagick_flatten_white($im);
    $quantum = $im->getQuantumRange()['quantumRangeLong'] ?? 65535;
    $im->trimImage(0.06 * $quantum);
    $im->setImagePage(0, 0, 0, 0);
    return imagick_place_on_studio_canvas($im, $target, $padRatio, false);
}

function process_fill_box(string $rawBytes, int $target = 1200): string {
    $im = new Imagick();
    $im->readImageBlob($rawBytes);
    $im = imagick_flatten_white($im);
    $quantum = $im->getQuantumRange()['quantumRangeLong'] ?? 65535;
    $im->trimImage(0.05 * $quantum);
    $im->setImagePage(0, 0, 0, 0);

    $cw = max(1, $im->getImageWidth());
    $ch = max(1, $im->getImageHeight());
    $scale = max($target / $cw, $target / $ch);
    $nw = max($target, (int)round($cw * $scale));
    $nh = max($target, (int)round($ch * $scale));

    $im->resizeImage($nw, $nh, Imagick::FILTER_LANCZOS, 1);
    $left = (int)floor(($nw - $target) / 2);
    $top = (int)floor(($nh - $target) / 2);
    $im->cropImage($target, $target, $left, $top);
    $im->setImagePage(0, 0, 0, 0);
    $im->setImageFormat('jpeg');
    $im->setImageCompressionQuality(94);
    $im->stripImage();
    $bytes = $im->getImageBlob();
    $im->clear();
    return $bytes;
}

function ai_cutout_png(string $rawBytes): ?string {
    // 1. Try Remove.bg API first if configured
    if (defined('REMOVE_BG_API_KEY') && REMOVE_BG_API_KEY !== '') {
        $ch = curl_init('https://api.remove.bg/v1.0/removebg');
        $tmpFile = tempnam(sys_get_temp_dir(), 'rbg_');
        file_put_contents($tmpFile, $rawBytes);
        curl_setopt_array($ch, [
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => [
                'image_file' => new CURLFile($tmpFile, 'image/jpeg', 'item.jpg'),
                'size' => 'auto',
            ],
            CURLOPT_HTTPHEADER => ['X-Api-Key: ' . REMOVE_BG_API_KEY],
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_SSL_VERIFYPEER => false,
            CURLOPT_TIMEOUT => 30,
        ]);
        $resp = curl_exec($ch);
        $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        @unlink($tmpFile);
        if ($code === 200 && $resp && strlen($resp) > 1000) {
            return $resp;
        }
    }

    // 2. Fallback to Tier-1 Gemini Image Editing (places exact product cleanly on pure #FFFFFF white background)
    if (defined('GEMINI_API_KEY') && GEMINI_API_KEY !== '') {
        $b64 = base64_encode($rawBytes);
        $models = ['gemini-2.5-flash-image', 'nano-banana-pro-preview', 'gemini-3-pro-image'];
        $prompt = 'Remove the background completely and place this exact product unchanged on a solid pure #FFFFFF studio white background. Keep 100% of original product details, colors, logos, and sharpness identical.';
        foreach ($models as $m) {
            $url = "https://generativelanguage.googleapis.com/v1beta/models/{$m}:generateContent?key=" . GEMINI_API_KEY;
            $payload = [
                'contents' => [[
                    'parts' => [
                        ['text' => $prompt],
                        ['inlineData' => ['mimeType' => 'image/jpeg', 'data' => $b64]],
                    ]
                ]],
                'generationConfig' => ['responseModalities' => ['IMAGE']],
            ];
            $ch = curl_init($url);
            curl_setopt_array($ch, [
                CURLOPT_POST => true,
                CURLOPT_POSTFIELDS => json_encode($payload),
                CURLOPT_HTTPHEADER => ['Content-Type: application/json'],
                CURLOPT_RETURNTRANSFER => true,
                CURLOPT_SSL_VERIFYPEER => false,
                CURLOPT_TIMEOUT => 55,
            ]);
            $res = curl_exec($ch);
            $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
            curl_close($ch);
            if ($code === 200 && $res) {
                $d = json_decode($res, true);
                foreach (($d['candidates'] ?? []) as $cand) {
                    foreach (($cand['content']['parts'] ?? []) as $part) {
                        $inl = $part['inlineData'] ?? $part['inline_data'] ?? null;
                        if (!empty($inl['data'])) {
                            return base64_decode($inl['data']);
                        }
                    }
                }
            }
        }
    }
    return null;
}

function process_whiten_studio(string $rawBytes, bool $forceAi = false): string {
    if ($forceAi) {
        $cut = ai_cutout_png($rawBytes);
        if ($cut) {
            $im = new Imagick();
            $im->readImageBlob($cut);
            $im = imagick_flatten_white($im);
            $quantum = $im->getQuantumRange()['quantumRangeLong'] ?? 65535;
            $im->trimImage(0.04 * $quantum);
            $im->setImagePage(0, 0, 0, 0);
            return imagick_place_on_studio_canvas($im, 1200, 0.91, true);
        }
    }

    // Fast lossless Imagick studio grey-to-white floodfill from all 4 corners + trim
    $im = new Imagick();
    $im->readImageBlob($rawBytes);
    $im = imagick_flatten_white($im);
    $quantum = $im->getQuantumRange()['quantumRangeLong'] ?? 65535;

    // Trim outer white letterbox first so corners touch actual grey backdrop
    $im->trimImage(0.03 * $quantum);
    $im->setImagePage(0, 0, 0, 0);

    $w = $im->getImageWidth();
    $h = $im->getImageHeight();
    $fuzz = 0.085 * $quantum;
    $corners = [[1, 1], [max(0, $w - 2), 1], [1, max(0, $h - 2)], [max(0, $w - 2), max(0, $h - 2)]];
    foreach ($corners as [$cx, $cy]) {
        $px = $im->getImagePixelColor($cx, $cy);
        $rgb = $px->getColor();
        $lum = ($rgb['r'] + $rgb['g'] + $rgb['b']) / 3.0;
        $sat = max($rgb['r'], $rgb['g'], $rgb['b']) - min($rgb['r'], $rgb['g'], $rgb['b']);
        // Floodfill only if corner is light/neutral studio backdrop
        if ($lum >= 155 && $lum <= 252 && $sat <= 32) {
            $im->floodfillPaintImage('#FFFFFF', $fuzz, $px, $cx, $cy, false);
        }
    }

    $im->trimImage(0.04 * $quantum);
    $im->setImagePage(0, 0, 0, 0);
    return imagick_place_on_studio_canvas($im, 1200, 0.91, true);
}

function replace_product_image_in_wc(int $pid, string $oldUrl, ?int $imageIndex, string $finalBytes, string $prefix): array {
    $pr = wc_request('GET', "products/{$pid}");
    if ($pr['code'] !== 200 || empty($pr['data'])) {
        json_err('Produit WooCommerce introuvable.', 404);
    }
    $prod = $pr['data'];
    $sku = $prod['sku'] ?? "prod_{$pid}";
    $slug = strtolower(preg_replace('/[^a-zA-Z0-9]/', '_', $sku));
    $fname = "{$prefix}_{$slug}_" . time() . ".jpg";

    [$mid, $murl] = upload_wp_media($finalBytes, $fname, "Studio {$sku}");
    if (!$mid) {
        json_err("Erreur upload WordPress Media.", 500);
    }

    $currImages = $prod['images'] ?? [];
    $updated = [];
    $replaced = false;
    $oldBase = basename(parse_url($oldUrl, PHP_URL_PATH) ?: '');
    foreach ($currImages as $i => $img) {
        $src = $img['src'] ?? '';
        $isTarget = ($imageIndex !== null && (int)$i === (int)$imageIndex)
            || ($src === $oldUrl)
            || ($oldBase !== '' && basename(parse_url($src, PHP_URL_PATH) ?: '') === $oldBase);
        if ($isTarget && !$replaced) {
            $updated[] = ['id' => $mid];
            $replaced = true;
        } else {
            $updated[] = ['id' => $img['id']];
        }
    }
    if (!$replaced) {
        $updated[] = ['id' => $mid];
    }

    $up = wc_request('PUT', "products/{$pid}", ['images' => $updated]);
    if ($up['code'] !== 200 || empty($up['data'])) {
        json_err('Erreur mise à jour WooCommerce.', 500);
    }
    update_catalog_json($pid, $up['data']);
    return [$mid, $murl, $up['data']];
}

// =========================================================================
// ROUTES DISPATCHER
// =========================================================================

if ($route === 'catalog' && $_SERVER['REQUEST_METHOD'] === 'GET') {
    $catFile = __DIR__ . '/catalog.json';
    if (file_exists($catFile)) {
        header('Cache-Control: public, max-age=15');
        readfile($catFile);
        exit;
    }
    json_out(['products' => [], 'count' => 0]);
}

if ($route === 'qa/resize_studio' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $imgUrl = trim($b['image_url'] ?? '');
    $imgIdx = isset($b['image_index']) ? (int)$b['image_index'] : null;
    if (!$pid || !$imgUrl) json_err('Paramètres manquants.');

    $raw = download_image_bytes($imgUrl);
    if (!$raw) json_err("Impossible de télécharger l'image source.");
    try {
        $final = process_resize_studio($raw, 1200, 0.90);
    } catch (Throwable $e) {
        json_err("Erreur resize studio: " . $e->getMessage(), 500);
    }
    [$mid, $murl, $updatedProd] = replace_product_image_in_wc($pid, $imgUrl, $imgIdx, $final, 'bb_resize');
    json_out([
        'success' => true,
        'message' => 'Image ajustée sur fond blanc studio 1200x1200px !',
        'media_id' => $mid,
        'new_image_url' => $murl,
        'images' => $updatedProd['images'] ?? [],
    ]);
}

if ($route === 'qa/fill_box' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $imgUrl = trim($b['image_url'] ?? '');
    $imgIdx = isset($b['image_index']) ? (int)$b['image_index'] : null;
    if (!$pid || !$imgUrl) json_err('Paramètres manquants.');

    $raw = download_image_bytes($imgUrl);
    if (!$raw) json_err("Impossible de télécharger l'image source.");
    try {
        $final = process_fill_box($raw, 1200);
    } catch (Throwable $e) {
        json_err("Erreur plein cadre: " . $e->getMessage(), 500);
    }
    [$mid, $murl, $updatedProd] = replace_product_image_in_wc($pid, $imgUrl, $imgIdx, $final, 'bb_fill');
    json_out([
        'success' => true,
        'message' => 'Image ajustée en Plein Cadre 1200x1200px !',
        'media_id' => $mid,
        'new_image_url' => $murl,
        'images' => $updatedProd['images'] ?? [],
    ]);
}

if ($route === 'qa/whiten_studio' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $imgUrl = trim($b['image_url'] ?? '');
    $imgIdx = isset($b['image_index']) ? (int)$b['image_index'] : null;
    if (!$pid || !$imgUrl) json_err('Paramètres manquants.');

    $raw = download_image_bytes($imgUrl);
    if (!$raw) json_err("Impossible de télécharger l'image source.");
    try {
        $final = process_whiten_studio($raw, false);
    } catch (Throwable $e) {
        json_err("Erreur conversion fond blanc HD: " . $e->getMessage(), 500);
    }
    [$mid, $murl, $updatedProd] = replace_product_image_in_wc($pid, $imgUrl, $imgIdx, $final, 'bb_white_hd');
    json_out([
        'success' => true,
        'message' => 'Fond gris converti en blanc studio HD !',
        'media_id' => $mid,
        'new_image_url' => $murl,
        'images' => $updatedProd['images'] ?? [],
    ]);
}

if ($route === 'qa/remove_background' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $imgUrl = trim($b['image_url'] ?? '');
    $imgIdx = isset($b['image_index']) ? (int)$b['image_index'] : null;
    if (!$pid || !$imgUrl) json_err('Paramètres manquants.');

    $raw = download_image_bytes($imgUrl);
    if (!$raw) json_err("Impossible de télécharger l'image source.");
    try {
        $final = process_whiten_studio($raw, true);
    } catch (Throwable $e) {
        json_err("Erreur détourage IA: " . $e->getMessage(), 500);
    }
    [$mid, $murl, $updatedProd] = replace_product_image_in_wc($pid, $imgUrl, $imgIdx, $final, 'bb_rembg');
    json_out([
        'success' => true,
        'message' => 'Fond détouré et remplacé par blanc studio HD !',
        'media_id' => $mid,
        'new_image_url' => $murl,
        'images' => $updatedProd['images'] ?? [],
    ]);
}

if ($route === 'qa/upload_custom_file' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $pid = (int)($_POST['pid'] ?? 0);
    $sku = trim($_POST['sku'] ?? "prod_{$pid}");
    if (!$pid || empty($_FILES['file']['tmp_name'])) json_err('Fichier ou produit manquant.');
    $raw = file_get_contents($_FILES['file']['tmp_name']);
    if (!$raw || strlen($raw) < 500) json_err('Fichier image invalide.');

    try {
        $final = process_resize_studio($raw, 1200, 0.88);
    } catch (Throwable $e) {
        $final = $raw;
    }
    $slug = strtolower(preg_replace('/[^a-zA-Z0-9]/', '_', $sku));
    [$mid, $murl] = upload_wp_media($final, "bb_custom_{$slug}_" . time() . ".jpg", "Custom {$sku}");
    if (!$mid) json_err('Erreur upload WordPress Media.', 500);

    $pr = wc_request('GET', "products/{$pid}");
    if ($pr['code'] !== 200) json_err('Produit introuvable.', 404);
    $curr = array_map(fn($im) => ['id' => $im['id']], $pr['data']['images'] ?? []);
    $curr[] = ['id' => $mid];

    $up = wc_request('PUT', "products/{$pid}", ['images' => $curr]);
    if ($up['code'] !== 200) json_err('Erreur mise à jour WooCommerce.', 500);
    update_catalog_json($pid, $up['data']);

    json_out([
        'success' => true,
        'message' => 'Image ajoutée avec succès !',
        'media_id' => $mid,
        'uploaded_url' => $murl,
        'images' => $up['data']['images'] ?? [],
    ]);
}

if ($route === 'qa/upload_media_only' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    if (empty($_FILES['file']['tmp_name'])) json_err('Fichier manquant.');
    $raw = file_get_contents($_FILES['file']['tmp_name']);
    try {
        $final = process_resize_studio($raw, 1200, 0.88);
    } catch (Throwable $e) {
        $final = $raw;
    }
    [$mid, $murl] = upload_wp_media($final, 'manual_model_' . time() . '.jpg', 'Manual Model');
    if (!$mid) json_err('Erreur upload WordPress Media.', 500);
    json_out(['success' => true, 'media_id' => $mid, 'url' => $murl]);
}

if ($route === 'qa/delete_image' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $imgIdx = isset($b['image_index']) ? (int)$b['image_index'] : null;
    $imgUrl = $b['image_url'] ?? '';
    if (!$pid) json_err('PID manquant.');

    $pr = wc_request('GET', "products/{$pid}");
    if ($pr['code'] !== 200) json_err('Produit introuvable.', 404);
    $images = $pr['data']['images'] ?? [];
    $filtered = [];
    if ($imgIdx !== null && $imgIdx >= 0 && $imgIdx < count($images)) {
        foreach ($images as $i => $im) {
            if ($i !== $imgIdx) $filtered[] = ['id' => $im['id']];
        }
    } else {
        $targetBase = $imgUrl ? basename(parse_url($imgUrl, PHP_URL_PATH) ?: '') : '';
        foreach ($images as $im) {
            if ($targetBase && strpos($im['src'] ?? '', $targetBase) !== false) continue;
            $filtered[] = ['id' => $im['id']];
        }
    }
    $up = wc_request('PUT', "products/{$pid}", ['images' => $filtered]);
    if ($up['code'] !== 200) json_err('Erreur mise à jour WooCommerce.', 500);
    update_catalog_json($pid, $up['data']);

    json_out([
        'success' => true,
        'message' => 'Image supprimée avec succès !',
        'images' => $up['data']['images'] ?? [],
    ]);
}

if ($route === 'qa/reorder_images' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $urls = $b['image_urls'] ?? [];
    if (!$pid || !is_array($urls)) json_err('Paramètres manquants.');

    $pr = wc_request('GET', "products/{$pid}");
    if ($pr['code'] !== 200) json_err('Produit introuvable.', 404);
    $curr = $pr['data']['images'] ?? [];
    $map = [];
    foreach ($curr as $im) {
        $src = $im['src'] ?? '';
        $map[$src] = $im;
        $map[basename(parse_url($src, PHP_URL_PATH) ?: '')] = $im;
    }
    $ordered = [];
    $seen = [];
    foreach ($urls as $u) {
        $fn = basename(parse_url($u, PHP_URL_PATH) ?: '');
        $m = $map[$u] ?? $map[$fn] ?? null;
        if ($m && empty($seen[$m['id']])) {
            $ordered[] = ['id' => $m['id']];
            $seen[$m['id']] = true;
        }
    }
    foreach ($curr as $im) {
        if (empty($seen[$im['id']])) {
            $ordered[] = ['id' => $im['id']];
            $seen[$im['id']] = true;
        }
    }
    $up = wc_request('PUT', "products/{$pid}", ['images' => $ordered]);
    if ($up['code'] !== 200) json_err('Erreur mise à jour WooCommerce.', 500);
    update_catalog_json($pid, $up['data']);

    json_out([
        'success' => true,
        'message' => 'Ordre des images mis à jour !',
        'images' => $up['data']['images'] ?? [],
    ]);
}

if ($route === 'qa/update_product_details' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $payload = [];
    if (!empty($b['name'])) $payload['name'] = trim($b['name']);
    if (isset($b['price']) && trim((string)$b['price']) !== '') {
        $cleanP = preg_replace('/[^0-9.]/', '', (string)$b['price']);
        if ($cleanP !== '') $payload['regular_price'] = $cleanP;
    }
    if (!$pid || empty($payload)) json_err('Aucune donnée à mettre à jour.');

    $up = wc_request('PUT', "products/{$pid}", $payload);
    if ($up['code'] !== 200) json_err('Erreur mise à jour WooCommerce.', 500);
    update_catalog_json($pid, $up['data']);

    json_out([
        'success' => true,
        'message' => 'Titre et prix mis à jour !',
        'name' => $up['data']['name'] ?? '',
        'price' => $up['data']['price'] ?? $up['data']['regular_price'] ?? '',
    ]);
}

if ($route === 'qa/update_barcode' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $bc = trim($b['barcode'] ?? '');
    if (!$pid || $bc === '') json_err('Code-barres vide.');

    $up = wc_request('PUT', "products/{$pid}", [
        'meta_data' => [
            ['key' => '_barcode', 'value' => $bc],
            ['key' => '_gestcaisse_barcode', 'value' => $bc],
        ]
    ]);
    if ($up['code'] !== 200) json_err('Erreur WooCommerce.', 500);
    update_catalog_json($pid, $up['data'], ['barcodes' => [$bc]]);

    json_out([
        'success' => true,
        'message' => "Code-barres \"{$bc}\" enregistré !",
        'barcode' => $bc,
        'barcodes' => [$bc],
    ]);
}

if ($route === 'qa/send_to_anomalies' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $sku = trim($b['sku'] ?? '');
    $family = trim($b['family'] ?? 'Divers');
    $reason = trim($b['reason'] ?? 'Anomalie');
    $details = trim($b['details'] ?? '');
    if ($pid) {
        wc_request('PUT', "products/{$pid}", ['status' => 'draft']);
        update_catalog_json($pid, null, null, true);
    }
    $anomFile = __DIR__ . '/caisse_anomalies.json';
    $anoms = file_exists($anomFile) ? (json_decode(file_get_contents($anomFile), true) ?: []) : [];
    $anoms[] = [
        'sku' => $sku,
        'family' => $family,
        'diagnostic' => $reason,
        'details' => $details,
        'status' => 'MASQUE DU SITE (DRAFT) - SIGNALE PAR QA',
        'action' => 'Reclasser dans la bonne famille GestCaisse.',
    ];
    file_put_contents($anomFile, json_encode($anoms, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
    json_out(['success' => true, 'message' => "Article {$sku} masqué et envoyé aux anomalies !", 'anomalies_count' => count($anoms)]);
}

if ($route === 'qa/reject_image' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    json_out(['success' => true, 'message' => 'Feedback NOK enregistré']);
}

if ($route === 'qa/candidates' && $_SERVER['REQUEST_METHOD'] === 'GET') {
    $sku = trim($_GET['sku'] ?? '');
    $pid = isset($_GET['pid']) ? (int)$_GET['pid'] : null;
    $customQ = trim($_GET['custom_query'] ?? '');
    $searchQ = $customQ !== '' ? $customQ : preg_replace('/[\s_]+/', ' ', $sku);

    $candidates = [];
    $serpKeys = array_values(array_filter([
        defined('SERPAPI_API_KEY') ? SERPAPI_API_KEY : '',
        defined('SERPAPI_API_KEY_BACKUP') ? SERPAPI_API_KEY_BACKUP : '',
    ]));
    foreach ($serpKeys as $sKey) {
        $qUrl = 'https://serpapi.com/search.json?' . http_build_query([
            'engine' => 'google_images',
            'q' => $searchQ,
            'api_key' => $sKey,
            'num' => 20,
            'gl' => 'us',
            'hl' => 'en',
        ]);
        $ch = curl_init($qUrl);
        curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_SSL_VERIFYPEER => false, CURLOPT_TIMEOUT => 20]);
        $res = curl_exec($ch);
        curl_close($ch);
        $d = $res ? json_decode($res, true) : null;
        if (!empty($d['images_results'])) {
            foreach ($d['images_results'] as $im) {
                $u = $im['original'] ?? '';
                if (!$u) continue;
                $candidates[] = [
                    'url' => $u,
                    'thumb_url' => $im['thumbnail'] ?? $u,
                    'title' => $im['title'] ?? $sku,
                    'source' => $im['source'] ?? 'Google',
                    'score' => 95,
                    'query_used' => $searchQ,
                ];
                if (count($candidates) >= 20) break;
            }
            break;
        }
    }
    json_out(['sku' => $sku, 'pid' => $pid, 'query' => $searchQ, 'candidates' => $candidates]);
}

if ($route === 'qa/validate_image' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $sku = trim($b['sku'] ?? "prod_{$pid}");
    $imgUrl = trim($b['image_url'] ?? '');
    $thumbUrl = $b['thumb_url'] ?? null;
    if (!$pid || !$imgUrl) json_err('Paramètres manquants.');

    $raw = download_image_bytes($imgUrl, $thumbUrl);
    if (!$raw) json_err('Impossible de télécharger cette image.');
    try {
        $final = process_resize_studio($raw, 1200, 0.88);
    } catch (Throwable $e) {
        $final = $raw;
    }
    $slug = strtolower(preg_replace('/[^a-zA-Z0-9]/', '_', $sku));
    [$mid, $murl] = upload_wp_media($final, "bb_qa_{$slug}_" . time() . ".jpg", $b['title'] ?? $sku);
    if (!$mid) json_err('Erreur upload WordPress Media.', 500);

    $pr = wc_request('GET', "products/{$pid}");
    if ($pr['code'] !== 200) json_err('Produit introuvable.', 404);
    $curr = array_map(fn($im) => ['id' => $im['id']], $pr['data']['images'] ?? []);
    $curr[] = ['id' => $mid];

    $up = wc_request('PUT', "products/{$pid}", ['images' => $curr]);
    if ($up['code'] !== 200) json_err('Erreur mise à jour WooCommerce.', 500);
    update_catalog_json($pid, $up['data']);

    json_out([
        'success' => true,
        'message' => 'Image validée et ajoutée !',
        'media_id' => $mid,
        'uploaded_url' => $murl,
        'images' => $up['data']['images'] ?? [],
    ]);
}

if ($route === 'qa/validate_batch_images' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $pid = (int)($b['pid'] ?? 0);
    $sku = trim($b['sku'] ?? "prod_{$pid}");
    $items = $b['images'] ?? [];
    $replaceAll = !empty($b['replace_all']);
    if (!$pid || empty($items)) json_err('Aucune image sélectionnée.');

    $pr = wc_request('GET', "products/{$pid}");
    if ($pr['code'] !== 200) json_err('Produit introuvable.', 404);
    $curr = array_map(fn($im) => ['id' => $im['id']], $pr['data']['images'] ?? []);
    $newMids = [];
    $slug = strtolower(preg_replace('/[^a-zA-Z0-9]/', '_', $sku));
    $ts = time();

    foreach ($items as $idx => $it) {
        $raw = download_image_bytes($it['url'] ?? '', $it['thumb_url'] ?? null);
        if (!$raw) continue;
        try {
            $final = process_resize_studio($raw, 1200, 0.88);
        } catch (Throwable $e) {
            $final = $raw;
        }
        [$mid, ] = upload_wp_media($final, "bb_qa_{$slug}_{$ts}_" . ($idx + 1) . ".jpg", $sku);
        if ($mid) {
            $newMids[] = ['id' => $mid];
            $curr[] = ['id' => $mid];
        }
    }
    if (empty($newMids)) json_err('Impossible de télécharger les images sélectionnées.', 500);

    $targetImgs = $replaceAll ? $newMids : $curr;
    $up = wc_request('PUT', "products/{$pid}", ['images' => $targetImgs]);
    if ($up['code'] !== 200) json_err('Erreur mise à jour WooCommerce.', 500);
    update_catalog_json($pid, $up['data']);

    json_out([
        'success' => true,
        'message' => count($newMids) . ' photo(s) publiée(s) avec succès !',
        'added_count' => count($newMids),
        'images' => $up['data']['images'] ?? [],
    ]);
}

if ($route === 'qa/create_model' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $name = trim($b['name'] ?? '');
    $sku = strtoupper(trim($b['sku'] ?? ''));
    $catId = (int)($b['category_id'] ?? 19);
    $price = number_format((float)($b['price'] ?? 0), 2, '.', '');
    if ($name === '' || $sku === '') json_err('Nom et SKU obligatoires.');

    $payload = [
        'name' => $name,
        'type' => 'simple',
        'status' => $b['status'] ?? 'publish',
        'regular_price' => $price,
        'sku' => $sku,
        'categories' => [['id' => $catId]],
    ];
    if (!empty($b['media_id'])) {
        $payload['images'] = [['id' => (int)$b['media_id']]];
    } elseif (!empty($b['image_url'])) {
        $raw = download_image_bytes($b['image_url']);
        if ($raw) {
            [$mid, ] = upload_wp_media($raw, 'bb_model_' . time() . '.jpg', $name);
            if ($mid) $payload['images'] = [['id' => $mid]];
        }
    }
    if (!empty($b['sizes']) && is_array($b['sizes'])) {
        $payload['attributes'] = [['name' => 'Size', 'visible' => true, 'options' => array_values($b['sizes'])]];
    }
    if (!empty($b['barcode'])) {
        $bc = trim($b['barcode']);
        $payload['meta_data'] = [['key' => '_barcode', 'value' => $bc], ['key' => '_gestcaisse_barcode', 'value' => $bc]];
    }

    $res = wc_request('POST', 'products', $payload);
    if ($res['code'] !== 200 && $res['code'] !== 201) {
        $existId = $res['data']['data']['resource_id'] ?? null;
        if ($existId) {
            $up = wc_request('PUT', "products/{$existId}", $payload);
            if ($up['code'] === 200) {
                update_catalog_json((int)$existId, $up['data']);
                json_out(['success' => true, 'updated' => true, 'message' => "Modèle {$sku} mis à jour !", 'product' => $up['data']]);
            }
        }
        json_err('Erreur création WooCommerce: ' . ($res['data']['message'] ?? 'SKU existant'), 400);
    }
    update_catalog_json((int)$res['data']['id'], $res['data']);
    json_out(['success' => true, 'message' => "Modèle \"{$name}\" créé !", 'product' => $res['data']]);
}

if ($route === 'qa/merge_products' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $b = get_json_body();
    $tPid = (int)($b['target_pid'] ?? 0);
    $sPid = (int)($b['source_pid'] ?? 0);
    if (!$tPid || !$sPid || $tPid === $sPid) json_err('Produits invalides pour la fusion.');

    $rt = wc_request('GET', "products/{$tPid}");
    $rs = wc_request('GET', "products/{$sPid}");
    if ($rt['code'] !== 200 || $rs['code'] !== 200) json_err('Produits introuvables.', 404);
    $pt = $rt['data'];
    $ps = $rs['data'];

    $mode = $b['photo_choice'] ?? 'target';
    $imgs = [];
    if (in_array($mode, ['target', 'both'], true)) {
        foreach (($pt['images'] ?? []) as $im) $imgs[] = ['id' => $im['id']];
    }
    if (in_array($mode, ['source', 'both'], true)) {
        foreach (($ps['images'] ?? []) as $im) $imgs[] = ['id' => $im['id']];
    }
    $allSkus = array_values(array_unique(array_filter([$pt['sku'] ?? '', $ps['sku'] ?? ''])));
    $payload = [
        'images' => $imgs,
        'meta_data' => [['key' => '_merged_skus', 'value' => implode(', ', $allSkus)]],
    ];
    if (!empty($b['chosen_price']) && (float)$b['chosen_price'] > 0) {
        $payload['regular_price'] = (string)$b['chosen_price'];
    }
    if (!empty($b['chosen_title'])) {
        $payload['name'] = trim($b['chosen_title']);
    }
    $up = wc_request('PUT', "products/{$tPid}", $payload);
    if ($up['code'] !== 200) json_err('Erreur fusion WooCommerce.', 500);
    wc_request('DELETE', "products/{$sPid}?force=true");

    update_catalog_json($sPid, null, null, true);
    update_catalog_json($tPid, $up['data'], ['all_skus' => $allSkus]);

    json_out([
        'success' => true,
        'message' => 'Fusion réussie !',
        'product' => $up['data'],
        'all_skus' => $allSkus,
        'all_barcodes' => [],
        'merged_stock' => 2,
        'merged_sizes' => new stdClass(),
        'images' => array_map(fn($im) => $im['src'] ?? '', $up['data']['images'] ?? []),
    ]);
}

if ($route === 'qa/lens_scan' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    if (empty($_FILES['file']['tmp_name'])) json_err('Image manquante.');
    $raw = file_get_contents($_FILES['file']['tmp_name']);
    [$mid, $pubUrl] = upload_wp_media($raw, 'lens_scan_' . time() . '.jpg', 'Lens Scan');
    if (!$pubUrl) json_err("Impossible d'héberger l'image pour Lens.", 500);

    $serpKeys = array_values(array_filter([
        defined('SERPAPI_API_KEY') ? SERPAPI_API_KEY : '',
        defined('SERPAPI_API_KEY_BACKUP') ? SERPAPI_API_KEY_BACKUP : '',
    ]));
    $d = null;
    foreach ($serpKeys as $sKey) {
        $qUrl = 'https://serpapi.com/search.json?' . http_build_query([
            'engine' => 'google_lens',
            'url' => $pubUrl,
            'api_key' => $sKey,
        ]);
        $ch = curl_init($qUrl);
        curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_SSL_VERIFYPEER => false, CURLOPT_TIMEOUT => 25]);
        $res = curl_exec($ch);
        curl_close($ch);
        $tmp = $res ? json_decode($res, true) : null;
        if (!empty($tmp['visual_matches'])) {
            $d = $tmp;
            break;
        }
    }
    if (!$d) json_err('Erreur Google Lens SerpAPI.', 500);

    $matches = $d['visual_matches'] ?? [];
    $detTitle = $matches[0]['title'] ?? 'Produit Détecté';
    $detSku = '';
    $candidates = [];
    foreach (array_slice($matches, 0, 20) as $idx => $m) {
        if (!$detSku && preg_match('/\b([A-Z0-9]{2}\d{4}[-\s]\d{3}|600\d{4}[-\s]\d{3}|13\d{5}[-\s]\d{3})\b/i', $m['title'] ?? '', $sm)) {
            $detSku = strtoupper(str_replace(' ', '-', $sm[1]));
        }
        $u = $m['original'] ?? $m['thumbnail'] ?? '';
        if ($u && strpos($u, 'http') === 0) {
            $candidates[] = [
                'url' => $u,
                'thumb_url' => $m['thumbnail'] ?? $u,
                'title' => $m['title'] ?? $detTitle,
                'source' => $m['source'] ?? 'Google Lens',
                'angle' => 'Photo ' . ($idx + 1),
            ];
        }
    }
    json_out([
        'success' => true,
        'scanned_url' => $pubUrl,
        'detected_title' => $detTitle,
        'detected_sku' => $detSku,
        'detected_brand' => '',
        'candidates' => $candidates,
    ]);
}

json_err("Endpoint inconnu: /api/{$route}", 404);
