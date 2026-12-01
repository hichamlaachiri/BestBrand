# BEST BRAND Automation & Sync Rules

## 1. Catalog Separation: Ensembles vs. Pieces Seules
- **Pants / Joggers / Bas de survêtement** (e.g. IH4303-011):
  - Sold separately at individual piece price (e.g., 700-750 MAD).
  - **Photos MUST strictly be of the pants**: Waist-down shots, leg cuts, ankle cuffs, and tech pocket macro details.
  - **NEVER** use a photo where a hoodie, jacket, or upper body dominates as the primary photo of a pants product.
- **Ensemble Complet / Tracksuit** (e.g. ...-ENS):
  - Sold as a full set at full tracksuit price (e.g., 1800 MAD).
  - Uses full-body model photos displaying both the jacket and the pants together.

## 2. Multi-Brand Support
- Do not restrict catalog imports to only Nike, Adidas, or Under Armour.
- Always support designer & premium streetwear brands including:
  - Michael Kors (CF...)
  - Calvin Klein (K10..., K50..., J30...)
  - Hugo Boss (504..., 505...)
  - Karl Lagerfeld (KL...)
  - Ralph Lauren (710...)
- Never mark genuine apparel from these brands as is_clothing: False or default them to Nike.

## 3. Gemini Vision QC
- expected_type == 'pants': Enforces waist-down or pure bottoms shots. Rejects photos dominated by jackets/hoodies.
- expected_type == 'footwear': Sneaker and shoe shots only.
- expected_type == 'accessory': Caps, bags, socks, beanies only.
- expected_type == 'apparel': Tops, jackets, or full apparel.
