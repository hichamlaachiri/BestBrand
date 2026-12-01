import sys
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import requests, backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
url = f"{cfg.WEB_API_URL}/products"

TITLE_FIXES = {
    2909: "Under Armour Men's Storm Insulated Puffer Jacket | 167405",
    2908: "New Balance Athletics Winter Puffer Jacket Red Combo | NBMJ562-SRC",
    2906: "Under Armour Men's Armour Down Hooded Puffer Jacket | 1378503-044",
    2896: "Under Armour Men's ColdGear Reactor Insulated Jacket Grey | 1321438-015",
    2874: "New Balance Athletics Winter Puffer Jacket Nightwatch Green | NBMJ562-NW",
    2928: "Antony Morato Luxury Technical Bomber Jacket | MC20196",
    2918: "Antony Morato Hooded Puffer Down Jacket | MC68295",
    2914: "Nike Sportswear Storm-FIT Windrunner Down Parka | HF6825-451",
    2924: "Nike Club Winter Reversible Insulated Jacket | DX1264-247"
}

for pid, title in TITLE_FIXES.items():
    res = requests.put(f"{url}/{pid}", auth=auth, verify=False, json={'name': title})
    print(f"Updated title for {pid}: {res.ok}")
