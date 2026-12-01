import os, sys, time, re, json, datetime, html
from io import BytesIO
from typing import Optional, List
from fastapi import FastAPI, Request, Response, HTTPException, Query, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
import threading
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel
import requests
from PIL import Image, ImageFilter, ImageEnhance
import numpy as np
import cv2

try:
    import rembg
    try:
        REMBG_SESSION = rembg.new_session("isnet-general-use")
        print("Loaded HD rembg session: isnet-general-use")
    except Exception:
        REMBG_SESSION = rembg.new_session()
        print("Loaded fallback rembg session: u2net")
except Exception as _e:
    REMBG_SESSION = None
    print(f"rembg load note: {_e}")
import urllib3
urllib3.disable_warnings()

script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

from dotenv import load_dotenv
load_dotenv(os.path.join(script_dir, '.env'), override=True)

import backend.config as cfg

AUTH = (cfg.WP_USER, cfg.WP_APP_PASSWORD)
WC_URL = cfg.WEB_API_URL
WP_BASE = cfg.WEB_API_URL.replace('/wc/v3', '/wp/v2')
MEDIA_URL = f"{WP_BASE}/media"
SERPER_KEY = os.getenv('SERPER_API_KEY', cfg.SERPER_API_KEY)
SERPAPI_KEY = os.getenv('SERPAPI_API_KEY', getattr(cfg, 'SERPAPI_API_KEY', 'c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9'))
SCRAPER_KEY = getattr(cfg, 'SCRAPERAPI_KEY', 'd95f6ce90c5ea5bd4cbea9274d6ea65b')
DATASET_FILE = os.path.join(script_dir, 'qa_dataset.json')

HEADERS_LIST = [
    {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8'
    },
    {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0',
        'Accept': '*/*'
    }
]

PRIORITY_DOMAINS = [
    'static.nike.com', 'nike.com', 'underarmour.scene7.com', 'underarmour.com',
    'images.asics.com', 'asics.com', 'assets.michaelkors.com', 'michaelkors.com',
    'productimages.footy.com', 'footy.com', 'jdsports', 'footlocker', 'snipes',
    'sportisimo', 'top4running', 'bstn.com', 'kickz.com', 'wayupsports',
    'md-fashion', 'sansirosports', 'outletcenter', 'zalando', 'lacoste'
]

AMATEUR_DOMAINS = ['ebay.', 'poshmark.', 'mercari.', 'depop.', 'grailed.', 'etsy.', 'lowes.', 'pinterest.']
BAD_DOMAINS = ['lookastic', 'vector', 'illustration', 'clipart', 'shutterstock', 'istock', 'aliexpress']

def log_qa_event(event_type: str, data: dict):
    try:
        events = []
        if os.path.exists(DATASET_FILE):
            with open(DATASET_FILE, 'r', encoding='utf-8') as f:
                events = json.load(f)
        entry = {
            'timestamp': datetime.datetime.now().isoformat(),
            'event': event_type,
            **data
        }
        events.append(entry)
        with open(DATASET_FILE, 'w', encoding='utf-8') as f:
            json.dump(events, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f'Error logging QA event: {e}')

def infer_brand(sku: str) -> str:
    s = sku.upper()
    if re.search(r'^(13\d{5}|600\d{4}|138\d{4})', s):
        return 'Under Armour'
    if re.search(r'^(2011|2031|1011|1201)', s):
        return 'ASICS'
    if re.search(r'^(OS|CS|OT)\d', s):
        return 'Michael Kors'
    if re.search(r'^(TH|PH|WH|CH|SH|KF)\d', s):
        return 'Lacoste'
    if re.search(r'^(MT|MS|BB|MR|WS|WL|ML|U9060|U1906|M1906|U574)', s):
        return 'New Balance'
    if re.search(r'^(FZ|HJ|HJ0|DV|DX|BQ|CV|FQ|FV|FD|DN|IH|IM|IB)\d', s):
        if re.search(r'^(FZ19|HJ29|HJ23|IM98|IB73|DV84)', s):
            return 'Jordan'
        return 'Nike'
    return ''

def build_precision_query(sku: str, family: Optional[str] = None) -> tuple:
    brand = infer_brand(sku)
    clean = re.sub(r'[\s_]+', ' ', sku).strip()
    style = ''
    color = ''
    cleaned_code = clean
    m_ua = re.search(r'(\d{7})[\s\-_]*(?:AVY|NXG)?[\s\-_]*(\d{3})?', clean, re.I)
    if m_ua:
        style = m_ua.group(1)
        color = m_ua.group(2) or ''
        cleaned_code = f'{style} {color}'.strip()
    
    m_nike = re.search(r'([A-Z]{2}\d{4})[\s\-_]*(\d{3})', clean, re.I)
    if m_nike:
        style = m_nike.group(1)
        color = m_nike.group(2)
        cleaned_code = f'{style}-{color}'

    m_lacoste = re.search(r'([A-Z]{2}\d{4})[\s\-_]*(?:IN)?[\s\-_]*([A-Z0-9]{3})?', clean, re.I)
    if m_lacoste and brand == 'Lacoste':
        style = m_lacoste.group(1)
        color = m_lacoste.group(2) or ''
        cleaned_code = f'{style} {color}'.strip()

    # Determine product family normalized keyword
    fam_raw = (family or '').lower().strip()
    if 'vest' in fam_raw or 'jely' in fam_raw or 'gilet' in fam_raw:
        fam = 'vest'
    elif 'jacket' in fam_raw or 'kassadora' in fam_raw or 'manteau' in fam_raw or 'puffer' in fam_raw:
        fam = 'jacket'
    elif 'hoodie' in fam_raw or 'capotcha' in fam_raw or 'capuche' in fam_raw:
        fam = 'hoodie'
    elif 'tracksuit' in fam_raw or 'chandal' in fam_raw or 'sportswear' in fam_raw or 'ensemble' in fam_raw:
        fam = 'tracksuit'
    elif 'cap' in fam_raw or 'tarbouch' in fam_raw:
        fam = 'cap'
    elif 'underwear' in fam_raw:
        fam = 'underwear'
    elif 't-shirt' in fam_raw or 'tshrt' in fam_raw:
        fam = 't-shirt'
    elif fam_raw:
        fam = fam_raw
    else:
        # Infer from sku patterns if family not provided
        if any(v in sku.lower() for v in ['vest', 'fv7273', 'im6582', '1385838', '1380873']):
            fam = 'vest'
        elif any(j in sku.lower() for j in ['jacket', 'puffer', 'dx2038', 'nbmj', 'nbjm', 'mc67975', 'mmco']):
            fam = 'jacket'
        elif any(h in sku.lower() for h in ['hoodie', 'fleece', '1376794', '1376795', '1321439']):
            fam = 'hoodie'
        else:
            fam = 't-shirt'

    # Always SKU + Family as default search query
    q = f'{clean} {fam}'.strip()
    return brand, q, style, color, fam

def score_candidate(img, brand, style, color):
    u = img.get('imageUrl', '').lower()
    t = img.get('title', '').lower()
    score = 0
    for d in PRIORITY_DOMAINS:
        if d in u:
            score += 50
            break
    for d in AMATEUR_DOMAINS:
        if d in u:
            score -= 40
            break
    if brand and (brand.lower() in t or brand.lower() in u):
        score += 20
    if style and (style.lower() in t or style.lower() in u):
        score += 25
    if color and (color.lower() in t or color.lower() in u):
        score += 15
    return score

def smart_pre_crop(im: Image.Image) -> Image.Image:
    try:
        rgb = im.convert("RGB")
        arr = np.array(rgb)
        h, w, _ = arr.shape
        corners = [arr[0, 0], arr[0, -1], arr[-1, 0], arr[-1, -1]]
        corner_avg = np.mean(corners, axis=0).astype(int)
        diff = np.abs(arr.astype(int) - corner_avg).max(axis=2)
        mask = diff > 25
        rows = np.where(np.any(mask, axis=1))[0]
        cols = np.where(np.any(mask, axis=0))[0]
        if len(rows) > 0 and len(cols) > 0:
            ymin, ymax = rows[0], rows[-1]
            xmin, xmax = cols[0], cols[-1]
            if (ymin > h * 0.04 or (h - ymax) > h * 0.04 or xmin > w * 0.04 or (w - xmax) > w * 0.04):
                pad = 4
                return rgb.crop((max(0, xmin - pad), max(0, ymin - pad), min(w, xmax + pad), min(h, ymax + pad)))
    except Exception:
        pass
    return im

def get_content_bounding_box(im: Image.Image, threshold: int = 15) -> tuple:
    """
    Detects the true bounding box of the product subject,
    automatically trimming any outer white/off-white/transparent borders.
    """
    if im.mode == 'RGBA':
        alpha = np.array(im.split()[-1])
        non_transparent = alpha > 15
        if np.any(non_transparent):
            rows = np.where(np.any(non_transparent, axis=1))[0]
            cols = np.where(np.any(non_transparent, axis=0))[0]
            if len(rows) > 0 and len(cols) > 0:
                return (int(cols[0]), int(rows[0]), int(cols[-1] + 1), int(rows[-1] + 1))

    rgb = im.convert('RGB')
    arr = np.array(rgb, dtype=np.int16)
    h, w, _ = arr.shape

    # Sample corners to determine the background color
    corners = np.array([arr[0, 0], arr[0, -1], arr[-1, 0], arr[-1, -1]])
    bg_color = np.median(corners, axis=0)

    # If background is bright / near-white (>220), compare against pure white
    if np.all(bg_color > 220):
        diff = np.max(np.abs(arr - 255), axis=2)
    else:
        diff = np.max(np.abs(arr - bg_color), axis=2)

    mask = diff > threshold
    if not np.any(mask):
        return (0, 0, w, h)

    rows = np.where(np.any(mask, axis=1))[0]
    cols = np.where(np.any(mask, axis=0))[0]
    if len(rows) == 0 or len(cols) == 0:
        return (0, 0, w, h)

    ymin = max(0, int(rows[0]) - 3)
    xmin = max(0, int(cols[0]) - 3)
    ymax = min(h, int(rows[-1]) + 4)
    xmax = min(w, int(cols[-1]) + 4)

    return (xmin, ymin, xmax, ymax)

