import sys
import os
import re
import json
import time
import requests
from io import BytesIO
from PIL import Image
from backend.config import IMAGES_DIR, SERPAPI_API_KEY, SERPER_API_KEY, log

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# Regex to extract clothing sizes, boys/youth sizes (XLB, XLBY, LBY, YL, etc.), or shoe sizes from the end of SKU
SIZE_REGEX = re.compile(
    r'[\s\.\-]+('
    r'(?:XS|S|M|L|XL|XXL)BY?|(?:Y(?:XS|S|M|L|XL))(?:\s+KIDS)?|'
    r'[X2-5]*[SML]|TU|ONE\s*SIZE|'
    r'[0-9]{1,2}(?:[\.,][0-9]{1,2})?(?:\s*[0-9]/[0-9])?'
    r')[\.\s]*$',
    re.IGNORECASE
)

BOYS_SIZE_MAP = {
    "XSB": "XS Boys", "XSBY": "XS Boys", "YXS": "XS Boys",
    "SB": "S Boys",   "SBY": "S Boys",   "YS": "S Boys",
    "MB": "M Boys",   "MBY": "M Boys",   "YM": "M Boys",
    "LB": "L Boys",   "LBY": "L Boys",   "YL": "L Boys",
    "XLB": "XL Boys", "XLBY": "XL Boys", "YXL": "XL Boys",
    "XXLB": "XXL Boys", "XXLBY": "XXL Boys",
}

def parse_sku_and_size(raw_sku: str) -> tuple[str, str]:
    cleaned = raw_sku.strip()
    if re.search(r'P\d+-\d+$', cleaned, re.IGNORECASE):
        return cleaned, ""
    match = SIZE_REGEX.search(cleaned)
    if match:
        raw_sz = match.group(1).strip().upper()
        sz_key = re.sub(r'\s+KIDS$', '', raw_sz).strip()
        size = BOYS_SIZE_MAP.get(sz_key, raw_sz)
        parent = cleaned[:match.start()].strip()
        parent = re.sub(r'[\s\.\-_]+$', '', parent)
        if len(parent) >= 4:
            return parent, size
    return cleaned, ""

def clean_sku(raw_sku: str) -> str:
    parent_sku, _ = parse_sku_and_size(raw_sku)
    return parent_sku

def detect_brand(sku: str, desig: str = "") -> str:
    s = sku.strip().upper()
    d = desig.upper()
    if "P1" in s or "-P1" in s or "P1-" in s:
        return "Under Armour"
    if any(k in d for k in ["LACOSTE", "CROCO"]): return "Lacoste"
    if any(k in d for k in ["UNDER ARMOUR", "UNDERARMOUR", "UA "]): return "Under Armour"
    if any(k in d for k in ["NEW BALANCE", "NEWBALANCE", "NB "]): return "New Balance"
    if s.startswith("NB"): return "New Balance"
    if any(k in d for k in ["ANTONY MORATO", "MORATO"]): return "Antony Morato"
    if any(k in d for k in ["ASICS"]): return "Asics"
    if any(k in d for k in ["PUMA"]): return "Puma"
    if any(k in d for k in ["ADIDAS"]): return "Adidas"
    if any(k in d for k in ["JORDAN"]): return "Jordan"
    if any(k in d for k in ["NIKE"]): return "Nike"

    # Prefix heuristics
    if re.match(r"^(WH|SH|DH|CH|PH|TH|GH|RK|HH|XH|BH|KH)[0-9]", s): return "Lacoste"
    if re.match(r"^(13[0-9]|302|600|601)[0-9]", s): return "Under Armour"
    if re.match(r"^(MT|MS|BB|MR|WS|WL|ML|WRPD|U9060|U1906|M1906|U574|SUF)[0-9A-Z]", s): return "New Balance"
    if re.match(r"^(MMFL|MMSL|MMFP|MMCO)[0-9]", s): return "Antony Morato"
    if s.startswith("KL") or "LAGERFELD" in d: return "Karl Lagerfeld"
    if s.startswith("CF") or "KORS" in d or "MICHAEL" in d: return "Michael Kors"
    if any(s.startswith(k) for k in ["K10", "K50", "J30", "J20"]) or "CALVIN" in d: return "Calvin Klein"
    if any(s.startswith(k) for k in ["504", "505"]) or "BOSS" in d: return "Hugo Boss"
    if s.startswith("710") or "POLO" in d or "LAUREN" in d: return "Ralph Lauren"
    if re.match(r"^(HK|IR|JD|IJ|IB|IN|IT|IP|IL|IW|IU|IS|IV|JE|JF|JG|JH|JI|JJ|JK|JL|JM|JN|JO|JP|JQ|JR|JS|JT|JU|JV|JW|JX|JY|JZ|GA|GB|GC|GD|GE|GF|GG|GH|GI|GJ|GK|GL|GM|GN|GO|GP|GQ|GR|GS|GT|GU|GV|GW|GX|GY|GZ)[0-9]{4}", s): return "Adidas"
    if re.match(r"^(3HM)[0-9]", s): return "Adidas"
    if re.match(r"^(2031|1011|1201|1012|1203)[A-Z0-9]", s): return "Asics"
    if re.match(r"^(CW|HM|IH|HV|FD|FB|FN|FQ|FJ|FZ|DX|DQ|DD|DC|DA|CZ|CU|CT|CD|BV|BQ|BA|HF|CN|DM|DR|DJ|DH|DV|DZ|CU)[0-9]{4}", s): return "Nike"
    return ""

