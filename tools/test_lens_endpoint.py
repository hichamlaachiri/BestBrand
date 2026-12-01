import sys
sys.path.insert(0, '.')
import requests

# Test endpoint directly against local file
img_path = r"Images\IH4303_011\IH4303_011_1.jpg"
print(f"Testing /api/qa/lens_scan with {img_path}...")

# Start temp local instance or test directly by importing the function
from qa_backend_service import lens_scan
from fastapi import UploadFile

with open(img_path, 'rb') as f:
    class DummyUploadFile:
        def __init__(self, file_obj):
            self.file = file_obj
            self.filename = "test.jpg"
    
    upload = DummyUploadFile(f)
    result = lens_scan(upload)

print("\n--- LENS SCAN RESULT ---")
print("Success:", result.get('success'))
print("Detected Title:", result.get('detected_title'))
print("Detected SKU:", result.get('detected_sku'))
print("Detected Brand:", result.get('detected_brand'))
print("Visual matches count:", result.get('visual_matches_count'))
print(f"Distinct angle images extracted: {len(result.get('images', []))}")
for img in result.get('images', []):
    print(f"  [{img['angle']}] {img['source']}: {img['url'][:70]}...")