def is_grey_studio_background(arr: np.ndarray):
    h, w, _ = arr.shape
    top_strip = arr[2:min(16, max(4, h // 10)), :, :].reshape(-1, 3)
    left_strip = arr[:, 2:min(16, max(4, w // 10)), :].reshape(-1, 3)
    right_strip = arr[:, max(0, w - 16):max(1, w - 2), :].reshape(-1, 3)
    border_samples = np.vstack([top_strip, left_strip, right_strip])
    bg_median = np.median(border_samples, axis=0)
    bg_std = np.std(border_samples, axis=0).max()
    sat_bg = float(bg_median.max() - bg_median.min())
    lum_bg = float(bg_median.mean())
    # True if uniform light grey / off-white studio backdrop (excluding pure white >= 248)
    is_grey = (sat_bg <= 24.0) and (172.0 <= lum_bg <= 247.0) and (bg_std <= 18.0)
    return is_grey, bg_median

def place_on_studio_canvas(pil_subject: Image.Image, target_size=1200, padding_ratio=0.92, sharpen=False) -> Image.Image:
    """
    Smart studio placement:
    - If subject is a bottom-cropped vertical model/clothing shot (ch >= cw * 0.92 and bottom_cov >= 0.18),
      anchors it FLUSH AT THE BOTTOM EDGE (offset_y = target_size - nh) like Under Armour's studio grid (ZERO bottom gap!).
    - Otherwise (sneakers, bags, full standalone items), centers it vertically and horizontally.
    """
    if pil_subject.mode != 'RGB':
        pil_subject = pil_subject.convert('RGB')
    cw, ch = pil_subject.size
    arr_sub = np.array(pil_subject)
    non_w_sub = np.any(arr_sub < 245, axis=2)
    bottom_rows = non_w_sub[max(0, ch - 4):ch, :]
    bottom_cov = float(bottom_rows.any(axis=0).mean()) if ch > 0 else 0.0

    is_bottom_cropped_model = (ch >= cw * 0.92) and (bottom_cov >= 0.18)

    if is_bottom_cropped_model:
        scale = min((target_size * 0.96) / cw, (target_size * 0.95) / ch)
        nw, nh = max(1, int(cw * scale)), max(1, int(ch * scale))
        offset_x = (target_size - nw) // 2
        offset_y = target_size - nh  # FLUSH at bottom edge (0px bottom gap)
    else:
        max_side = int(target_size * padding_ratio)
        scale = min(max_side / cw, max_side / ch)
        nw, nh = max(1, int(cw * scale)), max(1, int(ch * scale))
        offset_x = (target_size - nw) // 2
        offset_y = (target_size - nh) // 2

    resized = pil_subject.resize((nw, nh), Image.Resampling.LANCZOS)
    if sharpen:
        resized = resized.filter(ImageFilter.UnsharpMask(radius=1.0, percent=115, threshold=2))

    canvas = Image.new("RGB", (target_size, target_size), (255, 255, 255))
    canvas.paste(resized, (offset_x, offset_y))
    return canvas

def hybrid_studio_whiten_pil(pil_img: Image.Image, target_size=1200, padding_ratio=0.92, force_rembg=False) -> Image.Image:
    """
    Ultra-HD Studio Cutout & Grey-to-White Cleaner:
    - Uses 1024x1024 ISNet semantic mask + pixel-accurate studio grey refinement + UnsharpMask.
    - Strips white letterbox margins first.
    - Preserves 100% sharp faces, hair, and white clothing on light grey backdrops!
    """
    im = pil_img.convert('RGB')
    arr = np.array(im)
    h, w, _ = arr.shape

    # 1. Strip any outer pure-white borders first so corner sampling hits true photo background
    non_white = np.any(arr < 248, axis=2)
    if np.any(non_white):
        ys, xs = np.where(non_white)
        if ys.min() > 5 or xs.min() > 5 or ys.max() < h - 6 or xs.max() < w - 6:
            im = im.crop((int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)))
            arr = np.array(im)
            h, w, _ = arr.shape

    is_grey, bg_median = is_grey_studio_background(arr)
    if not is_grey and not force_rembg:
        return place_on_studio_canvas(im, target_size=target_size, padding_ratio=padding_ratio, sharpen=False)

    # 2. Run HD ISNet (1024x1024) session for clean semantic foreground/background separation
    buf = BytesIO()
    im.save(buf, format="PNG")
    prep_bytes = buf.getvalue()

    if REMBG_SESSION is not None:
        out_bytes = rembg.remove(prep_bytes, session=REMBG_SESSION)
    else:
        out_bytes = rembg.remove(prep_bytes)

    ai_rgba = np.array(Image.open(BytesIO(out_bytes)).convert("RGBA"))
    ai_alpha = ai_rgba[:, :, 3].astype(np.float32) / 255.0

    if is_grey:
        diff_bg = np.max(np.abs(arr.astype(np.int16) - bg_median.astype(np.int16)), axis=2)
        sat_px = arr.max(axis=2) - arr.min(axis=2)
        refined_alpha = ai_alpha.copy()
        is_exact_grey_bg = (diff_bg < 14) & (sat_px < 16) & (ai_alpha < 0.85)
        refined_alpha[is_exact_grey_bg] = 0.0
        alpha_u8 = (refined_alpha * 255).clip(0, 255).astype(np.uint8)
        alpha_u8 = cv2.GaussianBlur(alpha_u8, (3, 3), 0.5)
        alpha_f = (alpha_u8.astype(np.float32) / 255.0)[:, :, None]
    else:
        # Tighten semi-transparent halo slightly for non-grey rembg results
        alpha_u8 = (ai_alpha * 255).clip(0, 255).astype(np.uint8)
        alpha_u8 = cv2.GaussianBlur(alpha_u8, (3, 3), 0.4)
        alpha_f = (alpha_u8.astype(np.float32) / 255.0)[:, :, None]

    # Composite crisp original RGB pixels over pure white (255, 255, 255)
    white_bg = np.full_like(arr, 255, dtype=np.float32)
    comp = (arr.astype(np.float32) * alpha_f + white_bg * (1.0 - alpha_f)).clip(0, 255).astype(np.uint8)
    out_im = Image.fromarray(comp)

    # Tight crop to subject
    non_w = np.any(comp < 248, axis=2)
    if np.any(non_w):
        ys, xs = np.where(non_w)
        out_im = out_im.crop((int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)))

    return place_on_studio_canvas(out_im, target_size=target_size, padding_ratio=padding_ratio, sharpen=True)

def remove_background_to_white_studio(raw_bytes: bytes, target_size=1200, padding_ratio=0.92) -> bytes:
    im_raw = Image.open(BytesIO(raw_bytes))
    canvas = hybrid_studio_whiten_pil(im_raw, target_size=target_size, padding_ratio=padding_ratio, force_rembg=True)
    out = BytesIO()
    canvas.save(out, format="JPEG", quality=95, optimize=True)
    return out.getvalue()

def whiten_studio_image_bytes(raw_bytes: bytes, target_size=1200, padding_ratio=0.92) -> bytes:
    im_raw = Image.open(BytesIO(raw_bytes))
    canvas = hybrid_studio_whiten_pil(im_raw, target_size=target_size, padding_ratio=padding_ratio, force_rembg=True)
    out = BytesIO()
    canvas.save(out, format="JPEG", quality=95, optimize=True)
    return out.getvalue()

def resize_studio_image(raw_bytes: bytes, target_size=1200, padding_ratio=0.95) -> bytes:
    """
    Dedicated Studio Resize / Smart Bottom-Flush or Centered Framing (Sans IA / Sans Rembg)
    """
    pil_img = Image.open(BytesIO(raw_bytes))
    bbox = get_content_bounding_box(pil_img, threshold=15)
    cropped = pil_img.crop(bbox)
    if cropped.mode != 'RGB':
        cropped = cropped.convert('RGB')

    canvas = place_on_studio_canvas(cropped, target_size=target_size, padding_ratio=padding_ratio, sharpen=False)
    out = BytesIO()
    canvas.save(out, format='JPEG', quality=95, optimize=True)
    return out.getvalue()

def fill_box_image(raw_bytes: bytes, target_size=1200) -> bytes:
    """
    Dedicated Full-Box / Plein Cadre Edge-to-Edge Expansion:
    1. Trims any outer uniform/white/off-white letterbox borders.
    2. Scales the image with max(target/w, target/h) so it covers 100% of the box without empty bars.
    3. Center-crops to exact 1200x1200px.
    """
    pil_img = Image.open(BytesIO(raw_bytes))
    if pil_img.mode != 'RGB':
        pil_img = pil_img.convert('RGB')
        
    arr = np.array(pil_img, dtype=np.int16)
    h, w, _ = arr.shape
    
    # Sample corners to determine the outer background/border color
    corners = np.array([arr[0, 0], arr[0, -1], arr[-1, 0], arr[-1, -1]])
    bg_color = np.median(corners, axis=0)
    
    diff = np.max(np.abs(arr - bg_color), axis=2)
    mask = diff > 10
    
    if np.any(mask):
        rows = np.where(np.any(mask, axis=1))[0]
        cols = np.where(np.any(mask, axis=0))[0]
        bbox = (int(cols[0]), int(rows[0]), int(cols[-1] + 1), int(rows[-1] + 1))
        cropped = pil_img.crop(bbox)
    else:
        cropped = pil_img
        
    cw, ch = cropped.size
    scale = max(target_size / cw, target_size / ch)
    new_w = max(target_size, int(round(cw * scale)))
    new_h = max(target_size, int(round(ch * scale)))
    
    resized = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_size) // 2
    top = (new_h - target_size) // 2
    final_canvas = resized.crop((left, top, left + target_size, top + target_size))
    
    out = BytesIO()
    final_canvas.save(out, format='JPEG', quality=95, optimize=True)
    return out.getvalue()

def fit_on_square_canvas(pil_img: Image.Image, target_size=1200, padding_ratio=0.86) -> Image.Image:
    if pil_img.mode in ('RGBA', 'LA') or (pil_img.mode == 'P' and 'transparency' in pil_img.info):
        rgba = pil_img.convert('RGBA')
        white_bg = Image.new('RGBA', rgba.size, (255, 255, 255, 255))
        pil_img = Image.alpha_composite(white_bg, rgba).convert('RGB')
    elif pil_img.mode != 'RGB':
        pil_img = pil_img.convert('RGB')
    arr = np.array(pil_img)
    h, w, _ = arr.shape
    non_white = np.any(arr < 248, axis=2)
    test_img = pil_img
    if np.any(non_white):
        ys, xs = np.where(non_white)
        if ys.min() > 5 or xs.min() > 5 or ys.max() < h - 6 or xs.max() < w - 6:
            test_img = pil_img.crop((int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)))
    is_grey, _ = is_grey_studio_background(np.array(test_img))
    if is_grey:
        return hybrid_studio_whiten_pil(test_img, target_size=target_size, padding_ratio=0.92, force_rembg=True)

    return place_on_studio_canvas(test_img, target_size=target_size, padding_ratio=padding_ratio, sharpen=False)

def upload_wp_media(img_bytes: bytes, filename: str, title: str):
    headers = {
        'Content-Disposition': f'attachment; filename="{filename}"',
        'Content-Type': 'image/jpeg',
    }
    r = requests.post(MEDIA_URL, auth=AUTH, headers=headers, data=img_bytes, timeout=25, verify=False)
    if r.status_code in [200, 201]:
        d = r.json()
        return d.get('id'), d.get('source_url')
    return None, None

def robust_download_image(image_url: str, thumb_url: str = None) -> bytes | None:
    # 1. Try original URL with diverse browser headers
    for h in HEADERS_LIST:
        try:
            r = requests.get(image_url, headers=h, timeout=10, verify=False)
            if r.status_code == 200 and len(r.content) > 1500:
                Image.open(BytesIO(r.content))
                return r.content
        except Exception:
            pass

    # 2. Try Google OpenSocial image proxy
    try:
        proxy_url = f"https://images1-focus-opensocial.googleusercontent.com/gadgets/proxy?container=focus&refresh=2592000&url={image_url}"
        r = requests.get(proxy_url, headers=HEADERS_LIST[0], timeout=10, verify=False)
        if r.status_code == 200 and len(r.content) > 1500:
            Image.open(BytesIO(r.content))
            return r.content
    except Exception:
        pass

    # 3. Fallback to Google encrypted CDN thumbnail
    if thumb_url:
        try:
            r = requests.get(thumb_url, timeout=10, verify=False)
            if r.status_code == 200 and len(r.content) > 800:
                Image.open(BytesIO(r.content))
                return r.content
        except Exception:
            pass

    return None

app = FastAPI(title='BestBrand QA Store API')

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

# --- FAST IN-MEMORY CATALOG CACHE & SERVER-SIDE ENRICHMENT ---
STORE_PUBLIC_URL = cfg.WEB_API_URL.replace('/wc/v3', '/wc/store/v1/products')
_CATALOG_LOCK = threading.Lock()
_CATALOG_CACHE = {'data': None, 'ts': 0.0}
_CATALOG_TTL = 180.0  # 3 minutes fresh cache
_JSON_FILE_CACHE = {}

def invalidate_catalog_cache():
    with _CATALOG_LOCK:
        _CATALOG_CACHE['ts'] = 0.0

@app.middleware("http")
async def auto_invalidate_catalog_on_write(request: Request, call_next):
    response = await call_next(request)
    if request.method == "POST" and response.status_code < 400:
        path = request.url.path
        if path.startswith('/api/smartbase/sync') or (
            path.startswith('/api/qa/') and not path.endswith('/lens_scan') and not path.endswith('/upload_media_only')
        ):
            invalidate_catalog_cache()
    return response

def _load_json_cached(rel_path: str):
    full_path = os.path.join(script_dir, rel_path)
    if not os.path.exists(full_path):
        return {}
    try:
        mtime = os.path.getmtime(full_path)
        cached = _JSON_FILE_CACHE.get(full_path)
        if cached and cached[0] == mtime:
            return cached[1]
        with open(full_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        _JSON_FILE_CACHE[full_path] = (mtime, data)
        return data
    except Exception as e:
        print(f"[Cache] Error loading {rel_path}: {e}")
        return {}

def _clean_product_title(raw_name: str, sku: str) -> str:
    t = html.unescape(raw_name or '')
    t = re.sub(r'[\s\|:\-_]+[a-zA-Z0-9_\-]+\.(com|net|org|io|fr|ma|de|uk|mt|sa|pt|co)[a-zA-Z0-9_\-\./]*', '', t, flags=re.I).strip()
    t = re.sub(r'^(Amazon\.com\s*:\s*|Buy\s+|Shop\s+|Order\s+)', '', t, flags=re.I)
    if sku:
        t = re.sub(r'\b' + re.escape(sku) + r'\b', '', t, flags=re.I)
        alt_sku = sku.replace('_', '-') if '_' in sku else sku.replace('-', '_')
        t = re.sub(r'\b' + re.escape(alt_sku) + r'\b', '', t, flags=re.I)
    t = re.sub(r'\s*\([A-Z0-9_\-\s\.]+\)', '', t)
    t = re.sub(r'\b[A-Z0-9]*\d[A-Z0-9]*[-_ ][A-Z0-9]{2,5}\b', '', t, flags=re.I)
    t = re.sub(r"\b(Men['']?s\s+|Women['']?s\s+|Wmns\s+|Adult\s+Unisex\s+|Youth\s+)?Size\s+\d+(\.\d+)?\b", '', t, flags=re.I)
    t = re.sub(r'\b\d+(\.\d+)?\s*/\s*\d+(\.\d+)?\b', '', t)
    t = re.sub(r'(\s+-\s+\d+(\.\d+)?|\s+\d+(\.\d+)?)\s*$', '', t)
    t = re.sub(r"\b(Adult\s+Unisex|Men['']?s\s+Shoes|Women['']?s\s+Shoes|Training\s+Shoes|Road\s+Running\s+Shoes|Running\s+Shoes)\b", '', t, flags=re.I)
    t = re.sub(r"\b(Adult\s+Unisex|Men['']?s|Women['']?s|Unisex)\b", '', t, flags=re.I)
    t = re.sub(r'[\s,\-]+(Under Armour|Nike|Adidas|Puma|Jordan)\s*$', '', t, flags=re.I)
    t = re.sub(r'\s*[\.,;:\-\|]+\s*$', '', t).strip()
    t = re.sub(r'^\s*[\.,;:\-\|]+\s*', '', t).strip()
    t = re.sub(r'\s{2,}', ' ', t).strip()

    has_brand = bool(re.search(r'\b(nike|under armour|adidas|jordan|lacoste|new balance|antony morato|karl lagerfeld|michael kors|asics|puma|tommy|calvin klein|zara|pull&bear|bershka|ralph lauren|the north face)\b', t, re.I))
    if not has_brand and sku:
        if re.match(r'^(600|302|138)', sku) or re.search(r'P1', sku, re.I):
            t = f'Under Armour {t}'
        elif re.match(r'^NB', sku, re.I) or re.match(r'^(MT|MS|BB|MR|WS|WL|ML|WRPD|U9060|U1906|M1906|U574)', sku, re.I):
            t = f'New Balance {t}'
        elif re.match(r'^(WH|PH|DH|CH|GH|RK|HH|XH|BH|KH)', sku, re.I):
            t = f'Lacoste {t}'
        elif re.match(r'^(MMFL|MMSL|MMFP|MMCO)', sku, re.I):
            t = f'Antony Morato {t}'
        elif re.match(r'^(HK|IR|JD|IJ|IB|IN|IT|3HM)', sku, re.I):
            t = f'Adidas {t}'
        elif re.match(r'^(2031|1011|1201|1012)', sku, re.I):
            t = f'Asics {t}'
    return t or sku

def _fetch_store_page(page: int):
    r = requests.get(
        f"{STORE_PUBLIC_URL}?per_page=100&page={page}",
        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'},
        verify=False,
        timeout=20
    )
    if not r.ok:
        return [], 0
    total_pages = int(r.headers.get('X-WP-TotalPages', 1) or 1)
    data = r.json()
    return (data if isinstance(data, list) else []), total_pages

def _build_enriched_catalog():
    t0 = time.time()
    page1, total_pages = _fetch_store_page(1)
    all_raw = list(page1)

    if total_pages > 1:
        with ThreadPoolExecutor(max_workers=min(6, total_pages - 1)) as pool:
            futures = [pool.submit(_fetch_store_page, pg) for pg in range(2, total_pages + 1)]
            for fut in futures:
                try:
                    batch, _ = fut.result()
                    if batch:
                        all_raw.extend(batch)
                except Exception as e:
                    print(f"[Catalog] Parallel page fetch error: {e}")

    barcodes_map = _load_json_cached(os.path.join('frontend', 'public', 'caisse_barcodes.json'))
    sku_map = _load_json_cached(os.path.join('frontend', 'public', 'caisse_sku_map.json'))
    stock_map = _load_json_cached(os.path.join('frontend', 'public', 'caisse_stock.json'))
    new_arrivals = _load_json_cached(os.path.join('frontend', 'public', 'new_arrivals.json'))

    # Build fast O(1) normalized lookup table for stock_map
    stock_norm_map = {}
    for k, v in stock_map.items():
        kn = re.sub(r'[^A-Z0-9]', '', k.upper())
        if kn and kn not in stock_norm_map:
            stock_norm_map[kn] = v

    formatted = []
    for p in all_raw:
        attrs = p.get('attributes') or []
        size_attr = next((a for a in attrs if 'taille' in (a.get('name') or '').lower() or 'size' in (a.get('name') or '').lower()), None)
        raw_sizes = [t.get('name') for t in (size_attr.get('terms') or []) if t.get('name')] if size_attr else []

        prices_obj = p.get('prices') or {}
        raw_price = f"{int(prices_obj.get('price', 0)) / 100:.2f}" if prices_obj.get('price') else '0.00'

        sku = p.get('sku') or ''
        clean_title = _clean_product_title(p.get('name') or '', sku)

        sku_upper = sku.upper()
        sku_norm = re.sub(r'[^A-Z0-9]', '', sku_upper)
        model_info = sku_map.get(sku_norm) or sku_map.get(sku_upper) or None

        sku_no_art = sku_norm[3:] if (sku_norm.startswith('ART') and len(sku_norm) > 6) else sku_norm
        stock_info = stock_map.get(sku_upper) or stock_map.get(sku_norm) or stock_map.get(sku_no_art) or stock_norm_map.get(sku_norm) or None

        in_stock_sizes = []
        if model_info and isinstance(model_info.get('sizes'), dict):
            for sz, sd in model_info['sizes'].items():
                try:
                    if sd and float(sd.get('stock') or 0) > 0:
                        in_stock_sizes.append(sz)
                except Exception:
                    pass
        if not in_stock_sizes and stock_info and isinstance(stock_info.get('sizes'), dict):
            for sz, q in stock_info['sizes'].items():
                try:
                    if float(q or 0) > 0:
                        in_stock_sizes.append(sz)
                except Exception:
                    pass

        meta_data = p.get('meta_data') or []
        meta_dict = {m.get('key'): m.get('value') for m in meta_data if isinstance(m, dict)}

        merged_skus_meta = meta_dict.get('_merged_skus')
        meta_skus_list = [s.strip() for s in str(merged_skus_meta).split(',') if s.strip()] if merged_skus_meta else []

        if len(meta_skus_list) > 1:
            active_skus = list(dict.fromkeys(([sku] if sku else []) + meta_skus_list))
        elif len(in_stock_sizes) == 1 and model_info and isinstance(model_info.get('sizes'), dict) and in_stock_sizes[0] in model_info['sizes']:
            sz_obj = model_info['sizes'][in_stock_sizes[0]]
            specific_ref = sz_obj.get('ref') or f"{sku} {in_stock_sizes[0]}"
            active_skus = [specific_ref]
        else:
            active_skus = [sku] if sku else []

        size_details = model_info.get('sizes') if (model_info and isinstance(model_info.get('sizes'), dict)) else {}
        active_sizes = raw_sizes if raw_sizes else (in_stock_sizes if in_stock_sizes else list(size_details.keys()))

        in_stock_barcodes = []
        if size_details and in_stock_sizes:
            for sz in in_stock_sizes:
                bc = (size_details.get(sz) or {}).get('barcode')
                if bc and bc not in in_stock_barcodes:
                    in_stock_barcodes.append(bc)

        if in_stock_barcodes:
            p_barcodes = in_stock_barcodes
        else:
            meta_bcs_raw = meta_dict.get('_gestcaisse_barcodes')
            meta_bcs = [b.strip() for b in str(meta_bcs_raw).split(',') if b.strip()] if meta_bcs_raw else []
            single_bc = meta_dict.get('_barcode') or meta_dict.get('_gestcaisse_barcode')
            candidates_bc = (
                meta_bcs
                + ([str(single_bc).strip()] if single_bc else [])
                + list(barcodes_map.get(sku_upper) or [])
                + list(barcodes_map.get(sku_upper.replace('-', ' ')) or [])
                + list(barcodes_map.get(sku_upper.replace('_', '-')) or [])
                + list(barcodes_map.get(sku_norm) or [])
                + list((model_info or {}).get('all_barcodes') or [])
            )
            p_barcodes = list(dict.fromkeys([b for b in candidates_bc if b]))

        pid = p.get('id')
        is_new = bool(
            new_arrivals.get(str(pid))
            or new_arrivals.get(sku_upper)
            or new_arrivals.get(sku_norm)
        )

        formatted.append({
            'id': pid,
            'name': clean_title or sku,
            'sku': sku or f'PROD-{pid}',
            'all_skus': active_skus,
            'sizeDetails': size_details,
            'barcodes': p_barcodes,
            'stockQty': stock_info.get('total_qty') if stock_info else None,
            'stockSizes': stock_info.get('sizes') if stock_info else None,
            'price': raw_price,
            'images': [img.get('src') for img in (p.get('images') or []) if img.get('src')],
            'categories': [(c.get('name') or '').lower() for c in (p.get('categories') or [])],
            'categoryIds': [c.get('id') for c in (p.get('categories') or []) if c.get('id') is not None],
            'sizes': active_sizes,
            'inStock': p.get('is_in_stock', True),
            'isNew': is_new,
            'permalink': p.get('permalink')
        })

    # Show brand-new arrivals first at the top of the catalog
    formatted.sort(key=lambda x: 0 if x.get('isNew') else 1)

    elapsed = round(time.time() - t0, 2)
    print(f"[Catalog] Built enriched catalog: {len(formatted)} products in {elapsed}s")
    return formatted

@app.get('/api/catalog')
def get_fast_catalog(response: Response, refresh: bool = False):
    now = time.time()
    with _CATALOG_LOCK:
        cached_data = _CATALOG_CACHE['data']
        cached_ts = _CATALOG_CACHE['ts']

    if not refresh and cached_data is not None and (now - cached_ts) < _CATALOG_TTL:
        response.headers['Cache-Control'] = 'public, max-age=30, stale-while-revalidate=300'
        response.headers['X-Catalog-Cache'] = 'HIT'
        return {'products': cached_data, 'count': len(cached_data), 'cached_at': cached_ts}

    products = _build_enriched_catalog()
    with _CATALOG_LOCK:
        _CATALOG_CACHE['data'] = products
        _CATALOG_CACHE['ts'] = time.time()
        ts_val = _CATALOG_CACHE['ts']

    response.headers['Cache-Control'] = 'public, max-age=30, stale-while-revalidate=300'
    response.headers['X-Catalog-Cache'] = 'MISS'
    return {'products': products, 'count': len(products), 'cached_at': ts_val}

@app.on_event("startup")
def _warm_catalog_cache_on_startup():
    def _warm():
        try:
            products = _build_enriched_catalog()
            with _CATALOG_LOCK:
                _CATALOG_CACHE['data'] = products
                _CATALOG_CACHE['ts'] = time.time()
        except Exception as e:
            print(f"[Catalog] Startup warm-up failed: {e}")
    threading.Thread(target=_warm, daemon=True).start()

@app.get('/api/qa/candidates')
def get_candidates(sku: str, pid: Optional[int] = None, family: Optional[str] = None, custom_query: Optional[str] = None):
    brand, default_query, style, color, fam = build_precision_query(sku, family)
    clean_sku = re.sub(r'[\s_]+', ' ', sku).strip()
    
    if custom_query and custom_query.strip():
        search_q = custom_query.strip()
    else:
        # Precision clean query: Brand + clean SKU (avoid adding misleading generic apparel buzzwords)
        search_q = f"{brand} {clean_sku}".strip() if brand and not clean_sku.upper().startswith(brand.upper()) else clean_sku

    existing_urls = []
    if pid:
        try:
            r = requests.get(f'{WC_URL}/products/{pid}', auth=AUTH, timeout=10, verify=False)
            if r.status_code == 200:
                pdata = r.json()
                existing_urls = [img.get('src') for img in pdata.get('images', [])]
        except Exception:
            pass

    seen = set()
    scored_candidates = []

    # 1. SerpApi Google Images (High-Precision 20 Official Images)
    active_serpapi_key = os.getenv('SERPAPI_API_KEY', SERPAPI_KEY)
    if active_serpapi_key:
        try:
            serp_params = {
                'engine': 'google_images',
                'q': search_q,
                'api_key': active_serpapi_key,
                'num': 30,
                'gl': 'us',
                'hl': 'en'
            }
            res_serp = requests.get('https://serpapi.com/search.json', params=serp_params, timeout=20)
            if res_serp.status_code == 200:
                data = res_serp.json()
                for img in data.get('images_results', []):
                    u = img.get('original')
                    thumb_u = img.get('thumbnail')
                    title_u = img.get('title', '')
                    source_u = img.get('source', '')
                    if not u or u in seen:
                        continue
                    if any(bad in u.lower() for bad in BAD_DOMAINS):
                        continue
                    sc = score_candidate({'imageUrl': u, 'title': title_u, 'source': source_u}, brand, style, color)
                    seen.add(u)
                    scored_candidates.append({
                        'url': u,
                        'thumb_url': thumb_u or u,
                        'title': title_u,
                        'source': source_u,
                        'score': sc,
                        'query_used': search_q
                    })
                    if len(scored_candidates) >= 20:
                        break
        except Exception as e:
            print(f"SerpApi image search error: {e}")

    # Fallback: If SerpApi returned fewer than 10 images, use ScraperAPI
    if len(scored_candidates) < 10 and SCRAPER_KEY:
        import urllib.parse
        target_google = f"https://www.google.com/search?q={urllib.parse.quote(search_q)}&tbm=isch&gl=us&hl=en"
        try:
            r_scrap = requests.get("http://api.scraperapi.com", params={"api_key": SCRAPER_KEY, "url": target_google}, timeout=25)
            if r_scrap.ok:
                raw_urls = re.findall(r'\["(https:\/\/[^"\\]+)",\s*\d+,\s*\d+\]', r_scrap.text)
                for u in raw_urls:
                    if u in seen:
                        continue
                    if any(bad in u.lower() for bad in BAD_DOMAINS) or any(k in u.lower() for k in ["gstatic.com", "google.com", "schema.org"]):
                        continue
                    seen.add(u)
                    sc = 85
                    if style and style.lower() in u.lower():
                        sc += 30
                    scored_candidates.append({
                        'url': u,
                        'thumb_url': u,
                        'title': f'{brand} {sku}',
                        'source': 'Google Images',
                        'score': sc,
                        'query_used': search_q
                    })
                    if len(scored_candidates) >= 20:
                        break
        except Exception as e:
            print(f"ScraperAPI fallback error: {e}")

    scored_candidates.sort(key=lambda x: x['score'], reverse=True)
    return {
        'sku': sku,
        'pid': pid,
        'brand': brand,
        'query': search_q,
        'candidates': scored_candidates[:20],
        'existing_images': existing_urls
    }

class ValidateImageRequest(BaseModel):
    pid: int
    sku: str
    image_url: str
    thumb_url: Optional[str] = None
    title: Optional[str] = ''
    comment: Optional[str] = ''

class BatchImageItem(BaseModel):
    url: str
    thumb_url: Optional[str] = None
    title: Optional[str] = ''

class ValidateBatchImagesRequest(BaseModel):
    pid: int
    sku: str
    title: Optional[str] = ''
    images: List[BatchImageItem]
    replace_all: Optional[bool] = False

@app.post('/api/qa/validate_batch_images')
def validate_batch_images(req: ValidateBatchImagesRequest):
    if not req.images:
        raise HTTPException(status_code=400, detail='Aucune image sélectionnée.')

    pr = requests.get(f'{WC_URL}/products/{req.pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    
    prod = pr.json()
    curr_images = [{'id': img['id']} for img in prod.get('images', [])]

    new_mids = []
    slug = re.sub(r'[^a-zA-Z0-9]', '_', req.sku).lower()
    title = req.title or f'Product {req.sku}'
    now_ts = int(time.time())

    for idx, item in enumerate(req.images):
        img_content = robust_download_image(item.url, item.thumb_url)
        if not img_content:
            continue
        try:
            pil_img = Image.open(BytesIO(img_content))
            sq_img = fit_on_square_canvas(pil_img, target_size=1200, padding_ratio=0.86)
            out = BytesIO()
            sq_img.save(out, format='JPEG', quality=92, optimize=True)
            img_bytes = out.getvalue()

            fname = f'bb_qa_{slug}_{now_ts}_{idx+1}.jpg'
            mid, murl = upload_wp_media(img_bytes, fname, f"{title} #{idx+1}")
            if mid:
                new_mids.append({'id': mid})
                curr_images.append({'id': mid})
                log_qa_event('VALIDATE_BATCH_IMAGE', {
                    'pid': req.pid,
                    'sku': req.sku,
                    'media_id': mid,
                    'uploaded_url': murl
                })
        except Exception as e:
            print(f"Error processing batch image {idx+1}: {e}")
            continue

    if not new_mids:
        raise HTTPException(status_code=500, detail='Impossible de télécharger ou uploader les images sélectionnées (protection hébergeur ou format non supporté).')

    target_images = new_mids if req.replace_all else curr_images
    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json={'images': target_images}, timeout=30, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur lors de la mise à jour WooCommerce.')

    updated_prod = up_res.json()

    return {
        'success': True,
        'message': f"{len(new_mids)} photo(s) {'remplacée(s)' if req.replace_all else 'ajoutée(s)'} et publiée(s) avec succès !",
        'added_count': len(new_mids),
        'images': updated_prod.get('images', [])
    }

@app.post('/api/qa/validate_image')
def validate_and_add_image(req: ValidateImageRequest):
    img_content = robust_download_image(req.image_url, req.thumb_url)
    if not img_content:
        raise HTTPException(status_code=400, detail='Impossible de telecharger cette image (403/404). Essayez la suggestion suivante.')

    try:
        pil_img = Image.open(BytesIO(img_content))
        sq_img = fit_on_square_canvas(pil_img, target_size=1200, padding_ratio=0.86)
        out = BytesIO()
        sq_img.save(out, format='JPEG', quality=92, optimize=True)
        img_bytes = out.getvalue()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Erreur formatage canvas: {e}')

    slug = re.sub(r'[^a-zA-Z0-9]', '_', req.sku).lower()
    fname = f'bb_qa_{slug}_{int(time.time())}.jpg'
    title = req.title or f'Product {req.sku}'
    mid, murl = upload_wp_media(img_bytes, fname, title)
    if not mid:
        raise HTTPException(status_code=500, detail='Erreur upload WordPress Media.')

    pr = requests.get(f'{WC_URL}/products/{req.pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    
    prod = pr.json()
    curr_images = [{'id': img['id']} for img in prod.get('images', [])]
    curr_images.append({'id': mid})

    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json={'images': curr_images}, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()

    log_qa_event('VALIDATE_IMAGE', {
        'pid': req.pid,
        'sku': req.sku,
        'media_id': mid,
        'image_url': req.image_url,
        'uploaded_url': murl,
        'comment': req.comment
    })

    return {
        'success': True,
        'message': 'Image validee et ajoutee avec succes !',
        'media_id': mid,
        'uploaded_url': murl,
        'images': updated_prod.get('images', [])
    }

@app.post('/api/qa/upload_custom_file')
def upload_custom_file(pid: int = Form(...), sku: str = Form(...), file: UploadFile = File(...)):
    raw = file.file.read()
    if len(raw) < 1000:
        raise HTTPException(status_code=400, detail='Fichier image invalide ou trop petit.')

    try:
        pil_img = Image.open(BytesIO(raw))
        sq_img = fit_on_square_canvas(pil_img, target_size=1200, padding_ratio=0.86)
        out = BytesIO()
        sq_img.save(out, format='JPEG', quality=92, optimize=True)
        img_bytes = out.getvalue()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Erreur formatage image: {e}')

    slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
    fname = f'bb_custom_{slug}_{int(time.time())}.jpg'
    mid, murl = upload_wp_media(img_bytes, fname, f'Custom {sku}')
    if not mid:
        raise HTTPException(status_code=500, detail='Erreur upload WordPress Media.')

    pr = requests.get(f'{WC_URL}/products/{pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    
    prod = pr.json()
    curr_images = [{'id': img['id']} for img in prod.get('images', [])]
    curr_images.append({'id': mid})

    up_res = requests.put(f'{WC_URL}/products/{pid}', auth=AUTH, json={'images': curr_images}, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()
    log_qa_event('UPLOAD_CUSTOM_FILE', {
        'pid': pid,
        'sku': sku,
        'media_id': mid,
        'uploaded_url': murl
    })

    return {
        'success': True,
        'message': 'Image personnalisee ajoutee avec succes !',
        'media_id': mid,
        'uploaded_url': murl,
        'images': updated_prod.get('images', [])
    }

class ResizeStudioRequest(BaseModel):
    pid: int
    image_url: str
    image_index: Optional[int] = None

@app.post('/api/qa/resize_studio')
def api_resize_studio(req: ResizeStudioRequest):
    # 1. Fetch raw image bytes from URL
    raw_bytes = None
    for h in HEADERS_LIST:
        try:
            r = requests.get(req.image_url, headers=h, timeout=15, verify=False)
            if r.status_code == 200 and len(r.content) > 1000:
                raw_bytes = r.content
                break
        except Exception:
            continue
    if not raw_bytes:
        try:
            r = requests.get(req.image_url, timeout=15, verify=False)
            if r.status_code == 200 and len(r.content) > 1000:
                raw_bytes = r.content
        except Exception:
            pass

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Impossible de telecharger l'image source.")

    # 2. Process studio resize to 1200x1200 canvas (WITHOUT REMBG)
    try:
        final_bytes = resize_studio_image(raw_bytes, target_size=1200, padding_ratio=0.86)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur resize studio: {e}")

    # 3. Upload to WordPress Media
    pr = requests.get(f'{WC_URL}/products/{req.pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    prod = pr.json()
    sku = prod.get('sku', f'prod_{req.pid}')
    slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
    fname = f"bb_resize_{slug}_{int(time.time())}.jpg"
    mid, murl = upload_wp_media(final_bytes, fname, f"Studio Resize {sku}")
    if not mid:
        raise HTTPException(status_code=500, detail="Erreur upload WordPress Media.")

    # 4. Replace image in WooCommerce product images array
    curr_images = prod.get('images', [])
    updated_images = []
    replaced = False
    for i, img in enumerate(curr_images):
        is_target = False
        if req.image_index is not None and i == req.image_index:
            is_target = True
        elif img.get('src') == req.image_url:
            is_target = True
        elif img.get('src', '').split('/')[-1] == req.image_url.split('/')[-1]:
            is_target = True

        if is_target and not replaced:
            updated_images.append({'id': mid})
            replaced = True
        else:
            updated_images.append({'id': img['id']})

    if not replaced:
        updated_images.append({'id': mid})

    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json={'images': updated_images}, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()
    log_qa_event('RESIZE_STUDIO', {
        'pid': req.pid,
        'sku': sku,
        'old_url': req.image_url,
        'new_url': murl,
        'media_id': mid
    })

    return {
        'success': True,
        'message': 'Image ajustee et centree sur fond blanc studio 1200x1200px avec succes !',
        'media_id': mid,
        'new_image_url': murl,
        'images': updated_prod.get('images', [])
    }


class FillBoxRequest(BaseModel):
    pid: int
    image_url: str
    image_index: Optional[int] = None

@app.post('/api/qa/fill_box')
def api_fill_box(req: FillBoxRequest):
    # 1. Fetch raw image bytes from URL
    raw_bytes = None
    for h in HEADERS_LIST:
        try:
            r = requests.get(req.image_url, headers=h, timeout=15, verify=False)
            if r.status_code == 200 and len(r.content) > 1000:
                raw_bytes = r.content
                break
        except Exception:
            continue
    if not raw_bytes:
        try:
            r = requests.get(req.image_url, timeout=15, verify=False)
            if r.status_code == 200 and len(r.content) > 1000:
                raw_bytes = r.content
        except Exception:
            pass

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Impossible de telecharger l'image source.")

    # 2. Process fill box edge-to-edge
    try:
        final_bytes = fill_box_image(raw_bytes, target_size=1200)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur cadrage plein box: {e}")

    # 3. Upload to WordPress Media
    pr = requests.get(f'{WC_URL}/products/{req.pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    prod = pr.json()
    sku = prod.get('sku', f'prod_{req.pid}')
    slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
    fname = f"bb_fillbox_{slug}_{int(time.time())}.jpg"
    mid, murl = upload_wp_media(final_bytes, fname, f"Plein Cadre {sku}")
    if not mid:
        raise HTTPException(status_code=500, detail="Erreur upload WordPress Media.")

    # 4. Replace image in WooCommerce product images array
    curr_images = prod.get('images', [])
    updated_images = []
    replaced = False
    for i, img in enumerate(curr_images):
        is_target = False
        if req.image_index is not None and i == req.image_index:
            is_target = True
        elif img.get('src') == req.image_url:
            is_target = True
        elif img.get('src', '').split('/')[-1] == req.image_url.split('/')[-1]:
            is_target = True

        if is_target and not replaced:
            updated_images.append({'id': mid})
            replaced = True
        else:
            updated_images.append({'id': img['id']})

    if not replaced:
        updated_images.append({'id': mid})

    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json={'images': updated_images}, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()
    log_qa_event('FILL_BOX', {
        'pid': req.pid,
        'sku': sku,
        'old_url': req.image_url,
        'new_url': murl,
        'media_id': mid
    })

    return {
        'success': True,
        'message': 'Image ajustee en Plein Cadre 100% bord-a-bord avec succes !',
        'media_id': mid,
        'new_image_url': murl,
        'images': updated_prod.get('images', [])
    }


class RemoveBackgroundRequest(BaseModel):
    pid: int
    image_url: str
    image_index: Optional[int] = None

@app.post('/api/qa/remove_background')
def api_remove_background(req: RemoveBackgroundRequest):
    # 1. Fetch raw image bytes from URL
    raw_bytes = None
    for h in HEADERS_LIST:
        try:
            r = requests.get(req.image_url, headers=h, timeout=15, verify=False)
            if r.status_code == 200 and len(r.content) > 1000:
                raw_bytes = r.content
                break
        except Exception:
            continue
    if not raw_bytes:
        try:
            r = requests.get(req.image_url, timeout=15, verify=False)
            if r.status_code == 200 and len(r.content) > 1000:
                raw_bytes = r.content
        except Exception:
            pass

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Impossible de télécharger l'image source.")

    # 2. Process background removal to pure white studio canvas
    try:
        final_bytes = remove_background_to_white_studio(raw_bytes, target_size=1200, padding_ratio=0.92)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur détourage IA: {e}")

    # 3. Upload to WordPress Media
    pr = requests.get(f'{WC_URL}/products/{req.pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    prod = pr.json()
    sku = prod.get('sku', f'prod_{req.pid}')
    slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
    fname = f"bb_rembg_{slug}_{int(time.time())}.jpg"
    mid, murl = upload_wp_media(final_bytes, fname, f"Studio White {sku}")
    if not mid:
        raise HTTPException(status_code=500, detail="Erreur upload WordPress Media.")

    # 4. Replace image in WooCommerce product images array
    curr_images = prod.get('images', [])
    updated_images = []
    replaced = False
    for i, img in enumerate(curr_images):
        is_target = False
        if req.image_index is not None and i == req.image_index:
            is_target = True
        elif img.get('src') == req.image_url:
            is_target = True
        elif img.get('src', '').split('/')[-1] == req.image_url.split('/')[-1]:
            is_target = True

        if is_target and not replaced:
            updated_images.append({'id': mid})
            replaced = True
        else:
            updated_images.append({'id': img['id']})

    if not replaced:
        updated_images.append({'id': mid})

    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json={'images': updated_images}, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()
    log_qa_event('REMOVE_BACKGROUND_WHITE', {
        'pid': req.pid,
        'sku': sku,
        'old_url': req.image_url,
        'new_url': murl,
        'media_id': mid
    })

    return {
        'success': True,
        'message': 'Fond détouré et remplacé par blanc studio avec succès !',
        'media_id': mid,
        'new_image_url': murl,
        'images': updated_prod.get('images', [])
    }

class WhitenStudioRequest(BaseModel):
    pid: int
    image_url: str
    image_index: Optional[int] = None

@app.post('/api/qa/whiten_studio')
def api_whiten_studio(req: WhitenStudioRequest):
    raw_bytes = None
    for h in HEADERS_LIST:
        try:
            r = requests.get(req.image_url, headers=h, timeout=15, verify=False)
            if r.status_code == 200 and len(r.content) > 1000:
                raw_bytes = r.content
                break
        except Exception:
            continue
    if not raw_bytes:
        try:
            r = requests.get(req.image_url, timeout=15, verify=False)
            if r.status_code == 200 and len(r.content) > 1000:
                raw_bytes = r.content
        except Exception:
            pass

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Impossible de télécharger l'image source.")

    try:
        final_bytes = whiten_studio_image_bytes(raw_bytes, target_size=1200, padding_ratio=0.92)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur blanchiment fond gris HD: {e}")

    pr = requests.get(f'{WC_URL}/products/{req.pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    prod = pr.json()
    sku = prod.get('sku', f'prod_{req.pid}')
    slug = re.sub(r'[^a-zA-Z0-9]', '_', sku).lower()
    fname = f"bb_white_hd_{slug}_{int(time.time())}.jpg"
    mid, murl = upload_wp_media(final_bytes, fname, f"Studio HD {sku}")
    if not mid:
        raise HTTPException(status_code=500, detail="Erreur upload WordPress Media.")

    curr_images = prod.get('images', [])
    updated_images = []
    replaced = False
    for i, img in enumerate(curr_images):
        is_target = (
            (req.image_index is not None and i == req.image_index)
            or img.get('src') == req.image_url
            or img.get('src', '').split('/')[-1] == req.image_url.split('/')[-1]
        )
        if is_target and not replaced:
            updated_images.append({'id': mid})
            replaced = True
        else:
            updated_images.append({'id': img['id']})

    if not replaced:
        updated_images.append({'id': mid})

    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json={'images': updated_images}, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()
    log_qa_event('WHITEN_STUDIO_HD', {
        'pid': req.pid,
        'sku': sku,
        'old_url': req.image_url,
        'new_url': murl,
        'media_id': mid
    })

    return {
        'success': True,
        'message': 'Fond gris converti en blanc studio HD sans flou !',
        'media_id': mid,
        'new_image_url': murl,
        'images': updated_prod.get('images', [])
    }

class SendToAnomaliesRequest(BaseModel):
    pid: int
    sku: str
    family: str
    reason: str
    details: Optional[str] = ''

@app.post('/api/qa/send_to_anomalies')
def api_send_to_anomalies(req: SendToAnomaliesRequest):
    # 1. Set product to draft in WooCommerce
    try:
        requests.put(f"{WC_URL}/products/{req.pid}", auth=AUTH, json={'status': 'draft'}, timeout=15, verify=False)
    except Exception as e:
        print(f"Error drafting product #{req.pid}: {e}")

    # 2. Update caisse_anomalies.json
    j_path = os.path.join(script_dir, 'frontend', 'public', 'caisse_anomalies.json')
    anomalies = []
    if os.path.exists(j_path):
        with open(j_path, 'r', encoding='utf-8') as f:
            try:
                anomalies = json.load(f)
            except Exception:
                pass

    found = False
    for a in anomalies:
        if a.get('sku') == req.sku:
            a['diagnostic'] = req.reason
            a['details'] = req.details
            a['status'] = 'MASQUE DU SITE (DRAFT) - SIGNALE PAR QA'
            found = True
            break

    if not found:
        anomalies.append({
            'sku': req.sku,
            'family': req.family or 'Hoodies',
            'diagnostic': req.reason,
            'details': req.details,
            'status': 'MASQUE DU SITE (DRAFT) - SIGNALE PAR QA',
            'action': 'Reclasser dans la bonne famille GestCaisse.'
        })

    with open(j_path, 'w', encoding='utf-8') as f:
        json.dump(anomalies, f, indent=2, ensure_ascii=False)

    # 3. Append to @CAISSE_ERRORS.txt
    err_file = os.path.join(script_dir, '@CAISSE_ERRORS.txt')
    try:
        with open(err_file, 'a', encoding='utf-8') as f:
            f.write(f"\nArticle SKU: {req.sku}\n")
            f.write(f"   - Famille Caisse : {req.family} ❌ (SIGNALE PAR ADMIN QA)\n")
            f.write(f"   - Diagnostic     : {req.reason}\n")
            f.write(f"   - Details        : {req.details}\n")
            f.write(f"   - Statut Site    : MASQUE DU SITE (DRAFT)\n")
            f.write(f"   - Action Caisse  : Reclasser dans la bonne famille GestCaisse.\n")
    except Exception:
        pass

    log_qa_event('SENT_TO_ANOMALIES', {
        'pid': req.pid,
        'sku': req.sku,
        'family': req.family,
        'reason': req.reason
    })

    return {
        'success': True,
        'message': f"Article {req.sku} envoyé aux anomalies et masqué du site !",
        'anomalies_count': len(anomalies)
    }

class RejectImageRequest(BaseModel):
    pid: Optional[int] = None
    sku: str
    image_url: str
    comment: Optional[str] = ''

@app.post('/api/qa/reject_image')
def reject_image(req: RejectImageRequest):
    log_qa_event('REJECT_IMAGE_NOK', {
        'pid': req.pid,
        'sku': req.sku,
        'image_url': req.image_url,
        'comment': req.comment
    })
    return {'success': True, 'message': 'Feedback NOK enregistre'}

class DeleteImageRequest(BaseModel):
    pid: int
    image_index: Optional[int] = None
    image_id: Optional[int] = None
    image_url: Optional[str] = None
    reason: Optional[str] = 'Suppression utilisateur'

@app.post('/api/qa/delete_image')
def delete_image(req: DeleteImageRequest):
    pr = requests.get(f'{WC_URL}/products/{req.pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    
    prod = pr.json()
    images = prod.get('images', [])
    
    if req.image_index is not None and 0 <= req.image_index < len(images):
        filtered_images = [{'id': img['id']} for i, img in enumerate(images) if i != req.image_index]
    else:
        filtered_images = []
        for img in images:
            if req.image_id and img.get('id') == req.image_id:
                continue
            if req.image_url:
                target = req.image_url.split('/')[-1]
                if target in img.get('src', ''):
                    continue
            filtered_images.append({'id': img['id']})

    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json={'images': filtered_images}, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()
    log_qa_event('DELETE_IMAGE', {
        'pid': req.pid,
        'image_index': req.image_index,
        'image_id': req.image_id,
        'image_url': req.image_url,
        'reason': req.reason
    })

    return {
        'success': True,
        'message': 'Image supprimee avec succes !',
        'images': updated_prod.get('images', [])
    }

class ReorderImagesRequest(BaseModel):
    pid: int
    image_urls: List[str]

@app.post('/api/qa/reorder_images')
def reorder_images(req: ReorderImagesRequest):
    pr = requests.get(f'{WC_URL}/products/{req.pid}', auth=AUTH, timeout=15, verify=False)
    if pr.status_code != 200:
        raise HTTPException(status_code=404, detail='Produit WooCommerce introuvable.')
    
    prod = pr.json()
    curr_images = prod.get('images', [])
    
    url_map = {}
    for img in curr_images:
        url_map[img.get('src')] = img
        fn = img.get('src', '').split('/')[-1]
        url_map[fn] = img

    ordered_images = []
    seen_ids = set()
    for u in req.image_urls:
        fn = u.split('/')[-1]
        matched = url_map.get(u) or url_map.get(fn)
        if matched and matched['id'] not in seen_ids:
            ordered_images.append({'id': matched['id']})
            seen_ids.add(matched['id'])

    for img in curr_images:
        if img['id'] not in seen_ids:
            ordered_images.append({'id': img['id']})
            seen_ids.add(img['id'])

    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json={'images': ordered_images}, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()
    log_qa_event('REORDER_IMAGES', {
        'pid': req.pid,
        'new_order_ids': [img['id'] for img in ordered_images]
    })

    return {
        'success': True,
        'message': 'Ordre des images mis a jour avec succes !',
        'images': updated_prod.get('images', [])
    }


class UpdateDetailsRequest(BaseModel):
    pid: int
    name: Optional[str] = None
    price: Optional[str] = None

@app.post('/api/qa/update_product_details')
def update_product_details(req: UpdateDetailsRequest):
    payload = {}
    if req.name and req.name.strip():
        payload['name'] = req.name.strip()
    if req.price and req.price.strip():
        # clean price to float/str
        clean_p = re.sub(r'[^0-9.]', '', req.price.strip())
        if clean_p:
            payload['regular_price'] = clean_p

    if not payload:
        raise HTTPException(status_code=400, detail='Aucune donnee a mettre a jour.')

    up_res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json=payload, timeout=20, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail='Erreur mise a jour WooCommerce.')

    updated_prod = up_res.json()
    log_qa_event('UPDATE_PRODUCT_DETAILS', {
        'pid': req.pid,
        'updated_fields': payload
    })

    return {
        'success': True,
        'message': 'Titre et prix mis a jour avec succes !',
        'name': updated_prod.get('name'),
        'price': updated_prod.get('price') or updated_prod.get('regular_price')
    }

def save_barcode_to_caisse_map(sku: str, barcode: str):
    if not barcode or not sku:
        return
    bc = str(barcode).strip()
    if not bc:
        return
    map_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend", "public", "caisse_barcodes.json")
    try:
        data = {}
        if os.path.exists(map_path):
            with open(map_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        clean_sku = str(sku).strip().upper()
        norm_sku = re.sub(r'[^A-Z0-9]', '', clean_sku)
        keys = set([clean_sku, norm_sku, clean_sku.replace('-', ' '), clean_sku.replace(' ', '-'), clean_sku.replace('_', '-')])
        for k in keys:
            if k:
                if k not in data:
                    data[k] = []
                if bc not in data[k]:
                    data[k].insert(0, bc)
        with open(map_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving to caisse_barcodes.json: {e}")

class UpdateBarcodeRequest(BaseModel):
    pid: int
    sku: str
    barcode: str

@app.post('/api/qa/update_barcode')
def update_barcode(req: UpdateBarcodeRequest):
    clean_bc = req.barcode.strip()
    clean_sku = req.sku.strip().upper()
    if not clean_bc:
        raise HTTPException(status_code=400, detail="Le code-barres ne peut pas être vide.")

    meta_payload = {
        'meta_data': [
            {'key': '_barcode', 'value': clean_bc},
            {'key': '_gestcaisse_barcode', 'value': clean_bc}
        ]
    }
    res = requests.put(f'{WC_URL}/products/{req.pid}', auth=AUTH, json=meta_payload, timeout=20, verify=False)
    if res.status_code != 200:
        raise HTTPException(status_code=500, detail=f'Erreur WooCommerce: {res.text}')

    save_barcode_to_caisse_map(clean_sku, clean_bc)
    log_qa_event('UPDATE_BARCODE', {
        'pid': req.pid,
        'sku': clean_sku,
        'barcode': clean_bc
    })

    return {
        'success': True,
        'message': f'Code-barres "{clean_bc}" enregistré avec succès !',
        'barcode': clean_bc,
        'barcodes': [clean_bc]
    }

class CreateModelRequest(BaseModel):
    name: str
    sku: str
    category_id: int
    price: float
    barcode: Optional[str] = None
    sizes: list[str] = []
    image_url: Optional[str] = None
    media_id: Optional[int] = None
    status: str = 'publish'

@app.post('/api/qa/create_model')
def create_model(req: CreateModelRequest):
    if not req.name or not req.name.strip():
        raise HTTPException(status_code=400, detail='Le nom du modèle est obligatoire.')
    if not req.sku or not req.sku.strip():
        raise HTTPException(status_code=400, detail='Le SKU / Référence est obligatoire.')

    clean_sku = req.sku.strip().upper()
    clean_name = req.name.strip()
    clean_price = str(round(float(req.price), 2))

    images_payload = []
    if req.media_id:
        images_payload.append({'id': req.media_id})
    elif req.image_url and req.image_url.strip():
        img_url = req.image_url.strip()
        try:
            img_bytes = robust_download_image(img_url)
            if img_bytes:
                slug = re.sub(r'[^a-zA-Z0-9]', '_', clean_sku).lower()
                mid, murl = upload_wp_media(img_bytes, f'bb_model_{slug}_{int(time.time())}.jpg', clean_name)
                if mid:
                    images_payload.append({'id': mid})
                else:
                    images_payload.append({'src': img_url})
            else:
                images_payload.append({'src': img_url})
        except Exception:
            images_payload.append({'src': img_url})

    payload = {
        'name': clean_name,
        'type': 'simple',
        'status': req.status,
        'regular_price': clean_price,
        'sku': clean_sku,
        'categories': [{'id': req.category_id}],
    }

    if req.barcode and req.barcode.strip():
        clean_bc = req.barcode.strip()
        payload['meta_data'] = [
            {'key': '_barcode', 'value': clean_bc},
            {'key': '_gestcaisse_barcode', 'value': clean_bc}
        ]
        save_barcode_to_caisse_map(clean_sku, clean_bc)

    if images_payload:
        payload['images'] = images_payload

    if req.sizes:
        payload['attributes'] = [
            {
                'name': 'Size',
                'visible': True,
                'options': [str(s).strip() for s in req.sizes if str(s).strip()]
            }
        ]

    res = requests.post(f'{WC_URL}/products', auth=AUTH, json=payload, timeout=25, verify=False)
    if res.status_code not in [200, 201]:
        err_data = {}
        try:
            err_data = res.json()
        except Exception:
            pass

        # Handle duplicated SKU: automatically update the existing product instead of crashing
        existing_pid = err_data.get('data', {}).get('resource_id')
        if not existing_pid and err_data.get('code') == 'product_invalid_sku':
            try:
                lookup = requests.get(f'{WC_URL}/products?sku={clean_sku}', auth=AUTH, timeout=15, verify=False)
                if lookup.ok and lookup.json():
                    existing_pid = lookup.json()[0]['id']
            except Exception:
                pass

        if existing_pid:
            update_payload = payload.copy()
            # If no new images provided, preserve existing images
            if not images_payload:
                update_payload.pop('images', None)

            update_res = requests.put(f'{WC_URL}/products/{existing_pid}', auth=AUTH, json=update_payload, timeout=25, verify=False)
            if update_res.ok:
                prod_data = update_res.json()
                log_qa_event('UPDATE_EXISTING_MODEL', {
                    'pid': existing_pid,
                    'sku': clean_sku,
                    'name': clean_name,
                    'price': clean_price,
                    'status': req.status
                })
                return {
                    'success': True,
                    'updated': True,
                    'message': f'Le modèle "{clean_sku}" existe déjà (ID: {existing_pid}) : il a été mis à jour avec succès !',
                    'product': prod_data
                }

        err_msg = err_data.get('message', res.text)
        if 'duplicated SKU' in err_msg or err_data.get('code') == 'product_invalid_sku':
            raise HTTPException(status_code=400, detail=f'Ce SKU "{clean_sku}" existe déjà dans WooCommerce.')
        raise HTTPException(status_code=500, detail=f'Erreur WooCommerce: {err_msg}')

    prod_data = res.json()
    log_qa_event('CREATE_MODEL', {
        'pid': prod_data.get('id'),
        'sku': clean_sku,
        'name': clean_name,
        'price': clean_price,
        'status': req.status
    })

    return {
        'success': True,
        'message': f'Modèle "{clean_name}" créé avec succès !',
        'product': prod_data
    }

class MergeProductsRequest(BaseModel):
    target_pid: int
    source_pid: int
    target_sku: str
    source_sku: str
    chosen_price: Optional[float] = None
    chosen_title: Optional[str] = None
    keep_source_photos: Optional[bool] = None
    photo_choice: Optional[str] = 'target'  # 'target' | 'both' | 'source'

def find_stock_and_sizes_in_map(sku: str, stock_map: dict):
    clean = re.sub(r'[^A-Z0-9]', '', str(sku).upper())
    sizes = {}
    matched = False
    for k, v in stock_map.items():
        k_clean = re.sub(r'[^A-Z0-9]', '', str(k).upper())
        if k_clean == clean or (clean and k_clean.startswith(clean)):
            matched = True
            if isinstance(v, dict):
                for sz, q in v.get('sizes', {}).items():
                    if sz:
                        sizes[sz] = (sizes.get(sz, 0.0) or 0.0) + float(q or 0.0)
    total = sum(sizes.values()) if sizes else 0.0
    if not matched:
        entry = stock_map.get(sku) or stock_map.get(sku.upper())
        if isinstance(entry, dict):
            total = float(entry.get('total_qty', 0) or 0.0)
            sizes = dict(entry.get('sizes', {}))
    return total, sizes

@app.post('/api/qa/merge_products')
def api_merge_products(req: MergeProductsRequest):
    if req.target_pid == req.source_pid:
        raise HTTPException(status_code=400, detail="Impossible de fusionner un produit avec lui-même.")

    # 1. Fetch both products from WooCommerce
    r_target = requests.get(f"{WC_URL}/products/{req.target_pid}", auth=AUTH, timeout=15, verify=False)
    if r_target.status_code != 200:
        raise HTTPException(status_code=404, detail=f"Produit cible #{req.target_pid} introuvable.")
    p_target = r_target.json()

    r_source = requests.get(f"{WC_URL}/products/{req.source_pid}", auth=AUTH, timeout=15, verify=False)
    if r_source.status_code != 200:
        raise HTTPException(status_code=404, detail=f"Produit source #{req.source_pid} introuvable.")
    p_source = r_source.json()

    # 2. Determine photo strategy
    # photo_choice can be 'target', 'source', or 'both'
    photo_mode = req.photo_choice or ('both' if req.keep_source_photos is True else 'target')
    final_images = []
    seen_imgs = set()

    if photo_mode in ['target', 'both']:
        for img in p_target.get('images', []):
            src = img.get('src')
            if src and src not in seen_imgs:
                seen_imgs.add(src)
                final_images.append({'id': img['id']})

    if photo_mode in ['source', 'both']:
        for img in p_source.get('images', []):
            src = img.get('src')
            if src and src not in seen_imgs:
                seen_imgs.add(src)
                final_images.append({'id': img['id']})

    if not final_images and p_target.get('images'):
        final_images = [{'id': img['id']} for img in p_target.get('images', [])]

    # 3. Combine Barcodes
    target_bcs = []
    for m in p_target.get('meta_data', []):
        if m.get('key') in ['_gestcaisse_barcodes', '_gestcaisse_barcode', '_barcode'] and m.get('value'):
            for b in str(m['value']).split(','):
                b_str = b.strip()
                if b_str and b_str not in target_bcs:
                    target_bcs.append(b_str)

    source_bcs = []
    for m in p_source.get('meta_data', []):
        if m.get('key') in ['_gestcaisse_barcodes', '_gestcaisse_barcode', '_barcode'] and m.get('value'):
            for b in str(m['value']).split(','):
                b_str = b.strip()
                if b_str and b_str not in source_bcs:
                    source_bcs.append(b_str)

    # Load local mapping files early
    map_p = os.path.join(script_dir, 'frontend', 'public', 'caisse_sku_map.json')
    stock_p = os.path.join(script_dir, 'frontend', 'public', 'caisse_stock.json')
    barcodes_p = os.path.join(script_dir, 'frontend', 'public', 'caisse_barcodes.json')

    sku_map = json.load(open(map_p, 'r', encoding='utf-8')) if os.path.exists(map_p) else {}
    stock_map = json.load(open(stock_p, 'r', encoding='utf-8')) if os.path.exists(stock_p) else {}
    barcodes_map = json.load(open(barcodes_p, 'r', encoding='utf-8')) if os.path.exists(barcodes_p) else {}

    for bc in (barcodes_map.get(req.target_sku, []) or barcodes_map.get(req.target_sku.upper(), []) or []):
        if bc and bc not in target_bcs:
            target_bcs.append(bc)
    for bc in (barcodes_map.get(req.source_sku, []) or barcodes_map.get(req.source_sku.upper(), []) or []):
        if bc and bc not in source_bcs:
            source_bcs.append(bc)

    all_barcodes = []
    for bc in (target_bcs + source_bcs):
        if bc and bc not in all_barcodes:
            all_barcodes.append(bc)

    # 4. Combine SKUs
    t_sku_clean = str(p_target.get('sku') or req.target_sku).strip()
    s_sku_clean = str(p_source.get('sku') or req.source_sku).strip()
    all_parent_skus = []
    for s in [t_sku_clean, s_sku_clean]:
        if s and s not in all_parent_skus:
            all_parent_skus.append(s)

    # 5. Combine Stock & Sizes
    t_stk_qty, t_stk_sizes = find_stock_and_sizes_in_map(req.target_sku, stock_map)
    s_stk_qty, s_stk_sizes = find_stock_and_sizes_in_map(req.source_sku, stock_map)

    merged_sizes = {}
    for sz, q in t_stk_sizes.items():
        if sz:
            merged_sizes[sz] = (merged_sizes.get(sz, 0.0) or 0.0) + float(q or 0.0)
    for sz, q in s_stk_sizes.items():
        if sz:
            merged_sizes[sz] = (merged_sizes.get(sz, 0.0) or 0.0) + float(q or 0.0)

    merged_total = sum(merged_sizes.values()) if merged_sizes else (t_stk_qty + s_stk_qty)
    if merged_total <= 0:
        merged_total = 2.0

    # Collect size options for WooCommerce attributes
    t_size_opts = []
    for a in p_target.get('attributes', []):
        if 'taille' in a.get('name', '').lower() or 'size' in a.get('name', '').lower():
            t_size_opts.extend(a.get('options', []))
    s_size_opts = []
    for a in p_source.get('attributes', []):
        if 'taille' in a.get('name', '').lower() or 'size' in a.get('name', '').lower():
            s_size_opts.extend(a.get('options', []))

    all_size_options = []
    for sz in (list(merged_sizes.keys()) + t_size_opts + s_size_opts):
        sz_clean = str(sz).strip()
        if sz_clean and sz_clean not in all_size_options:
            all_size_options.append(sz_clean)

    # 6. Build WooCommerce update payload for target
    target_payload = {
        'images': final_images,
        'meta_data': [
            {'key': '_barcode', 'value': all_barcodes[0] if all_barcodes else ''},
            {'key': '_gestcaisse_barcode', 'value': all_barcodes[0] if all_barcodes else ''},
            {'key': '_gestcaisse_barcodes', 'value': ', '.join(all_barcodes)},
            {'key': '_merged_skus', 'value': ', '.join(all_parent_skus)}
        ]
    }
    if all_size_options:
        target_payload['attributes'] = [{
            'name': 'Taille',
            'visible': True,
            'variation': False,
            'options': all_size_options
        }]
    if req.chosen_price is not None and req.chosen_price > 0:
        target_payload['regular_price'] = str(req.chosen_price)
    if req.chosen_title and req.chosen_title.strip():
        target_payload['name'] = req.chosen_title.strip()

    up_res = requests.put(f"{WC_URL}/products/{req.target_pid}", auth=AUTH, json=target_payload, timeout=25, verify=False)
    if up_res.status_code != 200:
        raise HTTPException(status_code=500, detail="Erreur lors de la mise à jour du produit cible dans WooCommerce.")
    updated_target = up_res.json()

    # 7. Trash / remove source product from WooCommerce
    try:
        requests.delete(f"{WC_URL}/products/{req.source_pid}?force=true", auth=AUTH, timeout=20, verify=False)
    except Exception as e:
        print(f"Warning: error deleting source product {req.source_pid}: {e}")

    # 8. Update local caisse mapping files
    try:
        t_canonical = sku_map.get(req.target_sku, {}).get('canonical_parent') or req.target_sku
        t_info = sku_map.get(t_canonical, {
            'canonical_parent': t_canonical,
            'all_parent_skus': all_parent_skus,
            'sizes': {},
            'all_barcodes': all_barcodes
        })

        s_info = sku_map.get(req.source_sku, {})

        # Merge sizes info in sku_map
        for sz, sz_data in s_info.get('sizes', {}).items():
            if sz in t_info.get('sizes', {}):
                t_info['sizes'][sz]['stock'] = (t_info['sizes'][sz].get('stock', 0) or 0) + (sz_data.get('stock', 0) or 0)
            else:
                t_info['sizes'][sz] = sz_data

        t_info['all_parent_skus'] = all_parent_skus
        t_info['all_barcodes'] = all_barcodes

        # Map all aliases to target
        alias_keys = [req.target_sku, req.source_sku]
        alias_keys.extend(re.split(r'[-\s_]+', req.source_sku))
        alias_keys.extend(re.split(r'[-\s_]+', req.target_sku))
        alias_keys.append(re.sub(r'[-\s_]+', ' ', req.source_sku).strip())
        alias_keys.append(re.sub(r'[-\s_]+', '-', req.source_sku).strip())
        alias_keys.append(re.sub(r'[-\s_]+', '', req.source_sku).strip())
        alias_keys.append(re.sub(r'[-\s_]+', ' ', req.target_sku).strip())
        alias_keys.append(re.sub(r'[-\s_]+', '-', req.target_sku).strip())
        alias_keys.append(re.sub(r'[-\s_]+', '', req.target_sku).strip())

        stock_entry = {
            'total_qty': merged_total,
            'sizes': merged_sizes
        }

        for ak in set(alias_keys):
            if ak and len(ak) >= 2:
                sku_map[ak] = t_info
                sku_map[ak.upper()] = t_info
                sku_map[ak.lower()] = t_info

                stock_map[ak] = stock_entry
                stock_map[ak.upper()] = stock_entry
                stock_map[ak.lower()] = stock_entry

                barcodes_map[ak] = all_barcodes
                barcodes_map[ak.upper()] = all_barcodes
                barcodes_map[ak.lower()] = all_barcodes

        # Save files
        with open(map_p, 'w', encoding='utf-8') as f:
            json.dump(sku_map, f, ensure_ascii=False, indent=2)
        with open(stock_p, 'w', encoding='utf-8') as f:
            json.dump(stock_map, f, ensure_ascii=False, indent=2)
        with open(barcodes_p, 'w', encoding='utf-8') as f:
            json.dump(barcodes_map, f, ensure_ascii=False, indent=2)

    except Exception as e:
        print(f"Warning: error updating local caisse maps: {e}")

    log_qa_event('MERGE_PRODUCTS', {
        'target_pid': req.target_pid,
        'source_pid': req.source_pid,
        'target_sku': req.target_sku,
        'source_sku': req.source_sku,
        'chosen_price': req.chosen_price,
        'photo_mode': photo_mode,
        'final_images_count': len(final_images),
        'merged_stock': merged_total,
        'all_barcodes': all_barcodes,
        'all_skus': all_parent_skus
    })

    return {
        'success': True,
        'message': f'Fusion réussie ! Le modèle maître "{req.target_sku}" regroupe désormais les 2 articles ({merged_total} pcs, {len(all_barcodes)} codes-barres).',
        'product': updated_target,
        'all_barcodes': all_barcodes,
        'all_skus': all_parent_skus,
        'merged_stock': merged_total,
        'merged_sizes': merged_sizes,
        'images': [img.get('src') for img in updated_target.get('images', [])]
    }

@app.post('/api/qa/upload_media_only')
def upload_media_only(file: UploadFile = File(...)):
    raw = file.file.read()
    if len(raw) < 1000:
        raise HTTPException(status_code=400, detail='Fichier image invalide ou trop petit.')
    try:
        pil_img = Image.open(BytesIO(raw))
        sq_img = fit_on_square_canvas(pil_img, target_size=1200, padding_ratio=0.86)
        out = BytesIO()
        sq_img.save(out, format='JPEG', quality=92, optimize=True)
        img_bytes = out.getvalue()
    except Exception:
        img_bytes = raw
    fname = f'manual_model_{int(time.time())}.jpg'
    mid, murl = upload_wp_media(img_bytes, fname, fname)
    if not mid:
        raise HTTPException(status_code=500, detail='Erreur upload WordPress Media.')
    return {'success': True, 'media_id': mid, 'url': murl}

@app.get('/api/qa/dataset')
def get_dataset():
    if os.path.exists(DATASET_FILE):
        with open(DATASET_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

# --- SMARTBASE SYNC & ARRIVAGE ENDPOINTS ---
@app.post('/api/smartbase/sync')
def smartbase_sync_endpoint():
    try:
        from tools.auto_sync_and_deploy_all import sync_all_wc_stock_and_sizes, scrape_and_deploy_new_models
        from tools.sync_smartbase_engine import run_smartbase_sync
        
        # 1. Sync stock & sizes (Rupture -> Draft, En Stock -> Publish, Tailles ajustees)
        sync_all_wc_stock_and_sizes()
        # 2. Scrape et publication automatique des nouveaux modeles
        scrape_and_deploy_new_models()
        # 3. Export Excel officiel et mise a jour JSONs
        res = run_smartbase_sync(export_excel=True, update_caisse_json=True, baseline_update=True)
        return res
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erreur synchronisation SmartBase: {str(e)}")

@app.get('/api/smartbase/download_excel')
def smartbase_download_excel(filename: Optional[str] = None):
    from fastapi.responses import FileResponse
    rep_dir = os.path.join(script_dir, 'Rapports_Arrivages')
    target_file = None
    if filename:
        clean_name = os.path.basename(filename)
        candidate = os.path.join(rep_dir, clean_name)
        if os.path.exists(candidate):
            target_file = candidate
    if not target_file:
        latest = os.path.join(rep_dir, 'DERNIER_ARRIVAGE.xlsx')
        if os.path.exists(latest):
            target_file = latest
    if not target_file:
        # Check root for recent excel
        root_cand = os.path.join(script_dir, 'RAPPORT_SNEAKERS_NOUVEAUX_STOCK_GESTCAISSE.xlsx')
        if os.path.exists(root_cand):
            target_file = root_cand
    if not target_file or not os.path.exists(target_file):
        raise HTTPException(status_code=404, detail="Aucun rapport Excel d'arrivage trouvé.")
    return FileResponse(
        target_file,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        filename=os.path.basename(target_file)
    )

# --- GOOGLE LENS CAMERA & MULTI-ANGLE ENDPOINT ---
SERPAPI_KEYS_POOL = [
    'c14911235b892dc548b9c1caa851eb5f05cace7c66b315ae136ca021cb6546c9', # 250 requests (primary)
    '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685', # backup (27 left)
    '0fa657dff217b51f798ed3faaa7b6c0bc8d95fd899b2a302e240a02d41f8d258'  # backup
]

def query_serpapi_pool(params: dict) -> dict | None:
    for k in SERPAPI_KEYS_POOL:
        p = dict(params)
        p['api_key'] = k
        try:
            r = requests.get('https://serpapi.com/search', params=p, timeout=25)
            if r.status_code == 200:
                return r.json()
            elif r.status_code == 429:
                continue
        except Exception:
            continue
    return None

def detect_angle_label(text: str, index: int = 0) -> str:
    t = text.lower()
    if any(w in t for w in ['back', 'rear', 'dos', 'arriere', 'arrière']):
        return 'Vue Dos'
    elif any(w in t for w in ['model', 'porte', 'portee', 'portée', 'onfeet', 'mannequin', 'look']):
        return 'Vue Portée'
    elif any(w in t for w in ['sole', 'outsole', 'bottom', 'semelle']):
        return 'Semelle (Sole)'
    elif any(w in t for w in ['heel', 'talon']):
        return 'Talon (Heel)'
    elif any(w in t for w in ['top', 'overhead', 'laces', 'tongue', 'dessus', 'hood', 'capuche']):
        return 'Vue Dessus'
    elif any(w in t for w in ['medial', 'inside', 'inner', 'interieur', 'intérieur']):
        return 'Profil Intérieur'
    elif any(w in t for w in ['lateral', 'profile', 'side', 'profil', 'exterieur', 'extérieur']):
        return 'Profil Extérieur'
    elif any(w in t for w in ['3/4', '34', 'quarter', 'pair']):
        return 'Vue 3/4 Face'
    elif any(w in t for w in ['detail', 'zoom', 'close', 'logo', 'zipper', 'texture', 'pocket']):
        return 'Vue Détail'
    elif any(w in t for w in ['front', 'face', 'flat']):
        return 'Vue Face'
    
    cycle = ['Vue Face', 'Vue Dos', 'Vue 3/4 Face', 'Vue Portée', 'Vue Détail', 'Profil Extérieur', 'Vue Zoom', 'Vue Dessus']
    return cycle[index % len(cycle)]

def is_valid_store_url(url: str) -> bool:
    if not url: return False
    u = url.lower()
    bad = ['amazon.', 'ebay.', 'walmart.', 'aliexpress.', 'temu.', 'shein.', 'instagram.', 'facebook.', 'pinterest.', 'tiktok.', 'twitter.', 'x.com', 'youtube.', 'reddit.', 'linkedin.']
    return not any(b in u for b in bad)

def scrape_store_page_images(page_url: str, source_name: str = "Store") -> list:
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7'
    }
    html = ""
    try:
        r = requests.get(page_url, headers=headers, timeout=7, verify=False)
        if r.status_code == 200 and len(r.text) > 2500:
            html = r.text
    except Exception:
        pass

    if not html:
        try:
            s_url = f"http://api.scraperapi.com?api_key={SCRAPER_KEY}&url={page_url}"
            r = requests.get(s_url, timeout=12)
            if r.status_code == 200 and len(r.text) > 2500:
                html = r.text
        except Exception:
            pass

    if not html:
        return []

    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    raw_candidates = []

    # 1. JSON-LD Schema
    for s in soup.find_all('script', type='application/ld+json'):
        try:
            raw_t = s.string or ""
            data = json.loads(raw_t)
            objs = data if isinstance(data, list) else [data]
            for o in objs:
                if isinstance(o, dict):
                    imgs = o.get('image')
                    if isinstance(imgs, list):
                        for im in imgs:
                            if isinstance(im, str) and im.startswith('http'):
                                raw_candidates.append(im)
                            elif isinstance(im, dict) and im.get('contentUrl'):
                                raw_candidates.append(im.get('contentUrl'))
                    elif isinstance(imgs, str) and imgs.startswith('http'):
                        raw_candidates.append(imgs)
        except Exception:
            pass

    # 2. OpenGraph / Twitter meta
    for m in soup.find_all('meta'):
        prop = m.get('property') or m.get('name') or ''
        if prop in ['og:image', 'og:image:secure_url', 'twitter:image']:
            c = m.get('content')
            if c and c.startswith('http'):
                raw_candidates.append(c)

    # 3. HTML <img> tags
    for img in soup.find_all('img'):
        src = (img.get('data-zoom-image') or img.get('data-large-image') or 
               img.get('data-original') or img.get('data-src') or img.get('src') or '')
        if src:
            if src.startswith('//'): src = 'https:' + src
            if src.startswith('http'): raw_candidates.append(src)

    # 4. Picture source srcset
    for source in soup.find_all('source'):
        srcset = source.get('srcset')
        if srcset:
            parts = [p.strip().split(' ')[0] for p in srcset.split(',') if p.strip()]
            for p in parts:
                if p.startswith('//'): p = 'https:' + p
                if p.startswith('http'): raw_candidates.append(p)

    # 5. Regex scan HTML for known CDNs (Unisport, Foot-Store, R-GOL, Nike, StockX, Shopify, Amazon, etc.)
    cdn_matches = re.findall(r'https?://[^\s"\'<>\\]+\.(?:jpg|jpeg|png|webp)', html, re.I)
    for c_url in cdn_matches:
        c_lower = c_url.lower()
        if any(token in c_lower for token in [
            'thumblr.uniid.it/product', 'cdn.blazimg.com', 'gfx.r-gol.com',
            'mosaic', 'static.nike.com/a/images', 'images.stockx.com',
            'image.goat.com', 'm.media-amazon.com/images/i', 'cdn.shopify.com',
            'voetbalshop', 'foot-store', 'asphaltgold', 'footdistrict', 'kickscrew'
        ]):
            raw_candidates.append(c_url)

    # Filter out trash assets, tracking pixels & SVGs/GIFs
    bad_keywords = ['.svg', '.gif', '.ico', 'logo', 'icon', 'badge', 'banner', 'avatar', 'payment', 'flag', '1x1', 'loader', 'star', 'sprite', 'tracker', 'button', 'country', 'commons', 'fls-na', 'uedata', 'pixel', 'advertisement']
    
    clean_list = []
    seen = set()

    for u in raw_candidates:
        u_lower = u.lower()
        if any(b in u_lower for b in bad_keywords):
            continue
        base = u.split('?')[0].split('/')[-1].split('.')[0].lower()
        if len(base) < 6:
            continue
        
        # Boost CDN resolution to ultra HD studio quality
        mod_url = u
        if 'thumblr.uniid.it' in mod_url:
            mod_url = re.sub(r'width=\d+', 'width=3840', mod_url)
        elif 'static.nike.com' in mod_url:
            mod_url = re.sub(r't_[A-Za-z0-9_]+', 't_PDP_1728_v1', mod_url)
        elif 'cdn.shopify.com' in mod_url:
            mod_url = re.sub(r'_\d+x\d+\.', '.', mod_url)

        if base not in seen:
            seen.add(base)
            clean_list.append((mod_url, source_name))

    return clean_list

@app.post('/api/qa/lens_scan')
def lens_scan(file: UploadFile = File(...)):
    raw = file.file.read()
    if len(raw) < 500:
        raise HTTPException(status_code=400, detail='Fichier image invalide ou vide.')

    try:
        pil_img = Image.open(BytesIO(raw))
        if pil_img.mode != 'RGB':
            pil_img = pil_img.convert('RGB')
        pil_img.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
        out = BytesIO()
        pil_img.save(out, format='JPEG', quality=88, optimize=True)
        img_bytes = out.getvalue()
    except Exception:
        img_bytes = raw

    fname = f"lens_scan_{int(time.time())}.jpg"
    mid, public_url = upload_wp_media(img_bytes, fname, fname)
    if not public_url:
        raise HTTPException(status_code=500, detail="Impossible d'héberger l'image pour l'analyse Lens.")

    try:
        lens_data = query_serpapi_pool({'engine': 'google_lens', 'url': public_url})
        if not lens_data:
            raise HTTPException(status_code=500, detail="Erreur de connexion à Google Lens (SerpApi).")

        matches = lens_data.get('visual_matches', [])
        detected_title = ""
        detected_sku = ""

        for m in matches[:10]:
            title = m.get('title', '').strip()
            if not title:
                continue
            m_nike = re.search(r'\b([A-Z0-9]{2}\d{4}[-\s]\d{3})\b', title, re.I)
            m_ua = re.search(r'\b(600\d{4}[-\s]\d{3}|13\d{5}[-\s]\d{3})\b', title, re.I)
            m_generic = re.search(r'\b([A-Z]{1,3}\d{4,6}[-\s]\d{2,4})\b', title, re.I)

            found_sku = None
            if m_nike:
                found_sku = m_nike.group(1).replace(' ', '-')
            elif m_ua:
                found_sku = m_ua.group(1).replace('-', ' ')
            elif m_generic:
                found_sku = m_generic.group(1)

            if found_sku and not detected_sku:
                detected_sku = found_sku
                detected_title = title
                break
            elif not detected_title:
                detected_title = title

        if not detected_title and matches:
            detected_title = matches[0].get('title', 'Produit Détecté')

        clean_title = re.sub(r'\s*\|\s*.*$', '', detected_title)
        clean_title = re.sub(r'\s*-\s*(StockX|GOAT|Nike|Foot Locker|JD Sports).*$', '', clean_title, flags=re.I).strip()
        detected_brand = infer_brand(detected_sku or clean_title)

        candidates = []

        # 1. Exact Style Code Query: If SKU detected, get 100% exact-colorway official studio images (Nike, KicksCrew, FlightClub, KeeShoes, StockX, GOAT)
        if detected_sku:
            try:
                exact_sku_query = f"{detected_brand} {detected_sku}".strip()
                res_sku = query_serpapi_pool({'engine': 'google_images', 'q': exact_sku_query, 'ijn': '0'})
                if res_sku and 'images_results' in res_sku:
                    for it in res_sku['images_results']:
                        u = it.get('original')
                        if not u or not u.startswith('http'):
                            continue
                        u_l = u.lower()
                        if any(b in u_l for b in ['amazon.', 'ebay.', 'walmart.', 'aliexpress.', 'facebook.', 'instagram.', '.gif', '.svg', 'banner', 'logo', 'icon', 'badge', 'loader', 'pixel']):
                            continue
                        candidates.append({
                            'url': u,
                            'title': it.get('title', '') or clean_title,
                            'source': it.get('source', '') or 'Official Studio'
                        })
            except Exception as e:
                print(f"Error querying exact SKU images: {e}")

        # 2. Identify top distinct store product pages from exact visual matches (excluding Amazon/eBay/social)
        store_targets = []
        seen_domains = set()
        from urllib.parse import urlparse
        for m in matches:
            link = m.get('link', '')
            if not is_valid_store_url(link):
                continue
            try:
                domain = urlparse(link).netloc.lower()
                domain_clean = re.sub(r'^www\.', '', domain)
                if domain_clean not in seen_domains:
                    seen_domains.add(domain_clean)
                    src_name = m.get('source') or domain_clean.split('.')[0].capitalize()
                    store_targets.append({
                        'source': src_name,
                        'url': link
                    })
                    if len(store_targets) >= 4:
                        break
            except Exception:
                pass

        # 3. Deep-scrape the top distinct store product pages directly in parallel!
        if store_targets:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {executor.submit(scrape_store_page_images, st['url'], st['source']): st for st in store_targets}
                for f in as_completed(futures):
                    st = futures[f]
                    try:
                        scraped = f.result()
                        for img_url, src_name in scraped:
                            candidates.append({
                                'url': img_url,
                                'title': clean_title,
                                'source': src_name
                            })
                    except Exception as e:
                        print(f"Error scraping store {st['source']}: {e}")

        # 4. Add visual match direct images from Google Lens (filtering out low-res thumbnails and ads)
        for m in matches[:25]:
            u = m.get('original') or m.get('thumbnail')
            if u and u.startswith('http'):
                u_l = u.lower()
                if any(b in u_l for b in ['amazon.', 'ebay.', 'walmart.', '.gif', '.svg', 'banner', 'pixel', 'logo']):
                    continue
                candidates.append({
                    'url': u,
                    'title': m.get('title', '') or clean_title,
                    'source': m.get('source', '') or 'Google Lens'
                })

        distinct_images = []
        seen_urls = set()
        seen_slugs = set()

        # Prioritize scraped store images & exact visual matches
        for c in candidates:
            url = c['url']
            if url in seen_urls:
                continue
            base = url.split('?')[0].split('/')[-1].lower()
            slug = re.sub(r'[^a-z0-9]', '', base)
            if len(slug) > 8 and slug in seen_slugs:
                continue

            seen_urls.add(url)
            if len(slug) > 8:
                seen_slugs.add(slug)

            angle = detect_angle_label(c['title'] + ' ' + url, len(distinct_images))
            distinct_images.append({
                'id': len(distinct_images) + 1,
                'url': url,
                'title': c['title'],
                'source': c['source'] or 'Store',
                'angle': angle,
                'selected': True
            })

            if len(distinct_images) >= 10:
                break

        return {
            'success': True,
            'detected_title': clean_title,
            'detected_sku': detected_sku,
            'detected_brand': detected_brand,
            'visual_matches_count': len(matches),
            'images': distinct_images
        }

    finally:
        try:
            if mid:
                requests.delete(f"{MEDIA_URL}/{mid}?force=true", auth=AUTH, timeout=5, verify=False)
        except Exception:
            pass

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=5001)