def detect_family_keywords(sku: str, desig: str = "", sizes: list = None) -> str:
    text = f"{sku} {desig}".upper()
    if any(k in text for k in ["CHANCLA", "SLIDE", "CLAQUETTE", "SANDAL", "MULE"]):
        return "slide sandal"
    if any(k in text for k in ["SAK", "SAC", "BAG", "DUFFLE", "BACKPACK", "BANANE", "MALETA"]):
        return "sac bag duffle"
    if any(k in text for k in ["CHANDAL", "SURVET", "COMPLI", "COMPLET", "ENSEMBLE", "TRACKSUIT", "ONSMBL"]):
        return "chandal survetement ensemble tracksuit"
    if any(k in text for k in ["SHORT", "BERMUDA", "CHORT"]):
        return "short"
    if any(k in text for k in ["POLO"]):
        return "polo"
    if any(k in text for k in ["VESTE", "JACKET", "VEST", "GILET", "JELY", "KASSADORA", "WINDRUNNER", "DOWN"]):
        return "veste gilet jacket"
    if any(k in text for k in ["HOODIE", "FLEECE", "SWEAT", "CREW", "PULL", "CAPUCHE"]):
        return "hoodie sweat"
    if any(k in text for k in ["T-SHIRT", "TEE", "TOP", "TSHRT"]):
        return "t-shirt"
    if any(k in text for k in ["PANT", "PANTALON", "JOGGING", "JOGGER", "TIGHT", "LEGGING"]):
        return "pantalon jogging"
    if any(k in text for k in ["CASQUETTE", "CAP", "BONNET", "TARBOCH", "HAT"]):
        return "casquette cap"
    if any(k in text for k in ["CHAUSSETTES", "SOCKS", "T9ACHAR"]):
        return "chaussettes socks"
    
    if sizes and any(re.match(r"^(3[6-9]|4[0-8])(\.5|\,5)?$", str(s).strip()) for s in sizes):
        return "sneakers shoes"
    
    return ""

def is_valid_ean_barcode(b: str) -> bool:
    s = str(b).strip()
    if s.startswith("999") or s.startswith("200") or s.startswith("111") or s.startswith("000"):
        return False
    if len(s) in (12, 13) and s.isdigit():
        return True
    return False

