import os
import re
import json
import base64
import requests
from pathlib import Path
from backend.config import GEMINI_API_KEY, IMAGES_DIR, log

import time

FALLBACK_MODELS = ["gemini-2.5-flash", "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash-lite"]

def _call_gemini(parts: list) -> str | None:
    """
    Helper to invoke Gemini API with safety checks, automatic fallback across models,
    and exponential backoff on HTTP 429/503.
    """
    if not GEMINI_API_KEY:
        return None

    payload = {
        "contents": [{
            "parts": parts
        }]
    }

    for model in FALLBACK_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        for attempt in range(2):
            try:
                res = requests.post(url, json=payload, timeout=20)
                if res.status_code == 200:
                    data = res.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        content_parts = candidates[0].get("content", {}).get("parts", [])
                        if content_parts:
                            return content_parts[0].get("text", "").strip()
                elif res.status_code in (429, 503):
                    # Rate limit or high demand on this model - backoff brief moment
                    time.sleep(2)
                    continue
                else:
                    break
            except Exception:
                pass

    return None

def is_valid_fashion_image(image_path: str, expected_type: str = "apparel") -> bool:
    """
    Uses Gemini Vision to inspect an image:
    1. Checks if it's fashion/clothing/shoes.
    2. CROSS-CATEGORY CHECK: If expected_type is 'apparel' (jacket, pants, hoodie, etc.),
       rejects SHOES/SNEAKERS to prevent mixing shoes with clothing!
    """
    if not GEMINI_API_KEY or not Path(image_path).exists():
        return True

    try:
        img_bytes = Path(image_path).read_bytes()
        if len(img_bytes) > 4 * 1024 * 1024:
            return True

        b64 = base64.b64encode(img_bytes).decode("utf-8")
        
        if expected_type in ("cap", "headwear", "tarboch"):
            prompt = (
                "You are an expert fashion QC inspector for an athletic boutique catalog.\n"
                "This product is strictly a CAP / HAT / CASQUETTE / BEANIE / HEADWEAR.\n"
                "Examine this image carefully:\n"
                "- If this image is a BACKPACK, BAG, SACK, SNEAKER, SHOE, PANTS, T-SHIRT, HOODIE, JACKET, or irrelevant object: reply strictly 'NO'.\n"
                "- If this image clearly shows a baseball cap, hat, visor, or beanie (on a model's head or product studio shot): reply strictly 'YES'."
            )
        elif expected_type == "accessory":
            prompt = (
                "You are an expert fashion QC inspector for a luxury boutique catalog.\n"
                "This product is a FASHION ACCESSORY (cap, hat, beanie, bag, backpack, or socks).\n"
                "Examine this image carefully: Is this a clean photo of a cap, hat, bag, or fashion accessory? Reply strictly 'YES' or 'NO'."
            )
        elif expected_type == "pants":
            prompt = (
                "You are an expert fashion QC inspector for a luxury sportswear catalog.\n"
                "This product is strictly PANTS / JOGGERS / TROUSERS (bottoms sold separately without jacket).\n"
                "Examine this image carefully:\n"
                "- If this image prominently features the UPPER BODY wearing a hoodie, jacket, or jacket zipper (full body or top torso where the jacket dominates): reply strictly 'NO'. The customer is buying pants, so they must see the pants!\n"
                "- If this image is footwear/sneakers only or an irrelevant object: reply strictly 'NO'.\n"
                "- If this image clearly shows the pants/joggers (waist down, legs, back of legs, pocket detail, or pants flat-lay): reply strictly 'YES'."
            )
        elif expected_type == "apparel":
            prompt = (
                "You are an expert fashion QC inspector for a luxury boutique catalog.\n"
                "This product is CLOTHING/APPAREL (jacket, vest, hoodie, sweat, tracksuit, or pants).\n"
                "Examine this image carefully:\n"
                "- If this image is a shoe, sneaker, boot, or footwear: reply strictly 'NO' (shoes must NEVER be shown for clothing).\n"
                "- If this image is an irrelevant object (car part, mechanical filter, box, paper): reply strictly 'NO'.\n"
                "- If this image is clothing/apparel on a model, hanger, or clean background: reply strictly 'YES'."
            )
        else:
            prompt = (
                "You are an expert fashion QC inspector for a sneaker boutique catalog.\n"
                "This product is FOOTWEAR / SNEAKERS.\n"
                "Examine this image carefully: Is this a clean photo of shoes, sneakers, or footwear? Reply strictly 'YES' or 'NO'."
            )

        parts = [
            {"text": prompt},
            {
                "inline_data": {
                    "mime_type": "image/jpeg",
                    "data": b64
                }
            }
        ]

        verdict = _call_gemini(parts)
        if verdict:
            is_valid = "yes" in verdict.lower()
            if not is_valid:
                log(f"  🛡️ Gemini Vision rejected image ({expected_type} check): {Path(image_path).name} (verdict: {verdict})")
            return is_valid
    except Exception as e:
        log(f"  ⚠️ Vision inspection error: {e}")

    return True

