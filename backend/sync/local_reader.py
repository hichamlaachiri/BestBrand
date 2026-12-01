import os
import re
import hashlib
from pathlib import Path
from backend.config import DATA_DIR, IMAGES_DIR, log
from backend.scraper import parse_sku_and_size

import struct

ARTICLE_FIC = DATA_DIR / "Article.FIC"
PRIX_FIC = DATA_DIR / "prix.FIC"

def parse_prices_from_db() -> dict[str, float]:
    """
    Parses prix.FIC and returns a dictionary of SKU -> Exact Retail Price (TTC in MAD).
    GestCaisse HyperFileSQL stores 64-bit micro-unit integers (val / 1e6)
    with fixed 360-byte record stride and the retail price located at rec[329:337].
    """
    if not PRIX_FIC.exists():
        return {}

    prices = {}
    try:
        with open(PRIX_FIC, "rb") as f:
            data = f.read()

        total_slots = len(data) // 360
        for i in range(total_slots):
            offset = 1 + i * 360
            if offset + 360 > len(data):
                break
            rec = data[offset:offset+360]
            sku_raw = rec[:35].decode('latin1', 'ignore').split('\x00')[0].strip()
            if len(sku_raw) < 3:
                continue

            clean_ref = re.sub(r'[\s;\.]+$', '', sku_raw).strip().upper()
            parent_sku, _ = parse_sku_and_size(clean_ref)

            if len(rec) >= 337:
                raw_int = struct.unpack('<q', rec[329:337])[0]
                price_ttc = raw_int / 1000000.0
                if 20.0 <= price_ttc <= 25000.0 and raw_int != 4294967296:
                    prices[clean_ref] = float(price_ttc)
                    if parent_sku not in prices or prices[parent_sku] == 0:
                        prices[parent_sku] = float(price_ttc)

    except Exception as e:
        log(f"⚠️ Error parsing prix.FIC: {e}")

    return prices

def get_local_catalog() -> list[dict]:
    """
    Reads Article.FIC and extracts all articles with their code, reference,
    barcode, size, parent SKU, local images, and prices.
    Returns: list of dicts.
    """
    if not ARTICLE_FIC.exists():
        log(f"⚠️ Database file not found: {ARTICLE_FIC}")
        return []

    prices = parse_prices_from_db()

    try:
        with open(ARTICLE_FIC, "rb") as f:
            data = f.read()

        matches = [m.start() for m in re.finditer(b'AR[0-9]{7}', data)]
        articles = []

        for idx in matches:
            # GestCaisse HyperFileSQL tombstone: 8-byte pointer before code is 0xFF when deleted
            if data[idx-8:idx] == b'\xff\xff\xff\xff\xff\xff\xff\xff':
                continue
            code_art = data[idx:idx+9].decode('latin1', 'ignore').strip()
            raw_desig = data[idx-85:idx-10].decode('latin1', 'ignore').split('\x00')[0].strip()
            raw_barcode = data[idx+51:idx+75].decode('latin1', 'ignore').split('\x00')[0].strip()

            if not raw_desig:
                continue

            parent_sku, size = parse_sku_and_size(raw_desig)
            parent_safe = "".join(c if c.isalnum() else "_" for c in parent_sku.strip())
            raw_safe = "".join(c if c.isalnum() else "_" for c in raw_desig.strip())

            # Check for local images in parent folder or raw folder
            img_dir = IMAGES_DIR / parent_safe
            if not img_dir.exists():
                img_dir = IMAGES_DIR / raw_safe

            local_images = []
            if img_dir.exists():
                local_images = [str(p) for p in sorted(img_dir.glob("*.jpg")) if p.stat().st_size > 2000]

            # Price lookup
            price = prices.get(raw_desig.upper(), prices.get(parent_sku.upper(), 0.0))

            # Exact Stock Quantity from Article.FIC (float32 at offset idx-20:idx-16)
            try:
                stock_qty = float(struct.unpack('<f', data[idx-20:idx-16])[0])
                if stock_qty != stock_qty or abs(stock_qty) > 100000:
                    stock_qty = 0.0
            except Exception:
                stock_qty = 0.0

            articles.append({
                "article_code": code_art,
                "reference": raw_desig,
                "parent_sku": parent_sku,
                "size": size,
                "barcode": raw_barcode if len(raw_barcode) >= 6 else "",
                "price": price,
                "images": local_images,
                "stock_qty": round(stock_qty, 2),
                "in_stock": stock_qty >= 1.0
            })

        return articles
    except Exception as e:
        log(f"❌ Error reading local catalog from Article.FIC: {e}")
        return []

