import requests
import json
import time
import re
from bs4 import BeautifulSoup
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DarazScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Origin': 'https://www.daraz.pk',
            'Referer': 'https://www.daraz.pk/'
        })

    def search_products(self, query, max_results=50):
        """Search Daraz for products using their internal API"""
        logger.info(f"Searching for: {query}")
        products = []

        try:
            # Try the hidden API approach first
            search_url = f"https://www.daraz.pk/catalog/?q={query}"
            response = self.session.get(search_url, timeout=15)

            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')

                # Look for JSON data in script tags
                scripts = soup.find_all('script')
                for script in scripts:
                    if script.string and 'window.pageData' in script.string:
                        # Extract JSON data
                        json_match = re.search(r'window\.pageData\s*=\s*({.*?});', script.string, re.DOTALL)
                        if json_match:
                            data = json.loads(json_match.group(1))
                            products = self._parse_api_response(data)
                            break

                # Fallback: Parse HTML directly
                if not products:
                    products = self._parse_html(soup, query)

            # Limit results
            products = products[:max_results]

            # Get seller details for each product
            for product in products:
                if product.get('product_url'):
                    seller_info = self.get_seller_details(product['product_url'])
                    product.update(seller_info)
                    time.sleep(0.5)  # Be respectful with rate limiting

            logger.info(f"Found {len(products)} products")
            return products

        except Exception as e:
            logger.error(f"Error searching products: {e}")
            return []

    def _parse_api_response(self, data):
        """Parse products from API JSON response"""
        products = []

        try:
            items = data.get('listItems', []) or data.get('items', []) or data.get('products', [])

            for item in items:
                product = {
                    'title': item.get('name', '') or item.get('title', ''),
                    'price': float(item.get('price', 0) or item.get('priceShow', '0').replace(',', '')),
                    'original_price': float(
                        item.get('originalPrice', 0) or item.get('originalPriceShow', '0').replace(',', '')),
                    'discount': item.get('discount', '') or '',
                    'rating': float(item.get('ratingScore', 0) or 0),
                    'review_count': int(item.get('review', 0) or 0),
                    'seller': item.get('sellerName', '') or item.get('seller', ''),
                    'seller_location': item.get('location', '') or '',
                    'image_url': item.get('image', '') or item.get('img', ''),
                    'product_url': item.get('productUrl',
                                            '') or f"https://www.daraz.pk/products/{item.get('itemId', '')}",
                    'brand': item.get('brand', '') or '',
                    'availability': 'In Stock'
                }

                # Clean URLs
                if product['image_url'] and not product['image_url'].startswith('http'):
                    product['image_url'] = 'https:' + product['image_url']

                if product['product_url'] and not product['product_url'].startswith('http'):
                    product['product_url'] = 'https://www.daraz.pk' + product['product_url']

                products.append(product)

        except Exception as e:
            logger.error(f"Error parsing API response: {e}")

        return products

    def _parse_html(self, soup, query):
        """Fallback: Parse product cards from HTML"""
        products = []

        try:
            # Multiple possible selectors for product cards
            selectors = [
                '.product-item', '[data-qa-locator="product-item"]',
                '.card-jfy-item', '.gridItem', '.c3keUr',
                'div[class*="product"]', 'div[class*="card"]'
            ]

            for selector in selectors:
                cards = soup.select(selector)
                if cards:
                    break

            for card in cards:
                try:
                    product = {
                        'title': self._extract_text(card, ['[title]', '.title', '.name', 'h2', 'a']),
                        'price': self._extract_price(card, ['.price', '[class*="price"]', '.currency']),
                        'original_price': self._extract_price(card, ['.original-price', '[class*="original"]']),
                        'discount': self._extract_text(card, ['.discount', '[class*="discount"]']),
                        'rating': self._extract_rating(card, ['.rating', '[class*="rating"]', '.stars']),
                        'review_count': self._extract_count(card, ['.review', '[class*="review"]']),
                        'seller': self._extract_text(card, ['.seller', '[class*="seller"]', '.shop']),
                        'seller_location': '',
                        'image_url': self._extract_image(card),
                        'product_url': self._extract_link(card),
                        'brand': '',
                        'availability': 'In Stock'
                    }

                    if product['title']:
                        products.append(product)

                except Exception:
                    continue

        except Exception as e:
            logger.error(f"Error parsing HTML: {e}")

        return products

    def _extract_text(self, element, selectors):
        """Helper to extract text from element using multiple selectors"""
        for selector in selectors:
            found = element.select_one(selector)
            if found:
                text = found.get('title', '') or found.text.strip()
                if text:
                    return text
        return ''

    def _extract_price(self, element, selectors):
        """Helper to extract and parse price"""
        for selector in selectors:
            found = element.select_one(selector)
            if found:
                text = found.text.strip()
                numbers = re.findall(r'[\d,]+\.?\d*', text)
                if numbers:
                    return float(numbers[0].replace(',', ''))
        return 0.0

    def _extract_rating(self, element, selectors):
        """Helper to extract rating"""
        for selector in selectors:
            found = element.select_one(selector)
            if found:
                text = found.text.strip()
                numbers = re.findall(r'\d+\.?\d*', text)
                if numbers:
                    return float(numbers[0])
        return 0.0

    def _extract_count(self, element, selectors):
        """Helper to extract count/review number"""
        for selector in selectors:
            found = element.select_one(selector)
            if found:
                text = found.text.strip()
                numbers = re.findall(r'\d+', text)
                if numbers:
                    return int(numbers[0])
        return 0

    def _extract_image(self, element):
        """Helper to extract image URL"""
        img = element.select_one('img')
        if img:
            src = img.get('src', '') or img.get('data-src', '') or img.get('data-original', '')
            if src and not src.startswith('http'):
                src = 'https:' + src
            return src
        return ''

    def _extract_link(self, element):
        """Helper to extract product link"""
        link = element.select_one('a[href]')
        if link:
            href = link.get('href', '')
            if href and not href.startswith('http'):
                href = 'https://www.daraz.pk' + href
            return href
        return ''

    def get_seller_details(self, product_url):
        """Get seller details from product page"""
        try:
            response = self.session.get(product_url, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')

                seller = ''
                location = ''

                # Try to find seller info
                seller_selectors = ['.seller-name', '[class*="seller"]', '.shop-name', '[class*="shop"]']
                for selector in seller_selectors:
                    found = soup.select_one(selector)
                    if found:
                        seller = found.text.strip()
                        break

                location_selectors = ['.location', '[class*="location"]', '.origin', '[class*="origin"]']
                for selector in location_selectors:
                    found = soup.select_one(selector)
                    if found:
                        location = found.text.strip()
                        break

                return {'seller': seller, 'seller_location': location}

        except Exception as e:
            logger.error(f"Error getting seller details: {e}")

        return {'seller': '', 'seller_location': ''}