def filter_apparel_images(image_paths: list[str], expected_type: str = "apparel") -> list[str]:
    """Filters a list of downloaded candidate images, keeping only verified fashion images for expected_type."""
    verified = []
    for p in image_paths:
        if is_valid_fashion_image(p, expected_type=expected_type):
            verified.append(p)
    return verified

NON_CLOTHING_KEYWORDS = [
    "diaper", "huggies", "pampers", "water pump", "spindle", "cereal", "crisp",
    "pump", "filter", "assembly", "replaces", "oil", "engine", "topps",
    "lawn", "mower", "carburetor", "brake", "motor", "bracket", "gasket",
    "baby wipes", "snugglers", "vomaparts", "cylinder", "magazine", "gun", "ammo", "realtor", "ridge", "loop"
]

def clean_commercial_title(title: str, sku: str = "") -> str:
    """Removes store snippets, redundant SKU brackets, and junk from title."""
    t = title.strip()
    t = re.sub(r'^(Amazon\.com\s*:\s*|Buy\s+|Shop\s+|Order\s+)', '', t, flags=re.IGNORECASE)
    t = re.sub(r'(@|\||\-)\s*(Nike|Adidas|Puma|Amazon|eBay|StockX|FOOTY\.COM|Skroutz\.mt|Top4Running|ASICS Outlet PT|VomaParts).*$', '', t, flags=re.IGNORECASE).strip()
    t = re.sub(r'\s*\([A-Z0-9_\-\s\.]+\)$', '', t).strip()
    t = re.sub(r'\s*(Men[\'’]?s\s+Size\s*(\d+(\.\d+)?)?|Size\s+\d+(\.\d+)?)\s*$', '', t, flags=re.IGNORECASE).strip()
    t = re.sub(r'\s+Auth\s*$', '', t, flags=re.IGNORECASE).strip()
    return t or sku

