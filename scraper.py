import requests
from bs4 import BeautifulSoup
import pandas as pd
import json

base_url = "https://books.toscrape.com/"
books_data = []

for page in range(1, 3):  # short version, 2 pages
    url = f"{base_url}catalogue/page-{page}.html"
    r = requests.get(url)
    if r.status_code != 200:
        continue
    soup = BeautifulSoup(r.text, "html.parser")
    books = soup.find_all("article", class_="product_pod")
    
    for book in books:
        title = book.h3.a['title']
        book_url = base_url + "catalogue/" + book.h3.a['href']
        price = book.find("p", class_="price_color").text.strip()
        
        # Category
        book_page = requests.get(book_url)
        book_soup = BeautifulSoup(book_page.text, "html.parser")
        category = book_soup.find("ul", class_="breadcrumb").find_all("li")[2].a.text.strip()
        
        # Author
        author_tag = book_soup.find("th", text="Author")
        author = author_tag.find_next_sibling("td").text.strip() if author_tag else "Unknown"
        
        books_data.append({
            "title": title,
            "url": book_url,
            "category": category,
            "price": price,
            "author": author,
            "source_website": base_url
        })

# Save to JSON
with open("scraped.json", "w", encoding="utf-8") as f:
    json.dump(books_data, f, indent=2)

print("Scraping done, saved to scraped.json")
