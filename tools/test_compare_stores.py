import sys, os
sys.path.append(os.path.abspath('.'))
from tools.test_parallel_scrape import scrape_store_page_images

print("--- Scraping Amazon ---")
az = scrape_store_page_images('https://www.amazon.com/clp/B0DN7XN6BT', 'Amazon')
print(f"Amazon produced {len(az)} images:")
for im, s in az[:10]:
    print(" ", im)

print("\n--- Scraping Kicks Crew ---")
kc = scrape_store_page_images('https://www.kickscrew.com/products/nike-revolution-7-ashen-slate-metallic-silver-fb2207-403', 'KicksCrew')
print(f"KicksCrew produced {len(kc)} images:")
for im, s in kc[:10]:
    print(" ", im)

print("\n--- Scraping FlightClub ---")
fc = scrape_store_page_images('https://www.flightclub.com/revolution-7-ashen-slate-metallic-silver-fb2207-403', 'FlightClub')
print(f"FlightClub produced {len(fc)} images:")
for im, s in fc[:10]:
    print(" ", im)

print("\n--- Scraping StockX ---")
sx = scrape_store_page_images('https://stockx.com/nike-revolution-7-ashen-slate-white-hyper-royal-metallic-silver', 'StockX')
print(f"StockX produced {len(sx)} images:")
for im, s in sx[:10]:
    print(" ", im)
