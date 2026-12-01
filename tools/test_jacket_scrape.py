import sys
sys.path.insert(0, '.')
import requests, json

# Test scrape store pages for Nike Running Jacket NSW Air Run Photon Dust/Tropical Twist
from qa_backend_service import scrape_store_page_images

test_links = [
    ("Unisport", "https://www.unisportstore.com/running-jackets/nike-running-jacket-nsw-air-run-photon-dusttropical-twist/194488/"),
    ("Voetbalshop", "https://www.voetbalshop.be/nike-sportswear-air-survetement-full-zip-woven-gris-turquoise-noir.html")
]

print("Testing direct store scraping...")
all_images = []
for name, link in test_links:
    imgs = scrape_store_page_images(link, name)
    print(f"Scraped {name}: {len(imgs)} images")
    for i, (u, src) in enumerate(imgs[:5]):
        print(f"  {i+1}. [{src}] {u[:80]}...")
    all_images.extend(imgs)

print(f"\nTotal scraped from stores: {len(all_images)} images.")