def search_serpapi_images(query: str, max_results: int = 15) -> list:
    api_key = SERPAPI_API_KEY
    if not api_key:
        return []
    params = {
        "engine": "google_images",
        "q": query,
        "api_key": api_key,
        "num": max_results,
        "gl": "us",
        "hl": "en"
    }
    for attempt in range(1, 3):
        try:
            res = requests.get("https://serpapi.com/search.json", params=params, timeout=35)
            if not res.ok:
                log(f"  [!] SerpApi HTTP {res.status_code} (attempt {attempt}/2)")
                if attempt < 2:
                    time.sleep(2)
                    continue
                return []
            data = res.json()
            results = []
            for item in data.get("images_results", []):
                orig = item.get("original")
                thumb = item.get("thumbnail")
                title = item.get("title", "")
                source = item.get("source", "")
                if orig and any(bad in orig.lower() for bad in ["poshmark.", "mercari.", "aliexpress.", "temu.", "vinted.", "depop."]):
                    orig = None
                if orig or thumb:
                    results.append({
                        "original": orig,
                        "thumbnail": thumb,
                        "title": title,
                        "source": source
                    })
            if results:
                return results
            # If no results, wait and retry once
            if attempt < 2:
                time.sleep(1)
        except Exception as e:
            log(f"  [!] SerpApi exception on '{query}' (attempt {attempt}/2): {e}")
            if attempt < 2:
                time.sleep(2)
    return []

def format_studio_canvas(img_bytes: bytes):
    try:
        img = Image.open(BytesIO(img_bytes)).convert("RGBA")
        w, h = img.size
        if w == 0 or h == 0:
            return None
        bg = Image.new("RGBA", (1200, 1200), (255, 255, 255, 255))
        scale = min(1050 / w, 1050 / h)
        new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
        img_resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        offset_x = (1200 - new_w) // 2
        offset_y = (1200 - new_h) // 2
        bg.paste(img_resized, (offset_x, offset_y), img_resized if img_resized.mode == 'RGBA' else None)
        out = BytesIO()
        bg.convert("RGB").save(out, format="JPEG", quality=92, optimize=True)
        return out.getvalue()
    except Exception as e:
        return None

def fetch_product_images(reference: str, max_images: int = 3, desig: str = "", sizes: list = None, barcode: str = "") -> dict:
    cleaned_query, extracted_size = parse_sku_and_size(reference)
    brand = detect_brand(cleaned_query, desig)
    family_kws = detect_family_keywords(cleaned_query, desig, sizes)

    log(f"Searching images for '{reference}' -> Brand: {brand} | Family: {family_kws}...")

    parent_safe = "".join(c if c.isalnum() else "_" for c in cleaned_query.strip())
    raw_safe = "".join(c if c.isalnum() else "_" for c in reference.strip())

    target_folder = IMAGES_DIR / parent_safe
    legacy_folder = IMAGES_DIR / raw_safe
    if not target_folder.exists() and legacy_folder.exists() and list(legacy_folder.glob("*.jpg")):
        target_folder = legacy_folder

    target_folder.mkdir(parents=True, exist_ok=True)

    existing_images = [str(p) for p in target_folder.glob("*.jpg") if p.is_file() and p.stat().st_size > 2000]
    if len(existing_images) >= max_images:
        log(f"  Found {len(existing_images)} existing images in '{target_folder}'.")
        return {"folder": str(target_folder), "images": existing_images[:max_images], "sku": reference, "parent_sku": cleaned_query}

    queries = []
    
    # Clean AVY variants and known GestCaisse typos
    norm_q = cleaned_query
    if "AVY" in norm_q.upper():
        norm_q = re.sub(r'\bAVY\b', '', norm_q, flags=re.IGNORECASE).strip()
        norm_q = re.sub(r'\s+', ' ', norm_q)

    # Typo correction helpers for common caisse double digits / prefixes
    typo_q = norm_q
    if typo_q.startswith("13776800"):
        typo_q = typo_q.replace("13776800", "1376800")
    elif typo_q.startswith("13988017"):
        typo_q = typo_q.replace("13988017", "1388017")
    elif typo_q.startswith("138823 ") or typo_q == "138823":
        typo_q = typo_q.replace("138823", "1388230")
    elif typo_q == "IH4303-0113":
        typo_q = "IH4303-011"
        
    candidate_skus = [cleaned_query]
    if norm_q != cleaned_query:
        candidate_skus.append(norm_q)
    if typo_q not in candidate_skus:
        candidate_skus.append(typo_q)

    for c_sku in candidate_skus:
        # Standard format
        if brand and not c_sku.upper().startswith(brand.upper()):
            q_b = f"{brand} {c_sku}"
            if q_b not in queries:
                queries.append(q_b)
        if c_sku not in queries:
            queries.append(c_sku)
        # Hyphenated format if space separated (e.g. 1376800 348 -> 1376800-348)
        if " " in c_sku:
            hyphen_sku = c_sku.replace(" ", "-")
            if brand and f"{brand} {hyphen_sku}" not in queries:
                queries.append(f"{brand} {hyphen_sku}")
            if hyphen_sku not in queries:
                queries.append(hyphen_sku)

    if family_kws and queries:
        queries.append(f"{queries[0]} {family_kws}")

    if is_valid_ean_barcode(barcode):
        queries.insert(0, f"{brand} {barcode}".strip())

    downloaded_paths = list(existing_images)
    img_idx = len(downloaded_paths) + 1
    meta_title = ""

    for q in queries:
        if len(downloaded_paths) >= max_images:
            break
        log(f"  Querying SerpApi Google Images: '{q}'...")
        items = search_serpapi_images(q, max_results=12)
        if not items:
            continue
            
        for it in items:
            if len(downloaded_paths) >= max_images:
                break
            url = it.get("original")
            thumb = it.get("thumbnail")
            cand_title = it.get("title", "")
            
            if not meta_title and cand_title:
                meta_title = cand_title
                
            img_bytes = None
            if url:
                try:
                    r_im = requests.get(url, headers=HEADERS, timeout=10)
                    if r_im.ok and len(r_im.content) > 3000:
                        img_bytes = r_im.content
                except Exception:
                    pass
            if not img_bytes and thumb:
                try:
                    r_thumb = requests.get(thumb, headers=HEADERS, timeout=8)
                    if r_thumb.ok and len(r_thumb.content) > 1000:
                        img_bytes = r_thumb.content
                except Exception:
                    pass
                    
            if img_bytes:
                formatted = format_studio_canvas(img_bytes)
                if formatted:
                    target_path = target_folder / f"{parent_safe}_{img_idx}.jpg"
                    with open(target_path, "wb") as f:
                        f.write(formatted)
                    log(f"  Image #{img_idx} formatted & saved: {target_path.name}")
                    downloaded_paths.append(str(target_path))
                    img_idx += 1

    if meta_title:
        try:
            with open(target_folder / "meta.json", "w", encoding="utf-8") as f:
                json.dump({"title": meta_title, "sku": cleaned_query}, f, indent=2)
        except Exception:
            pass

    return {
        "folder": str(target_folder),
        "images": downloaded_paths,
        "sku": reference,
        "parent_sku": cleaned_query
    }

