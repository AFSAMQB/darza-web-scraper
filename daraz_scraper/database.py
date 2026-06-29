import sqlite3
import json
from datetime import datetime
import os

DB_PATH = "daraz_data.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Products table
    c.execute('''CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        search_query TEXT,
        title TEXT,
        price REAL,
        original_price REAL,
        discount TEXT,
        rating REAL,
        review_count INTEGER,
        seller TEXT,
        seller_location TEXT,
        image_url TEXT,
        product_url TEXT,
        brand TEXT,
        availability TEXT,
        is_favorite INTEGER DEFAULT 0,
        scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # Search history table
    c.execute('''CREATE TABLE IF NOT EXISTS search_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        query TEXT,
        results_count INTEGER,
        scraping_time REAL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # User settings
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT UNIQUE,
        value TEXT
    )''')

    # Insert default settings
    default_settings = [
        ('theme', 'light'),
        ('items_per_page', '20'),
        ('auto_save', 'true'),
        ('dark_mode', 'false'),
        ('currency', 'PKR')
    ]

    for key, value in default_settings:
        c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value))

    conn.commit()
    conn.close()


def save_products(products, search_query):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    for p in products:
        c.execute('''INSERT INTO products 
            (search_query, title, price, original_price, discount, rating, 
             review_count, seller, seller_location, image_url, product_url, brand, availability)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (search_query, p['title'], p['price'], p.get('original_price', p['price']),
                   p.get('discount', ''), p.get('rating', 0), p.get('review_count', 0),
                   p.get('seller', ''), p.get('seller_location', ''), p.get('image_url', ''),
                   p.get('product_url', ''), p.get('brand', ''), p.get('availability', 'In Stock')))

    conn.commit()
    conn.close()


def get_search_history():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM search_history ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return rows


def get_recent_searches(limit=5):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT query, MAX(created_at) as last_search 
        FROM search_history 
        GROUP BY query 
        ORDER BY last_search DESC 
        LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()
    return rows


def get_setting(key):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None


def update_setting(key, value):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE settings SET value = ? WHERE key = ?", (value, key))
    conn.commit()
    conn.close()


# Initialize database on import
init_db()