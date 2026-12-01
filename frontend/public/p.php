<?php
$id = isset($_GET['id']) ? trim($_GET['id']) : '';
$title = 'BEST BRAND | Official Store';
$desc = 'Premium Sportswear & Sneakers - Cash on Delivery across Morocco';
$img = 'https://bestbrand007.com/logo.jpg';

if ($id !== '' && file_exists(__DIR__ . '/catalog.json')) {
    $raw = file_get_contents(__DIR__ . '/catalog.json');
    $data = json_decode($raw, true);
    if (isset($data['products']) && is_array($data['products'])) {
        foreach ($data['products'] as $p) {
            if ((string)($p['id'] ?? '') === $id) {
                $pName = $p['name'] ?? 'Product';
                $pPrice = $p['price'] ?? '';
                $pSku = $p['sku'] ?? '';
                $title = $pName . ($pPrice ? " - {$pPrice} MAD" : '');
                $desc = "BEST BRAND" . ($pSku ? " | Ref: {$pSku}" : '') . " | Cash on Delivery";
                if (!empty($p['images'][0])) {
                    $img = $p['images'][0];
                }
                break;
            }
        }
    }
}

$ua = $_SERVER['HTTP_USER_AGENT'] ?? '';
$isBot = preg_match('/WhatsApp|facebookexternalhit|Facebot|Twitterbot|TelegramBot|LinkedInBot|Slackbot|Discordbot/i', $ua);

if (!$isBot) {
    $target = 'https://bestbrand007.com/' . ($id !== '' ? '?p=' . urlencode($id) : '');
    header('Location: ' . $target, true, 302);
    exit;
}

header('Content-Type: text/html; charset=UTF-8');
?>
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title><?php echo htmlspecialchars($title, ENT_QUOTES, 'UTF-8'); ?></title>
  <meta property="og:type" content="product" />
  <meta property="og:site_name" content="BEST BRAND" />
  <meta property="og:title" content="<?php echo htmlspecialchars($title, ENT_QUOTES, 'UTF-8'); ?>" />
  <meta property="og:description" content="<?php echo htmlspecialchars($desc, ENT_QUOTES, 'UTF-8'); ?>" />
  <meta property="og:image" content="<?php echo htmlspecialchars($img, ENT_QUOTES, 'UTF-8'); ?>" />
  <meta property="og:image:secure_url" content="<?php echo htmlspecialchars($img, ENT_QUOTES, 'UTF-8'); ?>" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="1200" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="<?php echo htmlspecialchars($title, ENT_QUOTES, 'UTF-8'); ?>" />
  <meta name="twitter:image" content="<?php echo htmlspecialchars($img, ENT_QUOTES, 'UTF-8'); ?>" />
</head>
<body>
  <h1><?php echo htmlspecialchars($title, ENT_QUOTES, 'UTF-8'); ?></h1>
  <img src="<?php echo htmlspecialchars($img, ENT_QUOTES, 'UTF-8'); ?>" alt="" />
</body>
</html>