def enrich_product_with_ai(sku: str, candidate_title: str = "", barcode: str = "") -> dict:
    """
    Uses Gemini AI to generate:
    - Official commercial product name WITHOUT the SKU in parentheses
    - Brand (Nike, Adidas, Under Armour, etc.)
    - Exact category (Hoodies, Sneakers, T-Shirts, Sportswear, Pants)
    - If non-clothing (diapers, car parts, mechanical items): sets category 'To check' and is_clothing=False
    - Short luxury marketing description
    Caches result in Images/<SKU>/ai_meta.json.
    """
    from backend.scraper import clean_sku as parse_clean_sku, detect_brand
    clean_sku_val = parse_clean_sku(sku)
    brand = detect_brand(sku, candidate_title)
    parent_safe = "".join(c if c.isalnum() else "_" for c in clean_sku_val)
    cache_file = IMAGES_DIR / parent_safe / "ai_meta.json"

    # Fast check for non-clothing keywords
    candidate_lower = (candidate_title or "").lower()
    is_obvious_non_clothing = any(k in candidate_lower for k in NON_CLOTHING_KEYWORDS)
    if is_obvious_non_clothing:
        return {
            "is_clothing": False,
            "title": clean_commercial_title(candidate_title or sku, sku),
            "brand": "Other",
            "category": "To check",
            "description": "Item flagged as non-clothing for review."
        }

    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached = json.load(f)
                t_cached = (cached.get("title") or "").lower()
                if "is_clothing" in cached and not any(bad in t_cached for bad in ["thinkpad", "plugger", "syndrome", "pegasus 35"]):
                    return cached
        except Exception:
            pass

    if not GEMINI_API_KEY:
        clean_t = clean_commercial_title(candidate_title or sku, sku)
        return {
            "is_clothing": True,
            "title": clean_t,
            "brand": brand or "Nike",
            "category": "Sportswear",
            "description": f"Authentic {brand or 'sportswear'} model {sku} synchronized directly with GestCaisse."
        }

    bc_text = f"UPC Barcode: {barcode}\n" if barcode else ""
    prompt = (
        f"You are an expert luxury sportswear catalog manager for a high-end streetwear boutique selling authentic Nike, Under Armour, Adidas, and designer sportswear.\n"
        f"Product SKU: {sku}\n"
        f"Search snippet title: {candidate_title}\n"
        f"Verified Brand: {brand}\n"
        f"{bc_text}\n"
        f"CRITICAL RULES:\n"
        f"- If Verified Brand is Under Armour or SKU contains 'P1': This product is 100% UNDER ARMOUR athletic apparel/sportswear. NEVER classify as a laptop, tool, or non-clothing!\n"
        f"- Provide a clean commercial product name WITHOUT the SKU code in parentheses (e.g. Under Armour Men's Unstoppable Woven Jacket).\n"
        f"- If it is NOT clothing (e.g. diapers, car parts, mechanical spindles, cereal, non-wearable): set 'is_clothing': false and category: 'To check'.\n"
        f"- If it IS clothing/apparel/shoes: set 'is_clothing': true.\n\n"
        f"Please provide the official commercial product information in strict JSON format:\n"
        f"{{\n"
        f'  "is_clothing": true,\n'
        f'  "title": "Clean commercial model name WITHOUT any SKU code in parentheses",\n'
        f'  "brand": "{brand or "Nike"}",\n'
        f'  "category": "One of: Hoodies, Sneakers, T-Shirts, Sportswear, Pants",\n'
        f'  "description": "2 crisp, compelling sentences describing the fit, premium fabric, and style."\n'
        f"}}\n"
        f"Respond with JSON only. No markdown formatting."
    )

    raw = _call_gemini([{"text": prompt}])
    if raw:
        try:
            clean_json = re.sub(r'^```json\s*', '', raw, flags=re.MULTILINE)
            clean_json = re.sub(r'^```\s*', '', clean_json, flags=re.MULTILINE).strip()
            data = json.loads(clean_json)

            data["title"] = clean_commercial_title(data.get("title", candidate_title or sku), sku)
            if not data.get("is_clothing") or data.get("category") == "To check":
                data["is_clothing"] = False
                data["category"] = "To check"

            # Cache to disk
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

            return data
        except Exception as e:
            log(f"  ⚠️ Error parsing Gemini JSON: {e}")

    from backend.scraper import detect_brand
    clean_t = clean_commercial_title(candidate_title or sku, sku)
    detected = detect_brand(sku, candidate_title)
    return {
        "is_clothing": True,
        "title": clean_t if clean_t and clean_t != sku else f"{detected} {clean_t or sku}",
        "brand": detected,
        "category": "Sportswear",
        "description": f"Authentic {detected} athletic apparel model {sku}."
    }
