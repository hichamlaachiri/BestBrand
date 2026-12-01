import requests
from PIL import Image
from io import BytesIO

thumb_url = "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTCvyZChP51OsC0uWjyfd9vq3HYL_RiuuooPw&s"

# Test standard thumb
r1 = requests.get(thumb_url)
img1 = Image.open(BytesIO(r1.content))
print("Standard thumb size:", img1.size)

# Test boosted thumb
boosted_url = thumb_url.replace("&s", "=s1200")
r2 = requests.get(boosted_url)
img2 = Image.open(BytesIO(r2.content))
print("Boosted =s1200 size:", img2.size)

