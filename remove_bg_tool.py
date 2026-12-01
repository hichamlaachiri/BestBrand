import sys, os, time
from io import BytesIO
import requests
from PIL import Image
import numpy as np

try:
    import rembg
    session = rembg.new_session()
except ImportError:
    print("❌ Error: rembg is not installed. Run: pip install rembg onnxruntime")
    sys.exit(1)

def smart_pre_crop(im: Image.Image) -> Image.Image:
    """
    Si l'image est un screenshot qui a déjà des marges blanches/unies tout autour
    d'une boîte noire ou colorée, on rogne d'abord les marges extérieures.
    Cela permet à rembg de détecter et supprimer le fond intérieur sans confusion !
    """
    try:
        rgb = im.convert("RGB")
        arr = np.array(rgb)
        h, w, _ = arr.shape
        
        # Vérifier si les 4 coins ont la même couleur (fond extérieur)
        corners = [arr[0, 0], arr[0, -1], arr[-1, 0], arr[-1, -1]]
        corner_avg = np.mean(corners, axis=0).astype(int)
        
        # Masque des pixels qui diffèrent des coins extérieurs
        diff = np.abs(arr.astype(int) - corner_avg).max(axis=2)
        mask = diff > 25
        
        rows = np.where(np.any(mask, axis=1))[0]
        cols = np.where(np.any(mask, axis=0))[0]
        
        # Si le contenu est entouré par des marges (> 4% de marge)
        if len(rows) > 0 and len(cols) > 0:
            ymin, ymax = rows[0], rows[-1]
            xmin, xmax = cols[0], cols[-1]
            if (ymin > h * 0.04 or (h - ymax) > h * 0.04 or xmin > w * 0.04 or (w - xmax) > w * 0.04):
                pad = 4
                return rgb.crop((max(0, xmin - pad), max(0, ymin - pad), min(w, xmax + pad), min(h, ymax + pad)))
    except Exception:
        pass
    return im

def process_image(input_source, output_path=None, target_size=1200):
    # 1. Charger l'image (URL ou Fichier local)
    if input_source.startswith("http://") or input_source.startswith("https://"):
        print(f"📥 Téléchargement depuis l'URL : {input_source[:70]}...")
        r = requests.get(input_source, timeout=15)
        if not r.ok:
            print(f"❌ Échec de téléchargement (HTTP {r.status_code})")
            return None
        im_raw = Image.open(BytesIO(r.content))
        base_name = "web_image"
        output_dir = r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy"
    else:
        if not os.path.exists(input_source):
            print(f"❌ Fichier introuvable : {input_source}")
            return None
        print(f"📂 Lecture du fichier : {input_source}...")
        im_raw = Image.open(input_source)
        base_name = os.path.splitext(os.path.basename(input_source))[0]
        output_dir = os.path.dirname(os.path.abspath(input_source))

    # 2. Pré-traitement intelligent (suppression des marges de capture d'écran)
    im_prepared = smart_pre_crop(im_raw)

    buf = BytesIO()
    im_prepared.save(buf, format="PNG")
    prepared_bytes = buf.getvalue()

    # 3. Détourage IA Local avec rembg
    print("🧠 Détourage IA Local en cours (rembg)...")
    t0 = time.time()
    out_bytes = rembg.remove(prepared_bytes, session=session)
    print(f"⚡ Détourage terminé avec succès en {round(time.time() - t0, 2)}s !")

    # 4. Cadrage et centrage parfait sur canevas blanc pur 1200x1200
    cutout = Image.open(BytesIO(out_bytes)).convert("RGBA")
    bbox = cutout.getbbox()
    if bbox:
        cutout = cutout.crop(bbox)

    cw, ch = cutout.size
    max_side = int(target_size * 0.84)
    scale = min(max_side / cw, max_side / ch)
    nw, nh = int(cw * scale), int(ch * scale)
    cutout_resized = cutout.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", (target_size, target_size), (255, 255, 255))
    px = (target_size - nw) // 2
    py = (target_size - nh) // 2
    canvas.paste(cutout_resized, (px, py), mask=cutout_resized.split()[3])

    if not output_path:
        output_path = os.path.join(output_dir, f"{base_name}_WHITE_STUDIO.jpg")

    canvas.save(output_path, "JPEG", quality=95)
    print(f"\n🎉 SUCCÈS ! Image studio 1200x1200 enregistrée dans :\n👉 {output_path}")

    # 5. Ouverture automatique dans la visionneuse Windows
    try:
        os.startfile(output_path)
    except Exception:
        pass

    return output_path

if __name__ == "__main__":
    if len(sys.argv) > 1:
        target = sys.argv[1].strip('"').strip("'")
    else:
        print("\n" + "="*55)
        print("   BESTBRAND - STUDIO BACKGROUND REMOVER (rembg PRO)")
        print("="*55)
        target = input("\nEntrez le chemin d'une image ou une URL : ").strip('"').strip("'")

    if target:
        process_image(target)
    else:
        print("Aucun fichier spécifié.")
