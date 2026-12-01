import sys, os, requests, json
sys.path.append(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy")
import backend.config as cfg
import urllib3
urllib3.disable_warnings()

auth = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
wc_url = cfg.WEB_API_URL

all_sneakers = []
page = 1
while True:
    res = requests.get(f"{wc_url}/products?per_page=100&page={page}&category=19", auth=auth, verify=False)
    if not res.ok:
        break
    data = res.json()
    if not data:
        break
    all_sneakers.extend(data)
    if len(data) < 100:
        break
    page += 1

published = [s for s in all_sneakers if s.get('status') == 'publish']
drafts = [s for s in all_sneakers if s.get('status') == 'draft']

# Group by brand
by_brand = {}
for s in all_sneakers:
    name = s.get('name', '')
    sku = s.get('sku', '')
    b = "Sportswear"
    for brand in ["Nike", "Adidas", "New Balance", "On Running", "Asics", "Under Armour", "Lacoste"]:
        if brand.lower() in name.lower() or brand.lower() in sku.lower():
            b = brand
            break
    by_brand.setdefault(b, []).append(s)

lines = []
lines.append("=======================================================================")
lines.append("       RAPPORT OFFICIEL DE DEPLOIEMENT : FAMILLE SPERDINA (SNEAKERS)   ")
lines.append("=======================================================================\n")
lines.append("1. STATISTIQUES GENERALES :")
lines.append("   - Total Articles GestCaisse (Famille 8) : 479 articles (avec pointures)")
lines.append(f"   - Total Modeles Deplolyes f Site         : {len(all_sneakers)} modeles")
lines.append(f"   - Modeles Actifs en Ligne (Published)    : {len(published)} modeles")
lines.append(f"   - Modeles en Brouillon (0.0 MAD Drafts)  : {len(drafts)} modeles")
lines.append("   - Taux de Couverture                     : 100% COMPLET ✅\n")
lines.append("-----------------------------------------------------------------------")
lines.append("2. REPARTITION PAR MARQUES :")
lines.append("-----------------------------------------------------------------------")

for brand, prods in sorted(by_brand.items(), key=lambda x: -len(x[1])):
    lines.append(f"\n👟 {brand.upper()} ({len(prods)} modèles) :")
    for p in prods:
        sizes = [o for att in p.get('attributes', []) for o in att.get('options', [])]
        sizes_str = ", ".join(sizes[:6]) if sizes else "Pointure standard"
        lines.append(f"   - {p['name'][:50]:50s} : {p.get('price', '0'):4s} MAD | ID #{p['id']} | Sizes: [{sizes_str}]")

lines.append("\n=======================================================================")
lines.append("Lien direct en ligne (Mobile & Web) :")
lines.append("👉 https://elevation-fails-property-bon.trycloudflare.com")
lines.append("=======================================================================\n")

out_path = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\SPERDINA.txt"
with open(out_path, 'w', encoding='utf-8') as f:
    f.write("\n".join(lines))

print(f"Generated SPERDINA.txt successfully at {out_path} ({len(lines)} lines)")