class UnifiedCatalogDict(dict):
    """Dictionary that allows lookup by canonical SKU, raw alias SKU, or normalized SKU."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._norm_lookup = {}

    def register_norm(self, norm_key: str, model: dict, aliases: list[str] = None):
        self._norm_lookup[norm_key] = model
        if aliases:
            for a in aliases:
                n = re.sub(r'[^A-Z0-9]', '', str(a).upper())
                if n:
                    self._norm_lookup[n] = model

    def get(self, key, default=None):
        if not key:
            return default
        val = super().get(key)
        if val is not None:
            return val
        val = super().get(str(key).upper())
        if val is not None:
            return val
        norm = re.sub(r'[^A-Z0-9]', '', str(key).upper())
        if norm in self._norm_lookup:
            return self._norm_lookup[norm]
        return default

    def __getitem__(self, key):
        val = self.get(key)
        if val is None:
            raise KeyError(key)
        return val

def get_grouped_catalog() -> dict[str, dict]:
    """
    Groups individual articles into Parent Models with size variations.
    Normalizes parent SKUs so look-a-likes (with _, -, or spaces) are unified into 1 model.
    """
    articles = get_local_catalog()
    norm_groups = {}

    for item in articles:
        parent = item["parent_sku"].strip()
        norm_key = re.sub(r'[^A-Z0-9]', '', parent.upper())
        if not norm_key:
            norm_key = parent

        if norm_key not in norm_groups:
            norm_groups[norm_key] = {
                "parent_sku": parent,
                "all_skus": [parent],
                "title": parent,
                "barcode": item.get("barcode", ""),
                "images": item["images"],
                "price": item["price"],
                "variations": []
            }
        else:
            # If current parent has hyphen and canonical doesn't, prefer hyphen
            if "-" in parent and "-" not in norm_groups[norm_key]["parent_sku"]:
                norm_groups[norm_key]["parent_sku"] = parent
                norm_groups[norm_key]["title"] = parent
            if parent not in norm_groups[norm_key]["all_skus"]:
                norm_groups[norm_key]["all_skus"].append(parent)

        target = norm_groups[norm_key]

        if not target.get("barcode") and item.get("barcode"):
            target["barcode"] = item["barcode"]

        if not target["images"] and item["images"]:
            target["images"] = item["images"]

        if not target["price"] and item["price"]:
            target["price"] = item["price"]

        target["variations"].append({
            "article_code": item["article_code"],
            "sku": item["reference"],
            "size": item["size"],
            "barcode": item["barcode"],
            "price": item["price"],
            "stock_qty": item.get("stock_qty", 0.0),
            "parent_sku": parent
        })

    grouped = UnifiedCatalogDict()
    for norm_key, model in norm_groups.items():
        primary = model["parent_sku"]
        grouped[primary] = model
        grouped.register_norm(norm_key, model, model["all_skus"])

    return grouped

def compute_catalog_hash(catalog: list[dict]) -> str:
    """Computes MD5 hash of catalog items (including live stock_qty) to quickly detect data changes."""
    content = "|".join(f"{a['article_code']}:{a['reference']}:{a['price']}:{a['barcode']}:{a.get('stock_qty', 0.0)}" for a in catalog)
    return hashlib.md5(content.encode("utf-8")).hexdigest()
