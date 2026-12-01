import os
import subprocess
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, '.env'), override=True)

wc_url = os.getenv('WEB_API_URL', '').strip()
wp_media = wc_url.replace('/wc/v3', '/wp/v2/media')

php_sec = (
    "<?php\n"
    f"define('WC_URL', {repr(wc_url)});\n"
    f"define('WP_MEDIA_URL', {repr(wp_media)});\n"
    f"define('WP_USER', {repr(os.getenv('WP_USER', '').strip())});\n"
    f"define('WP_APP_PASSWORD', {repr(os.getenv('WP_APP_PASSWORD', '').strip())});\n"
    f"define('GEMINI_API_KEY', {repr(os.getenv('GEMINI_API_KEY', '').strip())});\n"
    f"define('REMOVE_BG_API_KEY', {repr(os.getenv('REMOVE_BG_API_KEY', '').strip())});\n"
    f"define('SERPAPI_API_KEY', {repr(os.getenv('SERPAPI_API_KEY', '').strip())});\n"
    f"define('SERPAPI_API_KEY_BACKUP', {repr(os.getenv('SERPAPI_API_KEY_BACKUP', '').strip())});\n"
    f"define('SERPER_API_KEY', {repr(os.getenv('SERPER_API_KEY', '').strip())});\n"
)

tmp_sec = os.path.join(os.environ['TEMP'], 'bb_secrets.php')
with open(tmp_sec, 'w', encoding='utf-8') as f:
    f.write(php_sec)

ssh_key = r'C:\Users\Dell\.ssh\id_ed25519_bestbrand'
ssh_opts = f'-i "{ssh_key}" -o StrictHostKeyChecking=no -o BatchMode=yes'
subprocess.run(
    f'scp {ssh_opts} -P 65002 "{tmp_sec}" u435659136@147.93.93.160:~/domains/bestbrand007.com/.bestbrand_secrets.php',
    shell=True,
    check=True,
)
subprocess.run(
    f'ssh {ssh_opts} -p 65002 u435659136@147.93.93.160 "chmod 600 ~/domains/bestbrand007.com/.bestbrand_secrets.php && php -l ~/domains/bestbrand007.com/public_html/api.php"',
    shell=True,
    check=True,
)
os.remove(tmp_sec)
print("SECRETS UPLOADED & api.php SYNTAX VERIFIED!")
