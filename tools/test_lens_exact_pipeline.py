import requests, json, re
from bs4 import BeautifulSoup

serp_key = '068fa8014f2094856245c08322ac274ff03ab83a07f2f33e02d0dca6bfd44685'

# Let's search SerpApi with the jacket image or query to see what visual matches look like
query_url = "https://thumblr.uniid.it/product/194488/f5915d66dfaa.jpg" # sample
# Or query SerpApi Google Lens with the exact jacket
print("Testing Google Lens search and 3-site scraping pipeline...")