def fetch_product_image(reference: str):
    res = fetch_product_images(reference, max_images=3)
    if res["images"]:
        return res["images"][0]
    return None

def get_product_commercial_title(sku: str, barcode: str = "") -> str:
    cleaned_query, _ = parse_sku_and_size(sku)
    brand = detect_brand(cleaned_query)
    parent_safe = "".join(c if c.isalnum() else "_" for c in cleaned_query.strip())
    raw_safe = "".join(c if c.isalnum() else "_" for c in sku.strip())

    for folder_name in (parent_safe, raw_safe):
        meta_file = IMAGES_DIR / folder_name / "meta.json"
        if meta_file.exists():
            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    t_cached = data.get("title", "")
                    if t_cached and not any(bad in t_cached.lower() for bad in ["camper", "pelotas", "thinkpad", "plugger"]):
                        clean_t = re.sub(r'\s*[-|–]\s*(Amazon|eBay|JD Sports|Foot Locker|Zalando|ASOS|KICKS CREW|GOAT).*$', '', t_cached, flags=re.I).strip()
                        return f"{clean_t} | {sku}" if sku not in clean_t else clean_t
            except Exception:
                pass

    query = f"{brand} {cleaned_query}".strip() if brand else cleaned_query
    items = search_serpapi_images(query, max_results=5)
    for it in items:
        t = it.get("title", "")
        if t:
            clean_t = re.sub(r'\s*[-|–]\s*(Amazon|eBay|JD Sports|Foot Locker|Zalando|ASOS|KICKS CREW|GOAT|StockX).*$', '', t, flags=re.I).strip()
            if len(clean_t) > 6 and not any(bad in clean_t.lower() for bad in ["sock", "hoodie", "camper"]):
                return f"{clean_t} | {sku}" if sku not in clean_t else clean_t

    return f"{brand} {sku} Sportswear".strip()
