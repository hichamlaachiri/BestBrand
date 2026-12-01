import os
import base64
import requests
from io import BytesIO
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, '.env'), override=True)
API_KEY = os.getenv('GEMINI_API_KEY', '').strip()

OUT_DIR = os.path.join(ROOT, 'frontend', 'public', 'categories')
os.makedirs(OUT_DIR, exist_ok=True)

STYLE_PREFIX = (
    "Zalando flagship e-commerce category card photography. Clean top-down overhead flat-lay studio shot "
    "on a solid warm muted terracotta-sand matte background (#C59A81), soft natural directional studio lighting "
    "casting crisp gentle shadows, ultra-sharp luxury fashion editorial aesthetic, 16:10 landscape framing, "
    "centered composition with generous clean margin around objects. Strictly NO text, NO words, NO watermarks, NO brand logos. "
)

CATEGORIES = {
    'all': STYLE_PREFIX + "Curated new arrivals arrangement: a sleek folded black technical zip jacket, a pair of modern black-and-white athletic sneakers, and a minimalist beige cap arranged harmoniously.",
    'clothing': STYLE_PREFIX + "Premium men's streetwear clothing arrangement: a neatly folded heavyweight charcoal hoodie, a crisp white minimalist crewneck t-shirt, and olive tapered joggers styled together.",
    'shoes': STYLE_PREFIX + "Luxury footwear arrangement: two pairs of high-end modern athletic sneakers side by side — one sleek black-and-red performance runner and one crisp white-and-cream chunky lifestyle sneaker.",
    'tracksuits-sets': STYLE_PREFIX + "Coordinated athletic tracksuit set: a sleek navy-blue technical zip-up track jacket paired neatly with matching tapered track pants and a minimalist white tee underneath.",
    'bags-travel': STYLE_PREFIX + "Luxury men's bags and travel arrangement: a sleek matte-black pebbled leather crossbody messenger bag beside a minimalist black technical backpack and compact dark leather cardholder.",
    'accessories': STYLE_PREFIX + "Men's luxury fashion accessories arrangement: a structured sand-beige baseball cap, a sleek black leather belt with matte metallic buckle, a minimalist black-and-gold wristwatch, and crisp folded white athletic socks.",
    'perfumes': STYLE_PREFIX + "Luxury fragrance collection arrangement: two sculptural minimalist glass perfume bottles — one smoked obsidian glass bottle with a brushed gold cap and one warm amber crystal bottle — catching soft golden studio highlights.",
}

MODELS = ['nano-banana-pro-preview', 'gemini-3-pro-image', 'gemini-2.5-flash-image']

def generate_one(cat_id, prompt):
    out_path = os.path.join(OUT_DIR, f'{cat_id}.jpg')
    payload = {
        'contents': [{'parts': [{'text': prompt}]}],
        'generationConfig': {
            'responseModalities': ['IMAGE'],
            'imageConfig': {'aspectRatio': '16:9'}
        }
    }
    for model in MODELS:
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={API_KEY}'
        try:
            r = requests.post(url, json=payload, timeout=90)
            if not r.ok:
                print(f'  [{cat_id}] {model} -> HTTP {r.status_code}: {r.text[:140]}')
                continue
            data = r.json()
            for cand in data.get('candidates', []):
                for part in cand.get('content', {}).get('parts', []):
                    inline = part.get('inlineData') or part.get('inline_data')
                    if inline and inline.get('data'):
                        raw_bytes = base64.b64decode(inline['data'])
                        im = Image.open(BytesIO(raw_bytes)).convert('RGB')
                        # Center-crop to 16:10 and resize to 640x400 for fast mobile loading
                        w, h = im.size
                        target_ratio = 16 / 10
                        if w / h > target_ratio:
                            nw = int(h * target_ratio)
                            left = (w - nw) // 2
                            im = im.crop((left, 0, left + nw, h))
                        else:
                            nh = int(w / target_ratio)
                            top = (h - nh) // 2
                            im = im.crop((0, top, w, top + nh))
                        im = im.resize((640, 400), Image.Resampling.LANCZOS)
                        im.save(out_path, 'JPEG', quality=86, optimize=True, progressive=True)
                        print(f'  ✅ [{cat_id}] generated via {model} -> {os.path.getsize(out_path)//1024} KB')
                        return True
        except Exception as e:
            print(f'  [{cat_id}] {model} error: {e}')
    print(f'  ❌ [{cat_id}] failed on all models')
    return False

if __name__ == '__main__':
    print(f'Generating {len(CATEGORIES)} category banners with Nano Banana Pro...')
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda kv: generate_one(kv[0], kv[1]), CATEGORIES.items()))
    print(f'Finished: {sum(results)}/{len(CATEGORIES)} images generated!')
