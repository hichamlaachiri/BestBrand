import sys
from backend.sync.ecommerce_client import WooCommerceBridgeClient

def main():
    try:
        client = WooCommerceBridgeClient()
        res = client.session.get(f'{client.base_url}/products/categories', params={'per_page': 100})
        if res.status_code == 200:
            for c in res.json():
                print(f"ID: {c['id']}, Name: {c['name']}, Slug: {c['slug']}, Count: {c['count']}")
        else:
            print("Failed:", res.status_code, res.text)
    except Exception as e:
        print("Exception:", e)

if __name__ == '__main__':
    main()
