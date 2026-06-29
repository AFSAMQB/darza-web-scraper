"""
╔══════════════════════════════════════════════════════╗
║       DARAZ PRODUCT INTELLIGENCE  —  v3.0            ║
║       Final Project  |  Advanced Python              ║
╠══════════════════════════════════════════════════════╣
║  Design  : Royal Blue · Stripe + Linear style        ║
║  Primary : #2563EB  Accent: #1D4ED8  Hi: #60A5FA    ║
╠══════════════════════════════════════════════════════╣
║  FEATURES                                            ║
║  ✦ Sidebar: Dashboard · Search · Analytics           ║
║            Downloads · History · Settings            ║
║            Dark Mode · Profile                       ║
║  ✦ Live animated scraping progress (4 steps)         ║
║  ✦ Product cards: ♥ Fav · Compare · Share · Modal   ║
║  ✦ Analytics: 5 Chart.js charts with gradients       ║
║  ✦ Export: CSV + JSON                                ║
║  ✦ Search history (localStorage)                     ║
║  ✦ Favorites (localStorage)                          ║
║  ✦ Compare drawer (up to 3 products)                 ║
║  ✦ Filter panel: price · rating · brand              ║
║  ✦ Sort: price · rating · reviews                    ║
║  ✦ Pagination                                        ║
║  ✦ Toast notifications                               ║
║  ✦ Skeleton loaders                                  ║
║  ✦ Scroll-reveal animations                          ║
║  ✦ Premium dark mode                                 ║
║  ✦ Live search suggestions                           ║
║  ✦ Empty state illustrations                         ║
╠══════════════════════════════════════════════════════╣
║  SETUP                                               ║
║    pip install flask requests                        ║
║  RUN                                                 ║
║    python daraz_app.py                               ║
║    Open  http://127.0.0.1:5000                       ║
╚══════════════════════════════════════════════════════╝
"""

import io, re, csv, json, time, random, uuid
from datetime import datetime
from typing import Optional
import requests
from flask import Flask, request, send_file, render_template_string, jsonify

# ──────────────────────────────────────────────────────────────
#  SCRAPING ENGINE
# ──────────────────────────────────────────────────────────────

BASE_URL = "https://www.daraz.pk/catalog/"
HEADERS  = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}

def fetch_page(query: str, page: int = 1) -> Optional[dict]:
    try:
        r = requests.get(
            BASE_URL,
            params={"ajax": "true", "q": query, "page": page},
            headers=HEADERS,
            timeout=15,
        )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"  [!] Page {page} error: {e}")
        return None

def fix_url(u: str) -> str:
    return ("https:" + u) if u.startswith("//") else u

def extract_item(item: dict) -> dict:
    return {
        "name":           item.get("name", "N/A"),
        "price":          item.get("priceShow") or item.get("price", "N/A"),
        "original_price": item.get("originalPriceShow", ""),
        "rating":         item.get("ratingScore", "N/A"),
        "review_count":   item.get("review", "0"),
        "brand":          item.get("brandName", "N/A"),
        "location":       item.get("location", "N/A"),
        "image":          fix_url(item.get("image", "")),
        "product_url":    fix_url(item.get("itemUrl", "")),
        "seller":         "N/A",
    }

def scrape_daraz(query: str, max_pages: int = 1) -> list:
    results = []
    for page in range(1, max_pages + 1):
        data = fetch_page(query, page)
        if not data:
            break
        items = data.get("mods", {}).get("listItems", [])
        if not items:
            break
        results.extend(extract_item(i) for i in items)
        print(f"  [+] Page {page}: {len(items)} products")
        if page < max_pages:
            time.sleep(random.uniform(0.8, 1.5))
    return results

# ──────────────────────────────────────────────────────────────
#  DATA HELPERS
# ──────────────────────────────────────────────────────────────

def parse_price(s) -> Optional[float]:
    m = re.search(r"[\d,]+\.?\d*", str(s or ""))
    try:    return float(m.group().replace(",", "")) if m else None
    except: return None

def parse_rating(s) -> Optional[float]:
    try:    return float(s)
    except: return None

def parse_reviews(s) -> int:
    s = str(s or "").strip().lower()
    m = re.search(r"[\d.]+", s)
    if not m: return 0
    n = float(m.group())
    return int(n * 1000 if "k" in s else n)

def star_str(r: Optional[float]) -> str:
    if r is None: return "☆☆☆☆☆"
    f = max(0, min(5, round(r)))
    return "★" * f + "☆" * (5 - f)

def enrich_results(results: list) -> tuple:
    for p in results:
        p["id"]         = str(uuid.uuid4())[:8]
        p["price_num"]  = parse_price(p["price"])
        p["rating_num"] = parse_rating(p["rating"])
        p["review_num"] = parse_reviews(p["review_count"])
        p["stars"]      = star_str(p["rating_num"])
        p["badges"]     = []

    priced = [p for p in results if p["price_num"]]
    rated  = [p for p in results if p["rating_num"]]

    if priced:
        min(priced, key=lambda p: p["price_num"])["badges"].append("💰 Best Price")
    if rated:
        max(rated, key=lambda p: (p["rating_num"], p["review_num"]))["badges"].append("⭐ Top Rated")
    if results:
        mr = max(results, key=lambda p: p["review_num"])
        if mr["review_num"] > 0:
            mr["badges"].append("🔥 Most Popular")

    prices  = [p["price_num"]  for p in priced]
    ratings = [p["rating_num"] for p in rated]
    stats = {
        "count":      len(results),
        "avg_price":  (sum(prices) / len(prices))   if prices  else 0,
        "min_price":  min(prices)                    if prices  else 0,
        "max_price":  max(prices)                    if prices  else 0,
        "avg_rating": (sum(ratings) / len(ratings))  if ratings else 0,
    }
    return results, stats

# ──────────────────────────────────────────────────────────────
#  HTML  (single file — everything inline)
# ──────────────────────────────────────────────────────────────

PAGE = r"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Daraz Product Intelligence</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js"></script>
<style>
/* ═══════════════════════════════════
   DESIGN TOKENS
═══════════════════════════════════ */
:root {
  --p:         #2563EB;
  --p-d:       #1D4ED8;
  --p-l:       #60A5FA;
  --p-xl:      #DBEAFE;
  --p-glow:    rgba(37,99,235,.20);
  --bg:        #F5F9FF;
  --surf:      #FFFFFF;
  --surf2:     #EFF6FF;
  --glass:     rgba(255,255,255,.75);
  --border:    #DBEAFE;
  --border2:   #E8F0FE;
  --txt:       #0F172A;
  --txt2:      #475569;
  --txt3:      #94A3B8;
  --ok:        #10B981;
  --warn:      #F59E0B;
  --err:       #EF4444;
  --r:         10px;
  --r-lg:      16px;
  --sh:        0 1px 4px rgba(37,99,235,.08),0 1px 2px rgba(0,0,0,.04);
  --sh-md:     0 4px 16px rgba(37,99,235,.10),0 2px 6px rgba(0,0,0,.05);
  --sh-lg:     0 12px 40px rgba(37,99,235,.14),0 4px 12px rgba(0,0,0,.06);
  --sw:        240px;
  --mono:      'JetBrains Mono',monospace;
  --ease:      cubic-bezier(.4,0,.2,1);
}
[data-theme="dark"] {
  --bg:      #080E1A;
  --surf:    #0F1829;
  --surf2:   #162035;
  --glass:   rgba(15,24,41,.80);
  --border:  #1A3050;
  --border2: #162035;
  --txt:     #E8F0FE;
  --txt2:    #8BA4C0;
  --txt3:    #3D5A7A;
  --p-xl:    #1A3050;
}

/* ═══════════════════════════════════
   BASE
═══════════════════════════════════ */
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:'Inter',sans-serif;background:var(--bg);color:var(--txt);display:flex;min-height:100vh;overflow-x:hidden;transition:background .3s,color .3s}
a{text-decoration:none;color:inherit}
button{font-family:inherit;cursor:pointer;border:none;background:none}
input,select{font-family:inherit}
::-webkit-scrollbar{width:4px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:var(--p-xl);border-radius:99px}

/* ═══════════════════════════════════
   SIDEBAR
═══════════════════════════════════ */
.sb{
  width:var(--sw);min-height:100vh;
  background:var(--surf);
  border-right:1px solid var(--border);
  position:fixed;top:0;left:0;z-index:200;
  display:flex;flex-direction:column;
  transition:background .3s,border-color .3s;
}

/* logo */
.sb-logo{
  display:flex;align-items:center;gap:11px;
  padding:20px 18px 16px;
  border-bottom:1px solid var(--border);
}
.sb-mark{
  width:38px;height:38px;border-radius:10px;
  background:linear-gradient(135deg,var(--p),var(--p-d));
  display:flex;align-items:center;justify-content:center;
  font-size:19px;flex-shrink:0;
  box-shadow:0 0 0 5px var(--p-glow);
}
.sb-name{font-size:13px;font-weight:700;line-height:1.2}
.sb-sub{font-size:10px;color:var(--txt3);margin-top:1px}
.live-pill{
  margin-left:auto;
  display:flex;align-items:center;gap:4px;
  background:rgba(16,185,129,.1);
  color:var(--ok);
  font-size:9px;font-weight:700;letter-spacing:.04em;
  border-radius:20px;padding:3px 8px;
}
.live-dot{width:5px;height:5px;border-radius:50%;background:var(--ok);animation:blink 1.5s ease-in-out infinite}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.2}}

/* nav groups */
.sb-section{padding:14px 10px 0}
.sb-label{
  font-size:9.5px;font-weight:700;letter-spacing:.07em;
  text-transform:uppercase;color:var(--txt3);
  padding:0 10px 8px;
}
.nav-btn{
  width:100%;display:flex;align-items:center;gap:10px;
  padding:9px 12px;border-radius:8px;
  font-size:13px;font-weight:500;color:var(--txt2);
  transition:background .15s,color .15s;
  position:relative;text-align:left;
}
.nav-btn i{width:16px;text-align:center;font-size:13px;flex-shrink:0}
.nav-btn:hover{background:var(--surf2);color:var(--p)}
.nav-btn.on{
  background:linear-gradient(90deg,rgba(37,99,235,.13),rgba(37,99,235,.04));
  color:var(--p);font-weight:600;
}
.nav-btn.on::before{
  content:'';position:absolute;left:0;top:22%;bottom:22%;
  width:3px;border-radius:99px;background:var(--p);
}
.nb{
  margin-left:auto;min-width:18px;
  background:var(--p);color:#fff;
  font-size:10px;font-weight:700;border-radius:20px;
  padding:1px 6px;text-align:center;
}

/* bottom */
.sb-bottom{margin-top:auto;padding:12px 10px;border-top:1px solid var(--border)}
.theme-row{
  display:flex;align-items:center;justify-content:space-between;
  padding:9px 12px;font-size:13px;font-weight:500;color:var(--txt2);
}
.pill{
  width:40px;height:22px;border-radius:11px;
  background:var(--border);position:relative;cursor:pointer;
  transition:background .2s;
}
.pill.on{background:var(--p)}
.thumb{
  position:absolute;top:3px;left:3px;
  width:16px;height:16px;border-radius:50%;
  background:#fff;box-shadow:var(--sh);
  transition:transform .2s var(--ease);
}
.pill.on .thumb{transform:translateX(18px)}
.profile{
  display:flex;align-items:center;gap:10px;
  padding:9px 12px;border-radius:8px;cursor:pointer;
  transition:background .15s;
}
.profile:hover{background:var(--surf2)}
.avatar{
  width:32px;height:32px;border-radius:50%;
  background:linear-gradient(135deg,var(--p),var(--p-l));
  display:flex;align-items:center;justify-content:center;
  font-size:13px;font-weight:700;color:#fff;flex-shrink:0;
}
.p-name{font-size:13px;font-weight:600}
.p-role{font-size:11px;color:var(--txt3)}

/* ═══════════════════════════════════
   MAIN LAYOUT
═══════════════════════════════════ */
.main{margin-left:var(--sw);flex:1;min-height:100vh;display:flex;flex-direction:column}

/* top bar */
.topbar{
  height:54px;background:var(--glass);backdrop-filter:blur(14px);
  border-bottom:1px solid var(--border);
  display:flex;align-items:center;padding:0 26px;gap:14px;
  position:sticky;top:0;z-index:100;
  transition:background .3s,border-color .3s;
}
.tb-title{font-size:15px;font-weight:600;flex:1}
.ib{
  width:34px;height:34px;border-radius:8px;
  border:1px solid var(--border);background:var(--surf);
  display:flex;align-items:center;justify-content:center;
  color:var(--txt2);font-size:13px;cursor:pointer;
  transition:background .15s,color .15s,border-color .15s;
}
.ib:hover{background:var(--surf2);color:var(--p);border-color:var(--p-xl)}

/* page wrapper */
.pg{padding:26px;animation:fadein .28s var(--ease)}
@keyframes fadein{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}
.pg-head{margin-bottom:22px}
.pg-title{font-size:21px;font-weight:700;margin-bottom:3px}
.pg-sub{font-size:13px;color:var(--txt2)}

/* ═══════════════════════════════════
   SEARCH HERO
═══════════════════════════════════ */
.hero{
  background:linear-gradient(135deg,#1A3FBF 0%,#2563EB 45%,#3B82F6 75%,#60A5FA 100%);
  border-radius:var(--r-lg);padding:44px 38px 36px;
  margin-bottom:26px;position:relative;overflow:hidden;
}
.hero::before{
  content:'';position:absolute;inset:0;
  background:radial-gradient(ellipse at 80% 20%,rgba(255,255,255,.13) 0%,transparent 55%);
}
.hero::after{
  content:'';position:absolute;
  bottom:-40px;right:-40px;
  width:220px;height:220px;border-radius:50%;
  background:rgba(255,255,255,.04);
}
.hero-eye{
  font-size:10.5px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;
  color:rgba(255,255,255,.65);margin-bottom:10px;
  display:flex;align-items:center;gap:7px;
}
.hero-eye::before{content:'';display:inline-block;width:20px;height:1.5px;background:rgba(255,255,255,.4);border-radius:99px}
.hero-h1{font-size:29px;font-weight:800;color:#fff;line-height:1.18;margin-bottom:7px}
.hero-p{font-size:13.5px;color:rgba(255,255,255,.72);margin-bottom:28px}

/* search bar */
.sb-wrap{position:relative;max-width:660px;margin-bottom:14px}
.s-inp{
  width:100%;padding:14px 148px 14px 48px;
  border-radius:var(--r);border:2px solid rgba(255,255,255,.22);
  background:rgba(255,255,255,.90);backdrop-filter:blur(8px);
  font-size:14.5px;font-weight:500;color:var(--txt);
  outline:none;transition:border-color .2s,box-shadow .2s;
}
.s-inp::placeholder{color:#94A3B8}
.s-inp:focus{border-color:#fff;box-shadow:0 0 0 4px rgba(255,255,255,.22)}
.s-icon{position:absolute;left:15px;top:50%;transform:translateY(-50%);color:#94A3B8;font-size:16px;pointer-events:none}
.s-btn{
  position:absolute;right:5px;top:50%;transform:translateY(-50%);
  background:linear-gradient(135deg,var(--p-d),var(--p));
  color:#fff;border-radius:7px;padding:8px 18px;
  font-size:13px;font-weight:600;cursor:pointer;border:none;
  display:flex;align-items:center;gap:6px;
  box-shadow:0 2px 8px rgba(29,78,216,.35);
  transition:box-shadow .2s,transform .15s;
}
.s-btn:hover{box-shadow:var(--sh-lg);transform:translateY(calc(-50% - 1px))}

/* suggestions */
.sug-box{
  position:absolute;top:calc(100% + 5px);left:0;right:0;
  background:var(--surf);border:1px solid var(--border);
  border-radius:var(--r);box-shadow:var(--sh-lg);
  z-index:300;overflow:hidden;display:none;
}
.sug-box.show{display:block;animation:fadein .12s ease}
.sug-item{
  display:flex;align-items:center;gap:9px;
  padding:10px 14px;font-size:13px;cursor:pointer;color:var(--txt2);
  transition:background .12s;
}
.sug-item i{color:var(--txt3);font-size:11px}
.sug-item:hover{background:var(--surf2);color:var(--p)}

/* options row */
.s-opts{display:flex;align-items:center;gap:10px;margin-bottom:18px}
.s-opts select{
  padding:7px 11px;border-radius:7px;
  border:1.5px solid rgba(255,255,255,.28);
  background:rgba(255,255,255,.12);color:#fff;
  font-size:12.5px;font-family:inherit;backdrop-filter:blur(4px);cursor:pointer;
}
.s-opts select option{color:var(--txt);background:var(--surf)}

/* popular chips */
.pops{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
.pop-label{font-size:11.5px;color:rgba(255,255,255,.6);font-weight:500}
.ch{
  display:inline-flex;align-items:center;gap:5px;
  background:rgba(255,255,255,.13);color:rgba(255,255,255,.88);
  border:1px solid rgba(255,255,255,.22);border-radius:20px;
  padding:5px 12px;font-size:12px;font-weight:500;
  cursor:pointer;transition:background .15s,border-color .15s;
  backdrop-filter:blur(4px);
}
.ch:hover{background:rgba(255,255,255,.26);border-color:rgba(255,255,255,.5)}

/* ═══════════════════════════════════
   LIVE STATS ROW
═══════════════════════════════════ */
.stats-row{display:grid;grid-template-columns:repeat(4,1fr);gap:13px;margin-bottom:26px}
.stat-c{
  background:var(--surf);border:1px solid var(--border);
  border-radius:var(--r);padding:18px 18px 16px;
  transition:transform .18s,box-shadow .18s;position:relative;overflow:hidden;
}
.stat-c:hover{transform:translateY(-2px);box-shadow:var(--sh-md)}
.stat-c::after{
  content:'';position:absolute;bottom:0;left:0;right:0;height:2.5px;
  background:linear-gradient(90deg,var(--p),var(--p-l));
  transform:scaleX(0);transform-origin:left;
  transition:transform .35s var(--ease);border-radius:0 0 var(--r) var(--r);
}
.stat-c:hover::after{transform:scaleX(1)}
.stat-ico{
  width:34px;height:34px;border-radius:8px;
  background:var(--p-xl);color:var(--p);
  display:flex;align-items:center;justify-content:center;
  font-size:15px;margin-bottom:11px;
}
.stat-val{font-size:22px;font-weight:700;font-family:var(--mono);margin-bottom:2px}
.stat-lbl{font-size:11.5px;color:var(--txt2)}
.stat-dl{font-size:10.5px;color:var(--ok);margin-top:4px;font-weight:500}

/* ═══════════════════════════════════
   PROGRESS PANEL
═══════════════════════════════════ */
#prog-panel{
  background:var(--surf);border:1.5px solid var(--border);
  border-radius:var(--r-lg);padding:26px;margin-bottom:22px;display:none;
}
.prog-head{display:flex;align-items:center;gap:13px;margin-bottom:22px}
.prog-spin{
  width:40px;height:40px;border-radius:10px;
  background:linear-gradient(135deg,var(--p),var(--p-l));
  display:flex;align-items:center;justify-content:center;
  font-size:17px;color:#fff;animation:rot 1.8s linear infinite;flex-shrink:0;
}
@keyframes rot{to{transform:rotate(360deg)}}
.prog-head h3{font-size:14.5px;font-weight:600;margin-bottom:2px}
.prog-head p{font-size:12px;color:var(--txt2)}
.prog-steps{display:flex;flex-direction:column;gap:14px}
.prog-step{display:flex;flex-direction:column;gap:5px}
.step-row{display:flex;justify-content:space-between;font-size:12px;font-weight:500;color:var(--txt2)}
.step-pct{color:var(--p);font-family:var(--mono);font-weight:600}
.tr{height:7px;background:var(--surf2);border-radius:99px;overflow:hidden}
.tf{
  height:100%;border-radius:99px;width:0%;
  background:linear-gradient(90deg,var(--p-d),var(--p-l));
  transition:width .45s var(--ease);position:relative;overflow:hidden;
}
.tf::after{
  content:'';position:absolute;inset:0;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.35),transparent);
  animation:shim 1.3s infinite;
}
@keyframes shim{from{transform:translateX(-100%)}to{transform:translateX(200%)}}
.log-box{
  margin-top:18px;background:var(--bg);
  border:1px solid var(--border2);border-radius:8px;
  padding:12px 15px;font-family:var(--mono);font-size:11.5px;
  color:var(--txt2);line-height:1.9;max-height:120px;overflow-y:auto;
}
.lt{color:var(--txt3)}
.lok{color:var(--ok)}

/* ═══════════════════════════════════
   SKELETON
═══════════════════════════════════ */
.skel-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:16px}
.skel-card{background:var(--surf);border:1px solid var(--border);border-radius:var(--r);padding:15px}
.sk{background:var(--surf2);border-radius:5px;animation:sk 1.6s ease-in-out infinite}
@keyframes sk{0%,100%{opacity:1}50%{opacity:.35}}
.sk-img{height:135px;margin-bottom:11px;border-radius:7px}
.sk-ln{height:11px;margin-bottom:7px}

/* ═══════════════════════════════════
   TOOLBAR
═══════════════════════════════════ */
.toolbar{
  display:flex;align-items:center;justify-content:space-between;
  flex-wrap:wrap;gap:10px;margin-bottom:18px;
}
.tb-l,.tb-r{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.sel{
  padding:8px 11px;border-radius:8px;
  border:1px solid var(--border);background:var(--surf);
  color:var(--txt);font-size:13px;font-family:inherit;cursor:pointer;
}
.btn{
  display:inline-flex;align-items:center;gap:6px;
  border-radius:8px;padding:8px 14px;
  font-size:13px;font-weight:500;cursor:pointer;
  transition:background .15s,transform .12s,box-shadow .15s;
  border:none;
}
.btn-p{background:linear-gradient(135deg,var(--p-d),var(--p));color:#fff;box-shadow:0 2px 8px var(--p-glow)}
.btn-p:hover{transform:translateY(-1px);box-shadow:var(--sh-md)}
.btn-o{background:var(--surf);color:var(--txt2);border:1px solid var(--border)!important;border:none}
.btn-o:hover{border-color:var(--p)!important;color:var(--p);background:var(--p-xl)}
.btn-sm{padding:7px 12px;font-size:12px;border-radius:7px}

/* stats strip */
.sstrip{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:11px;margin-bottom:22px}
.sc{background:var(--surf);border:1px solid var(--border);border-radius:var(--r);padding:13px 15px;text-align:center}
.sc-v{font-size:16px;font-weight:700;color:var(--p);font-family:var(--mono)}
.sc-l{font-size:11px;color:var(--txt2);margin-top:2px}

/* ═══════════════════════════════════
   FILTER PANEL
═══════════════════════════════════ */
.fp{
  background:var(--surf);border:1px solid var(--border);
  border-radius:var(--r);padding:20px;margin-bottom:18px;display:none;
}
.fp-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}
.fp label{font-size:11.5px;color:var(--txt2);display:block;margin-bottom:5px;font-weight:500}
.fp input,.fp select{
  width:100%;padding:8px 10px;border-radius:7px;
  border:1px solid var(--border);background:var(--surf);
  color:var(--txt);font-size:13px;font-family:inherit;
  transition:border-color .15s;
}
.fp input:focus,.fp select:focus{outline:none;border-color:var(--p)}
.fp-btns{margin-top:14px;display:flex;gap:8px}

/* ═══════════════════════════════════
   PRODUCT GRID
═══════════════════════════════════ */
.pgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:16px}
.pc{
  background:var(--surf);border:1px solid var(--border);
  border-radius:var(--r);overflow:hidden;
  display:flex;flex-direction:column;position:relative;
  transition:transform .2s var(--ease),box-shadow .2s,border-color .2s;
  animation:cin .3s var(--ease) both;
}
@keyframes cin{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:translateY(0)}}
.pc:hover{transform:translateY(-5px);box-shadow:var(--sh-lg);border-color:var(--p-xl)}

/* card badges */
.c-badges{position:absolute;top:9px;left:9px;display:flex;flex-direction:column;gap:4px;z-index:2}
.c-bdg{
  font-size:9.5px;font-weight:700;
  background:rgba(29,78,216,.88);color:#fff;
  padding:3px 8px;border-radius:20px;backdrop-filter:blur(4px);
}

/* card quick actions */
.c-acts{
  position:absolute;top:9px;right:9px;
  display:flex;flex-direction:column;gap:5px;z-index:2;
  opacity:0;transform:translateX(6px);transition:opacity .18s,transform .18s;
}
.pc:hover .c-acts{opacity:1;transform:translateX(0)}
.c-act{
  width:29px;height:29px;border-radius:7px;
  background:var(--glass);backdrop-filter:blur(8px);
  border:1px solid var(--border);color:var(--txt2);
  display:flex;align-items:center;justify-content:center;
  font-size:11.5px;cursor:pointer;transition:background .15s,color .15s;
}
.c-act:hover{background:var(--p);color:#fff;border-color:var(--p)}
.c-act.fav-on{background:var(--err);color:#fff;border-color:var(--err)}
.c-act.cmp-on{background:var(--p);color:#fff;border-color:var(--p)}

/* card image */
.c-img{
  height:155px;background:var(--surf2);
  display:flex;align-items:center;justify-content:center;overflow:hidden;
}
.c-img img{
  max-height:135px;max-width:88%;object-fit:contain;
  transition:transform .28s ease;
}
.pc:hover .c-img img{transform:scale(1.06)}

/* card body */
.c-body{padding:13px 13px 0;flex:1;display:flex;flex-direction:column}
.c-name{
  font-size:12.5px;font-weight:500;line-height:1.42;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;
  overflow:hidden;min-height:36px;margin-bottom:8px;color:var(--txt);
}
.c-stars{color:#FBBF24;font-size:11.5px;letter-spacing:.5px}
.c-rating{display:flex;align-items:center;gap:5px;font-size:11.5px;color:var(--txt2);margin-bottom:7px}
.c-pricerow{display:flex;align-items:baseline;gap:6px;margin-bottom:7px}
.c-price{font-size:15px;font-weight:700;color:var(--p);font-family:var(--mono)}
.c-orig{font-size:11.5px;color:var(--txt3);text-decoration:line-through}
.c-disc{font-size:10.5px;font-weight:700;color:var(--ok);background:rgba(16,185,129,.1);border-radius:4px;padding:1px 5px}
.c-meta{font-size:11.5px;color:var(--txt2);display:flex;align-items:center;gap:5px;margin-bottom:3px}
.c-meta i{color:var(--txt3);font-size:10px}

/* card footer */
.c-foot{
  padding:11px 13px;border-top:1px solid var(--border2);
  display:flex;gap:6px;margin-top:auto;
}
.c-fbtn{
  flex:1;padding:7px;border-radius:7px;font-size:11.5px;font-weight:600;
  display:flex;align-items:center;justify-content:center;gap:4px;
  transition:background .15s;cursor:pointer;border:none;
}
.c-fb-p{background:var(--p);color:#fff}
.c-fb-p:hover{background:var(--p-d)}
.c-fb-o{background:var(--surf2);color:var(--txt2)}
.c-fb-o:hover{background:var(--p-xl);color:var(--p)}

/* ═══════════════════════════════════
   PAGINATION
═══════════════════════════════════ */
.pager{display:flex;justify-content:center;align-items:center;gap:5px;margin-top:30px}
.pg-btn{
  width:35px;height:35px;border-radius:7px;
  display:flex;align-items:center;justify-content:center;
  font-size:13px;font-weight:500;cursor:pointer;
  border:1px solid var(--border);background:var(--surf);color:var(--txt2);
  transition:background .15s,color .15s,border-color .15s;
}
.pg-btn:hover{border-color:var(--p);color:var(--p)}
.pg-btn.on{background:var(--p);color:#fff;border-color:var(--p)}

/* ═══════════════════════════════════
   MODAL
═══════════════════════════════════ */
.m-ov{
  position:fixed;inset:0;z-index:400;
  background:rgba(8,14,26,.65);backdrop-filter:blur(6px);
  display:flex;align-items:center;justify-content:center;
  opacity:0;pointer-events:none;transition:opacity .2s;padding:18px;
}
.m-ov.open{opacity:1;pointer-events:all}
.modal{
  background:var(--surf);border-radius:var(--r-lg);
  max-width:620px;width:100%;border:1px solid var(--border);
  box-shadow:var(--sh-lg);max-height:88vh;overflow-y:auto;
  transform:scale(.94);transition:transform .2s var(--ease);
}
.m-ov.open .modal{transform:scale(1)}
.m-hd{
  padding:18px 22px;border-bottom:1px solid var(--border);
  display:flex;align-items:center;justify-content:space-between;
  position:sticky;top:0;background:var(--surf);z-index:1;
}
.m-title{font-size:14.5px;font-weight:600}
.m-close{color:var(--txt3);font-size:17px;cursor:pointer;padding:4px;border-radius:6px;transition:color .15s,background .15s}
.m-close:hover{color:var(--txt);background:var(--surf2)}
.m-body{padding:22px}
.m-img{width:100%;max-height:230px;object-fit:contain;border-radius:9px;background:var(--surf2);margin-bottom:18px}
.m-price{font-size:25px;font-weight:800;color:var(--p);font-family:var(--mono);margin-bottom:4px}
.m-name{font-size:13.5px;font-weight:500;line-height:1.5;margin-bottom:15px;color:var(--txt2)}
.m-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:18px}
.mf{background:var(--surf2);border-radius:8px;padding:11px 13px}
.mf-l{font-size:10px;color:var(--txt3);text-transform:uppercase;letter-spacing:.05em;margin-bottom:3px}
.mf-v{font-size:12.5px;font-weight:600}
.m-acts{display:flex;gap:9px}

/* ═══════════════════════════════════
   COMPARE DRAWER
═══════════════════════════════════ */
.cmp-drawer{
  position:fixed;bottom:0;left:var(--sw);right:0;
  background:var(--surf);border-top:2px solid var(--p);
  padding:13px 26px;display:flex;align-items:center;gap:14px;z-index:150;
  transform:translateY(100%);transition:transform .3s var(--ease);
  box-shadow:0 -6px 28px var(--p-glow);
}
.cmp-drawer.show{transform:translateY(0)}
.cmp-lbl{font-size:12.5px;font-weight:700;color:var(--p);white-space:nowrap}
.cmp-slots{display:flex;gap:9px;flex:1}
.cmp-slot{
  height:42px;min-width:110px;flex:1;max-width:190px;
  border-radius:8px;border:2px dashed var(--border);
  display:flex;align-items:center;justify-content:center;
  font-size:11.5px;color:var(--txt3);padding:0 10px;gap:5px;
}
.cmp-slot.filled{border-style:solid;border-color:var(--p-xl);background:var(--p-xl);color:var(--p);font-weight:500}

/* ═══════════════════════════════════
   DASHBOARD KPIs
═══════════════════════════════════ */
.kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-bottom:26px}
.kpi{
  background:var(--surf);border:1px solid var(--border);
  border-radius:var(--r);padding:19px;position:relative;overflow:hidden;
  transition:transform .18s,box-shadow .18s;
}
.kpi:hover{transform:translateY(-3px);box-shadow:var(--sh-md)}
.kpi-ico{width:38px;height:38px;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:17px;margin-bottom:13px}
.kpi-v{font-size:24px;font-weight:700;font-family:var(--mono);margin-bottom:2px}
.kpi-l{font-size:11.5px;color:var(--txt2);margin-bottom:6px}
.kpi-t{font-size:10.5px;font-weight:600;display:flex;align-items:center;gap:4px}
.kt-up{color:var(--ok)}.kt-dn{color:var(--err)}.kt-n{color:var(--txt3)}

/* ═══════════════════════════════════
   CHARTS
═══════════════════════════════════ */
.c2{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:18px}
.cc{background:var(--surf);border:1px solid var(--border);border-radius:var(--r);padding:18px}
.cc-t{font-size:13px;font-weight:600;margin-bottom:2px}
.cc-s{font-size:11px;color:var(--txt2);margin-bottom:14px}
.cw{position:relative;height:195px}
.cw.tall{height:250px}

/* ═══════════════════════════════════
   HISTORY
═══════════════════════════════════ */
.hist-list{display:flex;flex-direction:column;gap:6px}
.hi{
  display:flex;align-items:center;gap:12px;
  background:var(--surf);border:1px solid var(--border);
  border-radius:9px;padding:12px 15px;cursor:pointer;
  transition:border-color .15s,background .15s;
}
.hi:hover{border-color:var(--p);background:var(--p-xl)}
.hi-q{font-size:13px;font-weight:500;flex:1}
.hi-cnt{font-size:11px;font-weight:600;background:var(--surf2);color:var(--txt2);border-radius:20px;padding:2px 9px}
.hi-t{font-size:11px;color:var(--txt3)}

/* ═══════════════════════════════════
   EXPORT
═══════════════════════════════════ */
.exp-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:13px}
.exp-c{
  background:var(--surf);border:1px solid var(--border);
  border-radius:var(--r);padding:22px 18px;
  display:flex;flex-direction:column;align-items:center;text-align:center;
  cursor:pointer;transition:border-color .18s,transform .18s,box-shadow .18s;
}
.exp-c:hover{border-color:var(--p);transform:translateY(-3px);box-shadow:var(--sh-md)}
.exp-ico{font-size:28px;margin-bottom:10px}
.exp-n{font-size:13px;font-weight:600;margin-bottom:3px}
.exp-d{font-size:11px;color:var(--txt2)}

/* ═══════════════════════════════════
   SETTINGS
═══════════════════════════════════ */
.s-sec{background:var(--surf);border:1px solid var(--border);border-radius:var(--r);margin-bottom:14px}
.s-sh{padding:14px 18px;border-bottom:1px solid var(--border);font-size:12.5px;font-weight:600;color:var(--txt2);display:flex;align-items:center;gap:7px}
.s-row{display:flex;align-items:center;justify-content:space-between;padding:13px 18px;border-bottom:1px solid var(--border2)}
.s-row:last-child{border-bottom:none}
.s-ti{font-size:13px;font-weight:500;margin-bottom:2px}
.s-su{font-size:11.5px;color:var(--txt3)}

/* ═══════════════════════════════════
   EMPTY STATES
═══════════════════════════════════ */
.empty{text-align:center;padding:56px 20px;display:flex;flex-direction:column;align-items:center}
.empty svg{margin-bottom:18px;opacity:.75}
.empty-t{font-size:16px;font-weight:600;margin-bottom:6px}
.empty-s{font-size:13px;color:var(--txt2);max-width:300px;margin-bottom:18px}

/* ═══════════════════════════════════
   TOAST
═══════════════════════════════════ */
.toast-wrap{position:fixed;bottom:26px;right:26px;display:flex;flex-direction:column;gap:7px;z-index:500;pointer-events:none}
.toast{
  display:flex;align-items:center;gap:9px;
  background:var(--surf);border:1px solid var(--border);
  border-radius:9px;padding:11px 15px;box-shadow:var(--sh-lg);
  font-size:13px;font-weight:500;pointer-events:all;min-width:230px;
  animation:tin .22s var(--ease);
}
@keyframes tin{from{opacity:0;transform:translateX(20px)}to{opacity:1;transform:translateX(0)}}
.t-ok i{color:var(--ok)}.t-info i{color:var(--p)}.t-err i{color:var(--err)}

/* ═══════════════════════════════════
   SCROLL REVEAL
═══════════════════════════════════ */
.rv{opacity:0;transform:translateY(16px);transition:opacity .38s ease,transform .38s ease}
.rv.vis{opacity:1;transform:translateY(0)}

/* ═══════════════════════════════════
   FOOTER
═══════════════════════════════════ */
.footer{
  text-align:center;padding:18px 26px 24px;
  color:var(--txt3);font-size:11.5px;
  border-top:1px solid var(--border);margin-top:auto;
}
.footer a{color:var(--p)}
.footer strong{color:var(--txt2)}
</style>
</head>
<body>

<!-- ════════════ SIDEBAR ════════════ -->
<aside class="sb">
  <div class="sb-logo">
    <div class="sb-mark">🛍️</div>
    <div>
      <div class="sb-name">Daraz Intel</div>
      <div class="sb-sub">Product Intelligence</div>
    </div>
    <div class="live-pill"><span class="live-dot"></span>LIVE</div>
  </div>

  <div class="sb-section">
    <div class="sb-label">Main</div>
    <button class="nav-btn on" onclick="show('search',this)"><i class="fas fa-search"></i>Search</button>
    <button class="nav-btn" onclick="show('dashboard',this)"><i class="fas fa-chart-pie"></i>Dashboard<span class="nb" id="nb-p">0</span></button>
    <button class="nav-btn" onclick="show('analytics',this)"><i class="fas fa-chart-bar"></i>Analytics</button>
  </div>

  <div class="sb-section" style="margin-top:8px">
    <div class="sb-label">Data</div>
    <button class="nav-btn" onclick="show('downloads',this)"><i class="fas fa-download"></i>Downloads</button>
    <button class="nav-btn" onclick="show('history',this)"><i class="fas fa-history"></i>History<span class="nb" id="nb-h">0</span></button>
    <button class="nav-btn" onclick="show('favorites',this)"><i class="fas fa-heart"></i>Favorites<span class="nb" id="nb-f">0</span></button>
  </div>

  <div class="sb-section" style="margin-top:8px">
    <div class="sb-label">System</div>
    <button class="nav-btn" onclick="show('settings',this)"><i class="fas fa-cog"></i>Settings</button>
  </div>

  <div class="sb-bottom">
    <div class="theme-row">
      <span style="display:flex;align-items:center;gap:8px">
        <i class="fas fa-moon" style="color:var(--txt3);font-size:13px"></i>Dark mode
      </span>
      <button class="pill" id="dpill" onclick="toggleDark()"><div class="thumb"></div></button>
    </div>
    <div class="profile">
      <div class="avatar">D</div>
      <div>
        <div class="p-name">Developer</div>
        <div class="p-role">Final Project</div>
      </div>
      <i class="fas fa-chevron-right" style="margin-left:auto;color:var(--txt3);font-size:10px"></i>
    </div>
  </div>
</aside>

<!-- ════════════ MAIN ════════════ -->
<main class="main">
  <header class="topbar">
    <div class="tb-title" id="tb-title">Search Products</div>
    <div style="display:flex;align-items:center;gap:7px">
      <button class="ib" onclick="show('favorites')" title="Favorites"><i class="fas fa-heart"></i></button>
      <button class="ib" onclick="toggleDark()" title="Theme"><i class="fas fa-moon" id="theme-i"></i></button>
    </div>
  </header>

  <!-- ░░ SEARCH PAGE ░░ -->
  <div class="pg" id="pg-search">
    <!-- Hero -->
    <div class="hero">
      <div class="hero-eye">Daraz Product Intelligence</div>
      <h1 class="hero-h1">Find any product<br>on Daraz instantly</h1>
      <p class="hero-p">Real-time scraping · Live price analytics · Export to CSV &amp; JSON</p>

      <form onsubmit="doSearch(event)">
        <div class="sb-wrap">
          <i class="fas fa-search s-icon"></i>
          <input class="s-inp" id="s-inp" placeholder="Search for any product…" autocomplete="off" oninput="onType(this.value)">
          <button type="submit" class="s-btn"><i class="fas fa-search"></i>Search</button>
          <div class="sug-box" id="sug-box"></div>
        </div>
        <div class="s-opts">
          <select id="pg-sel">
            <option value="1">1 page · ~40 results</option>
            <option value="2">2 pages · ~80 results</option>
            <option value="3">3 pages · ~120 results</option>
          </select>
        </div>
      </form>

      <div class="pops">
        <span class="pop-label">Popular:</span>
        <span class="ch" onclick="qs('wireless mouse')"><i class="fas fa-mouse"></i> Wireless Mouse</span>
        <span class="ch" onclick="qs('iphone case')"><i class="fab fa-apple"></i> iPhone Case</span>
        <span class="ch" onclick="qs('laptop')"><i class="fas fa-laptop"></i> Laptop</span>
        <span class="ch" onclick="qs('gaming headphones')"><i class="fas fa-headphones"></i> Headphones</span>
        <span class="ch" onclick="qs('smart watch')"><i class="fas fa-clock"></i> Smart Watch</span>
        <span class="ch" onclick="qs('earbuds')"><i class="fas fa-music"></i> Earbuds</span>
      </div>
    </div>

    <!-- Live stats -->
    <div class="stats-row">
      <div class="stat-c rv"><div class="stat-ico"><i class="fas fa-box-open"></i></div><div class="stat-val" id="ls-n">0</div><div class="stat-lbl">Products found</div><div class="stat-dl" id="ls-nd">ready</div></div>
      <div class="stat-c rv"><div class="stat-ico"><i class="fas fa-tag"></i></div><div class="stat-val" id="ls-p">Rs. 0</div><div class="stat-lbl">Average price</div><div class="stat-dl" id="ls-pd">—</div></div>
      <div class="stat-c rv"><div class="stat-ico"><i class="fas fa-star"></i></div><div class="stat-val" id="ls-r">0.0</div><div class="stat-lbl">Avg rating</div><div class="stat-dl">out of 5</div></div>
      <div class="stat-c rv"><div class="stat-ico"><i class="fas fa-bolt"></i></div><div class="stat-val" id="ls-t">0s</div><div class="stat-lbl">Scrape time</div><div class="stat-dl" id="ls-td">—</div></div>
    </div>

    <!-- Progress panel -->
    <div id="prog-panel">
      <div class="prog-head">
        <div class="prog-spin"><i class="fas fa-spider"></i></div>
        <div><h3 id="prog-h">Connecting to Daraz…</h3><p id="prog-q">Preparing engine</p></div>
      </div>
      <div class="prog-steps">
        <div class="prog-step"><div class="step-row"><span>Connecting to Daraz</span><span class="step-pct" id="p1t">0%</span></div><div class="tr"><div class="tf" id="p1"></div></div></div>
        <div class="prog-step"><div class="step-row"><span>Collecting products</span><span class="step-pct" id="p2t">0%</span></div><div class="tr"><div class="tf" id="p2"></div></div></div>
        <div class="prog-step"><div class="step-row"><span>Extracting prices &amp; ratings</span><span class="step-pct" id="p3t">0%</span></div><div class="tr"><div class="tf" id="p3"></div></div></div>
        <div class="prog-step"><div class="step-row"><span>Building product cards</span><span class="step-pct" id="p4t">0%</span></div><div class="tr"><div class="tf" id="p4"></div></div></div>
      </div>
      <div class="log-box" id="log-box">
        <span class="lt">[0.0s]</span> Initialising scrape engine…
      </div>
    </div>

    <!-- Skeleton -->
    <div id="skel" style="display:none">
      <div class="skel-grid">
        {% for _ in range(8) %}
        <div class="skel-card"><div class="sk sk-img"></div><div class="sk sk-ln" style="width:85%"></div><div class="sk sk-ln" style="width:60%"></div><div class="sk sk-ln" style="width:45%"></div></div>
        {% endfor %}
      </div>
    </div>

    <!-- Results -->
    <div id="res-wrap" style="display:none">
      <div class="sstrip" id="sstrip"></div>
      <div class="toolbar">
        <div class="tb-l"><span id="res-lbl" style="font-size:13px;font-weight:600;color:var(--txt2)"></span></div>
        <div class="tb-r">
          <select class="sel" onchange="sortP(this.value)">
            <option value="">Sort: Relevance</option>
            <option value="pa">Price ↑</option>
            <option value="pd">Price ↓</option>
            <option value="rd">Top Rated</option>
            <option value="vd">Most Reviews</option>
          </select>
          <button class="btn btn-o btn-sm" onclick="toggleFP()"><i class="fas fa-sliders-h"></i> Filter</button>
        </div>
      </div>
      <div class="fp" id="fp">
        <div class="fp-grid">
          <div><label>Min Price (Rs.)</label><input type="number" id="f-min" placeholder="0"></div>
          <div><label>Max Price (Rs.)</label><input type="number" id="f-max" placeholder="999999"></div>
          <div><label>Min Rating</label><select id="f-rat"><option value="0">Any</option><option value="3">3★+</option><option value="4">4★+</option><option value="4.5">4.5★+</option></select></div>
          <div><label>Brand</label><input type="text" id="f-br" placeholder="e.g. Samsung"></div>
        </div>
        <div class="fp-btns">
          <button class="btn btn-p btn-sm" onclick="applyF()"><i class="fas fa-check"></i> Apply</button>
          <button class="btn btn-o btn-sm" onclick="clearF()"><i class="fas fa-times"></i> Clear</button>
        </div>
      </div>
      <div class="pgrid" id="pgrid"></div>
      <div class="pager" id="pager"></div>
    </div>

    <!-- Empty -->
    <div id="empty-s" class="empty">
      <svg width="110" height="110" viewBox="0 0 110 110" fill="none">
        <circle cx="55" cy="55" r="52" fill="var(--p-xl)"/>
        <circle cx="49" cy="47" r="20" stroke="var(--p)" stroke-width="3.5" fill="none"/>
        <line x1="64" y1="62" x2="80" y2="78" stroke="var(--p)" stroke-width="4.5" stroke-linecap="round"/>
        <circle cx="49" cy="47" r="12" fill="var(--p)" opacity=".1"/>
      </svg>
      <div class="empty-t">Search for any product</div>
      <div class="empty-s">Type a product name above. We'll scrape Daraz in real-time and show you live progress.</div>
    </div>
  </div>

  <!-- ░░ DASHBOARD ░░ -->
  <div class="pg" id="pg-dashboard" style="display:none">
    <div class="pg-head"><div class="pg-title">Dashboard</div><div class="pg-sub">Overview of your current search results</div></div>
    <div class="kpi-grid" id="kpi-grid"></div>
    <div class="c2">
      <div class="cc rv"><div class="cc-t">Price Comparison</div><div class="cc-s">Top 15 products</div><div class="cw"><canvas id="ch-bar"></canvas></div></div>
      <div class="cc rv"><div class="cc-t">Rating Distribution</div><div class="cc-s">Products by star rating</div><div class="cw"><canvas id="ch-donut"></canvas></div></div>
    </div>
  </div>

  <!-- ░░ ANALYTICS ░░ -->
  <div class="pg" id="pg-analytics" style="display:none">
    <div class="pg-head"><div class="pg-title">Analytics</div><div class="pg-sub">Deep product insights from your last search</div></div>
    <div class="c2">
      <div class="cc rv"><div class="cc-t">Price Distribution</div><div class="cc-s">Histogram of prices</div><div class="cw tall"><canvas id="ch-hist"></canvas></div></div>
      <div class="cc rv"><div class="cc-t">Rating Breakdown</div><div class="cc-s">Count per star</div><div class="cw tall"><canvas id="ch-rbar"></canvas></div></div>
      <div class="cc rv"><div class="cc-t">Top Brands</div><div class="cc-s">Most listed brands</div><div class="cw tall"><canvas id="ch-brand"></canvas></div></div>
      <div class="cc rv"><div class="cc-t">Price vs Rating</div><div class="cc-s">Does price affect quality?</div><div class="cw tall"><canvas id="ch-scat"></canvas></div></div>
    </div>
    <div class="cc rv" style="margin-bottom:18px"><div class="cc-t">Top 10 Products by Reviews</div><div class="cc-s">Most reviewed in current results</div><div class="cw tall"><canvas id="ch-rev"></canvas></div></div>
  </div>

  <!-- ░░ DOWNLOADS ░░ -->
  <div class="pg" id="pg-downloads" style="display:none">
    <div class="pg-head"><div class="pg-title">Downloads</div><div class="pg-sub">Export your scraped data</div></div>
    <div id="dl-empty" class="empty">
      <svg width="100" height="100" viewBox="0 0 100 100" fill="none">
        <circle cx="50" cy="50" r="46" fill="var(--p-xl)"/>
        <rect x="30" y="26" width="40" height="48" rx="5" fill="var(--p)" opacity=".12"/>
        <path d="M40 46h20M40 54h14M50 32v14l6-6" stroke="var(--p)" stroke-width="2.5" stroke-linecap="round"/>
      </svg>
      <div class="empty-t">Nothing to export yet</div>
      <div class="empty-s">Search for products first, then come back here to download your results.</div>
      <button class="btn btn-p" onclick="show('search')"><i class="fas fa-search"></i> Start searching</button>
    </div>
    <div id="dl-content" style="display:none">
      <div style="background:var(--surf);border:1px solid var(--border);border-radius:var(--r);padding:16px 20px;margin-bottom:18px;font-size:13px;color:var(--txt2)" id="dl-info"></div>
      <div class="exp-grid">
        <div class="exp-c" onclick="doExport('csv')"><div class="exp-ico">📊</div><div class="exp-n">CSV File</div><div class="exp-d">Excel, Google Sheets, Numbers</div></div>
        <div class="exp-c" onclick="doExport('json')"><div class="exp-ico">📦</div><div class="exp-n">JSON File</div><div class="exp-d">Developers &amp; APIs</div></div>
        <div class="exp-c" onclick="toast('Excel coming soon — install openpyxl','info')"><div class="exp-ico">📗</div><div class="exp-n">Excel (.xlsx)</div><div class="exp-d" style="color:var(--warn)">Coming soon</div></div>
        <div class="exp-c" onclick="toast('PDF report coming soon','info')"><div class="exp-ico">📄</div><div class="exp-n">PDF Report</div><div class="exp-d" style="color:var(--warn)">Coming soon</div></div>
      </div>
    </div>
  </div>

  <!-- ░░ HISTORY ░░ -->
  <div class="pg" id="pg-history" style="display:none">
    <div class="pg-head"><div class="pg-title">Search History</div><div class="pg-sub">Click any search to run it again instantly</div></div>
    <div class="hist-list" id="hist-list"></div>
    <div id="hist-empty" class="empty" style="display:none">
      <svg width="100" height="100" viewBox="0 0 100 100" fill="none">
        <circle cx="50" cy="50" r="46" fill="var(--p-xl)"/>
        <path d="M50 28v22l11 11" stroke="var(--p)" stroke-width="3.5" stroke-linecap="round"/>
        <circle cx="50" cy="50" r="21" stroke="var(--p)" stroke-width="3" fill="none"/>
      </svg>
      <div class="empty-t">No history yet</div>
      <div class="empty-s">Your searches will automatically appear here.</div>
    </div>
  </div>

  <!-- ░░ FAVORITES ░░ -->
  <div class="pg" id="pg-favorites" style="display:none">
    <div class="pg-head"><div class="pg-title">Favorites</div><div class="pg-sub">Products you saved with ♥</div></div>
    <div class="pgrid" id="fav-grid"></div>
    <div id="fav-empty" class="empty">
      <svg width="100" height="100" viewBox="0 0 100 100" fill="none">
        <circle cx="50" cy="50" r="46" fill="var(--p-xl)"/>
        <path d="M50 70C50 70 26 54 26 38C26 30 33 24 41 26C45 27 49 31 50 34C51 31 55 27 59 26C67 24 74 30 74 38C74 54 50 70 50 70Z" fill="none" stroke="var(--p)" stroke-width="3"/>
      </svg>
      <div class="empty-t">No favorites yet</div>
      <div class="empty-s">Tap the ♥ on any product card to save it here.</div>
    </div>
  </div>

  <!-- ░░ SETTINGS ░░ -->
  <div class="pg" id="pg-settings" style="display:none">
    <div class="pg-head"><div class="pg-title">Settings</div><div class="pg-sub">Customise your experience</div></div>
    <div class="s-sec">
      <div class="s-sh"><i class="fas fa-palette"></i> Appearance</div>
      <div class="s-row"><div><div class="s-ti">Dark mode</div><div class="s-su">Switch between light and dark theme</div></div><button class="pill" id="s-dpill" onclick="toggleDark()"><div class="thumb"></div></button></div>
    </div>
    <div class="s-sec">
      <div class="s-sh"><i class="fas fa-database"></i> Data</div>
      <div class="s-row"><div><div class="s-ti">Clear history &amp; favorites</div><div class="s-su">Remove all locally saved data</div></div><button class="btn btn-o btn-sm" style="color:var(--err);border-color:var(--err)!important" onclick="clearAll()">Clear all</button></div>
    </div>
    <div class="s-sec">
      <div class="s-sh"><i class="fas fa-info-circle"></i> About</div>
      <div class="s-row"><div><div class="s-ti">Daraz Product Intelligence</div><div class="s-su">v3.0 · Final Project · Advanced Python &amp; Web Scraping</div></div><span style="font-size:12px;color:var(--txt3)">Flask + Chart.js</span></div>
    </div>
  </div>

  <footer class="footer">
    <strong>Daraz Product Intelligence</strong> &nbsp;·&nbsp; v3.0 &nbsp;·&nbsp; Built with Python &amp; Flask &nbsp;·&nbsp;
    <a href="http://127.0.0.1:5000">127.0.0.1:5000</a>
  </footer>
</main>

<!-- ════════════ MODAL ════════════ -->
<div class="m-ov" id="m-ov" onclick="closeMod(event)">
  <div class="modal">
    <div class="m-hd"><div class="m-title" id="m-title">Product Details</div><span class="m-close" onclick="closeMod()"><i class="fas fa-times"></i></span></div>
    <div class="m-body" id="m-body"></div>
  </div>
</div>

<!-- ════════════ COMPARE DRAWER ════════════ -->
<div class="cmp-drawer" id="cmp-drawer">
  <span class="cmp-lbl"><i class="fas fa-balance-scale"></i> Compare</span>
  <div class="cmp-slots">
    <div class="cmp-slot" id="cs0">+ Add product</div>
    <div class="cmp-slot" id="cs1">+ Add product</div>
    <div class="cmp-slot" id="cs2">+ Add product</div>
  </div>
  <button class="btn btn-p btn-sm" onclick="runCmp()"><i class="fas fa-eye"></i> Compare</button>
  <button class="btn btn-o btn-sm" onclick="clearCmp()"><i class="fas fa-times"></i></button>
</div>

<!-- ════════════ TOASTS ════════════ -->
<div class="toast-wrap" id="tw"></div>

<!-- ════════════ JAVASCRIPT ════════════ -->
<script>
// ── STATE ────────────────────────────────────────
let ALL = [], FILTERED = [], favs = JSON.parse(localStorage.getItem('dpi_f')||'[]');
let hist = JSON.parse(localStorage.getItem('dpi_h')||'[]');
let cmpIds = [], cPage = 1, PER = 20, charts = {};
const TITLES = {search:'Search Products',dashboard:'Dashboard',analytics:'Analytics',downloads:'Downloads',history:'History',favorites:'Favorites',settings:'Settings'};

// ── DARK MODE ─────────────────────────────────────
(function(){if(localStorage.getItem('dpi_dk')==='1')applyDark(true,false)})();
function applyDark(on,save=true){
  document.documentElement.setAttribute('data-theme',on?'dark':'light');
  ['dpill','s-dpill'].forEach(id=>{const e=document.getElementById(id);if(e){on?e.classList.add('on'):e.classList.remove('on')}});
  document.getElementById('theme-i').className=on?'fas fa-sun':'fas fa-moon';
  if(save)localStorage.setItem('dpi_dk',on?'1':'0');
}
function toggleDark(){const on=document.documentElement.getAttribute('data-theme')!=='dark';applyDark(on);toast(on?'Dark mode on':'Light mode on','info')}

// ── NAVIGATION ────────────────────────────────────
function show(pg,btn){
  ['search','dashboard','analytics','downloads','history','favorites','settings'].forEach(p=>{
    document.getElementById('pg-'+p).style.display=p===pg?'':'none';
  });
  document.querySelectorAll('.nav-btn').forEach(b=>b.classList.remove('on'));
  if(btn)btn.classList.add('on');
  else{
    const map={search:0,dashboard:1,analytics:2,downloads:3,history:4,favorites:5,settings:6};
    const btns=document.querySelectorAll('.nav-btn');
    if(btns[map[pg]])btns[map[pg]].classList.add('on');
  }
  document.getElementById('tb-title').textContent=TITLES[pg]||pg;
  if(pg==='dashboard')renderDB();
  if(pg==='analytics')renderAN();
  if(pg==='history')renderHist();
  if(pg==='favorites')renderFavs();
  if(pg==='downloads')renderDL();
  rv();
}

// ── TOAST ─────────────────────────────────────────
function toast(msg,type='ok'){
  const ic={ok:'fa-check-circle',info:'fa-info-circle',err:'fa-exclamation-circle'};
  const tw=document.getElementById('tw');
  const t=document.createElement('div');
  t.className=`toast t-${type==='error'?'err':type==='success'?'ok':type}`;
  t.innerHTML=`<i class="fas ${ic[type==='error'?'err':type==='success'?'ok':type]||ic.info}"></i><span>${msg}</span>`;
  tw.appendChild(t);
  setTimeout(()=>{t.style.cssText='opacity:0;transform:translateX(20px);transition:all .2s';setTimeout(()=>t.remove(),220)},3000);
}

// ── SUGGESTIONS ───────────────────────────────────
const SUGG=['iPhone 15 Pro','iPhone 15 case','iPhone charger','Samsung Galaxy S24','Samsung earbuds','Samsung TV 55 inch','Laptop Dell i5','Laptop gaming','HP laptop','Wireless mouse','Wireless keyboard','Mechanical keyboard','Smart watch','Smart TV 4K','Power bank 20000mah','Bluetooth speaker','USB hub','Ring light','Gaming headset','Gaming chair','Earbuds wireless','AirPods case'];
function onType(v){
  const box=document.getElementById('sug-box');
  if(!v||v.length<2){box.classList.remove('show');return}
  const m=SUGG.filter(s=>s.toLowerCase().includes(v.toLowerCase())).slice(0,6);
  if(!m.length){box.classList.remove('show');return}
  box.innerHTML=m.map(s=>`<div class="sug-item" onclick="pickSug('${s}')"><i class="fas fa-search"></i>${s}</div>`).join('');
  box.classList.add('show');
}
function pickSug(v){document.getElementById('s-inp').value=v;document.getElementById('sug-box').classList.remove('show')}
document.addEventListener('click',e=>{if(!e.target.closest('.sb-wrap'))document.getElementById('sug-box').classList.remove('show')});

// ── SEARCH ────────────────────────────────────────
function qs(t){document.getElementById('s-inp').value=t;doSearch(null)}
function doSearch(e){
  if(e)e.preventDefault();
  const q=document.getElementById('s-inp').value.trim();
  const pages=document.getElementById('pg-sel').value;
  if(!q){toast('Please enter a product name','err');return}
  document.getElementById('sug-box').classList.remove('show');
  document.getElementById('empty-s').style.display='none';
  document.getElementById('res-wrap').style.display='none';
  document.getElementById('skel').style.display='none';
  document.getElementById('prog-panel').style.display='block';
  document.getElementById('prog-h').textContent='Connecting to Daraz…';
  document.getElementById('prog-q').textContent=`"${q}" · ${pages} page(s)`;

  // animated steps
  const bars=[['p1','p1t'],[`p2`,`p2t`],[`p3`,`p3t`],[`p4`,`p4t`]];
  const targets=[100,75,50,25];
  bars.forEach(([b,t],i)=>{
    setTimeout(()=>{
      let v=0;
      const iv=setInterval(()=>{
        v=Math.min(v+2,targets[i]);
        document.getElementById(b).style.width=v+'%';
        document.getElementById(t).textContent=v+'%';
        if(v>=targets[i])clearInterval(iv);
      },18);
    },i*550);
  });

  // log messages
  const logs=[[150,'🔌 Connecting to Daraz servers…'],[700,'✅ Connection established'],[1300,'📦 Fetching product listings…'],[2100,'💰 Extracting prices & ratings…'],[2800,'🏷  Processing product data…'],[3500,'🖼  Loading product images…'],[4100,'✨ Building cards…']];
  const lb=document.getElementById('log-box');lb.innerHTML='';
  const t0=Date.now();
  logs.forEach(([ms,msg])=>setTimeout(()=>{
    const s=((Date.now()-t0)/1000).toFixed(1);
    lb.innerHTML+=`<div><span class="lt">[${s}s]</span> <span class="${msg.startsWith('✅')||msg.startsWith('✨')?'lok':''}">${msg}</span></div>`;
    lb.scrollTop=lb.scrollHeight;
  },ms));

  setTimeout(()=>document.getElementById('skel').style.display='block',2000);

  const t1=Date.now();
  fetch('/api/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:q,pages:parseInt(pages)})})
  .then(r=>r.json())
  .then(d=>{
    const el=((Date.now()-t1)/1000).toFixed(1);
    bars.forEach(([b,bt])=>{document.getElementById(b).style.width='100%';document.getElementById(bt).textContent='100%'});
    lb.innerHTML+=`<div><span class="lt">[${el}s]</span> <span class="lok">✅ Done! ${d.products.length} products loaded.</span></div>`;
    setTimeout(()=>{
      document.getElementById('prog-panel').style.display='none';
      document.getElementById('skel').style.display='none';
      ALL=d.products; FILTERED=[...ALL]; cPage=1;
      renderResults();
      updateLS(d.stats,el);
      saveHist(q,d.products.length);
      toast(`✅ ${d.products.length} products found in ${el}s`,'ok');
    },500);
  })
  .catch(err=>{
    document.getElementById('prog-panel').style.display='none';
    document.getElementById('skel').style.display='none';
    document.getElementById('empty-s').style.display='';
    toast('Search failed — check console','err');
    console.error(err);
  });
}

// ── RENDER RESULTS ────────────────────────────────
function renderResults(){
  document.getElementById('res-wrap').style.display='';
  document.getElementById('empty-s').style.display='none';
  const slice=FILTERED.slice((cPage-1)*PER,cPage*PER);
  document.getElementById('res-lbl').textContent=`${FILTERED.length} products${FILTERED.length<ALL.length?' (filtered)':''}`;
  // stats strip
  const pr=FILTERED.filter(p=>p.price_num),ra=FILTERED.filter(p=>p.rating_num);
  const ps=pr.map(p=>p.price_num),rs=ra.map(p=>p.rating_num);
  document.getElementById('sstrip').innerHTML=`
    <div class="sc"><div class="sc-v">${FILTERED.length}</div><div class="sc-l">Products</div></div>
    <div class="sc"><div class="sc-v">Rs.${ps.length?Math.round(ps.reduce((a,b)=>a+b)/ps.length).toLocaleString():'—'}</div><div class="sc-l">Avg Price</div></div>
    <div class="sc"><div class="sc-v">Rs.${ps.length?Math.min(...ps).toLocaleString():'—'}</div><div class="sc-l">Lowest</div></div>
    <div class="sc"><div class="sc-v">Rs.${ps.length?Math.max(...ps).toLocaleString():'—'}</div><div class="sc-l">Highest</div></div>
    <div class="sc"><div class="sc-v">${rs.length?(rs.reduce((a,b)=>a+b)/rs.length).toFixed(1):'—'}</div><div class="sc-l">Avg Rating</div></div>`;
  document.getElementById('pgrid').innerHTML=slice.map((p,i)=>cardHTML(p,i)).join('');
  renderPager();rv();
}

function cardHTML(p,i){
  const iF=favs.includes(p.id),iC=cmpIds.includes(p.id);
  const or=p.original_price?parseFloat(p.original_price.replace(/[^0-9.]/g,'')):0;
  const disc=or&&p.price_num&&or>p.price_num?Math.round((1-p.price_num/or)*100):0;
  return`<div class="pc rv" id="pc-${p.id}" style="animation-delay:${i*30}ms">
  <div class="c-badges">${(p.badges||[]).map(b=>`<span class="c-bdg">${b}</span>`).join('')}</div>
  <div class="c-acts">
    <button class="c-act ${iF?'fav-on':''}" onclick="tFav('${p.id}')" id="fb-${p.id}" title="Favorite"><i class="fas fa-heart"></i></button>
    <button class="c-act ${iC?'cmp-on':''}" onclick="tCmp('${p.id}')" id="cb-${p.id}" title="Compare"><i class="fas fa-balance-scale"></i></button>
    <button class="c-act" onclick="shareP('${p.id}')" title="Share"><i class="fas fa-share-alt"></i></button>
  </div>
  <div class="c-img"><img src="${p.image||''}" alt="${esc(p.name)}" onerror="this.style.display='none'"></div>
  <div class="c-body">
    <div class="c-name">${esc(p.name)}</div>
    <div class="c-rating"><span class="c-stars">${p.stars||'☆☆☆☆☆'}</span><span>${p.rating||'—'}</span><span style="color:var(--txt3)">(${p.review_count||0})</span></div>
    <div class="c-pricerow">
      <span class="c-price">${p.price||'—'}</span>
      ${p.original_price?`<span class="c-orig">${p.original_price}</span>`:''}
      ${disc>0?`<span class="c-disc">${disc}% off</span>`:''}
    </div>
    <div class="c-meta"><i class="fas fa-tag"></i>${esc(p.brand||'—')}</div>
    <div class="c-meta"><i class="fas fa-map-marker-alt"></i>${esc(p.location||'—')}</div>
  </div>
  <div class="c-foot">
    <button class="c-fbtn c-fb-o" onclick="openMod('${p.id}')"><i class="fas fa-eye"></i> Details</button>
    <a href="${p.product_url||'#'}" target="_blank" class="c-fbtn c-fb-p" style="text-decoration:none"><i class="fas fa-external-link-alt"></i> View</a>
  </div>
</div>`;
}

function renderPager(){
  const tot=Math.ceil(FILTERED.length/PER);
  const pg=document.getElementById('pager');
  if(tot<=1){pg.innerHTML='';return}
  let h='';
  if(cPage>1)h+=`<button class="pg-btn" onclick="goP(${cPage-1})"><i class="fas fa-chevron-left"></i></button>`;
  for(let i=1;i<=tot;i++){
    if(i===1||i===tot||Math.abs(i-cPage)<=1)h+=`<button class="pg-btn ${i===cPage?'on':''}" onclick="goP(${i})">${i}</button>`;
    else if(Math.abs(i-cPage)===2)h+=`<span style="padding:0 3px;color:var(--txt3)">…</span>`;
  }
  if(cPage<tot)h+=`<button class="pg-btn" onclick="goP(${cPage+1})"><i class="fas fa-chevron-right"></i></button>`;
  pg.innerHTML=h;
}
function goP(n){cPage=n;renderResults();window.scrollTo({top:0,behavior:'smooth'})}

// ── SORT & FILTER ─────────────────────────────────
function sortP(v){
  FILTERED.sort((a,b)=>{
    if(v==='pa')return(a.price_num||1e9)-(b.price_num||1e9);
    if(v==='pd')return(b.price_num||0)-(a.price_num||0);
    if(v==='rd')return(b.rating_num||0)-(a.rating_num||0);
    if(v==='vd')return(b.review_num||0)-(a.review_num||0);
    return 0;
  });
  cPage=1;renderResults();
}
function toggleFP(){const f=document.getElementById('fp');f.style.display=f.style.display==='none'?'':'none'}
function applyF(){
  const mn=parseFloat(document.getElementById('f-min').value)||0;
  const mx=parseFloat(document.getElementById('f-max').value)||1e9;
  const mr=parseFloat(document.getElementById('f-rat').value)||0;
  const br=document.getElementById('f-br').value.trim().toLowerCase();
  FILTERED=ALL.filter(p=>{
    if(p.price_num&&(p.price_num<mn||p.price_num>mx))return false;
    if(mr&&(!p.rating_num||p.rating_num<mr))return false;
    if(br&&!(p.brand||'').toLowerCase().includes(br))return false;
    return true;
  });
  cPage=1;renderResults();
  toast(`${FILTERED.length} products match your filters`,'info');
}
function clearF(){
  ['f-min','f-max','f-br'].forEach(id=>document.getElementById(id).value='');
  document.getElementById('f-rat').value='0';
  FILTERED=[...ALL];cPage=1;renderResults();toast('Filters cleared','info');
}

// ── FAVORITES ─────────────────────────────────────
function tFav(id){
  const i=favs.indexOf(id);
  i===-1?(favs.push(id),toast('❤️ Saved to favorites','ok')):(favs.splice(i,1),toast('Removed from favorites','info'));
  localStorage.setItem('dpi_f',JSON.stringify(favs));
  const b=document.getElementById('fb-'+id);
  if(b)favs.includes(id)?b.classList.add('fav-on'):b.classList.remove('fav-on');
  document.getElementById('nb-f').textContent=favs.length||'0';
}
function renderFavs(){
  const g=document.getElementById('fav-grid'),e=document.getElementById('fav-empty');
  const fp=ALL.filter(p=>favs.includes(p.id));
  if(!fp.length){g.innerHTML='';e.style.display='';return}
  e.style.display='none';g.innerHTML=fp.map((p,i)=>cardHTML(p,i)).join('');rv();
}

// ── COMPARE ───────────────────────────────────────
function tCmp(id){
  const i=cmpIds.indexOf(id);
  if(i!==-1)cmpIds.splice(i,1);
  else if(cmpIds.length<3)cmpIds.push(id);
  else{toast('Max 3 products for compare','err');return}
  [0,1,2].forEach(j=>{
    const sl=document.getElementById('cs'+j);
    const pid=cmpIds[j];
    if(pid){const p=ALL.find(x=>x.id===pid);sl.textContent=(p?.name||'').slice(0,22)+'…';sl.classList.add('filled')}
    else{sl.textContent='+ Add product';sl.classList.remove('filled')}
  });
  document.getElementById('cmp-drawer').classList.toggle('show',cmpIds.length>0);
  const b=document.getElementById('cb-'+id);
  if(b)cmpIds.includes(id)?b.classList.add('cmp-on'):b.classList.remove('cmp-on');
}
function clearCmp(){
  cmpIds=[];document.getElementById('cmp-drawer').classList.remove('show');
  document.querySelectorAll('.c-act').forEach(b=>b.classList.remove('cmp-on'));
}
function runCmp(){
  const ps=cmpIds.map(id=>ALL.find(p=>p.id===id)).filter(Boolean);
  if(ps.length<2){toast('Add at least 2 products to compare','err');return}
  const flds=[['price','Price'],['rating','Rating'],['review_count','Reviews'],['brand','Brand'],['location','Location']];
  let h=`<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:12.5px">
    <tr>${ps.map(p=>`<th style="padding:10px 12px;text-align:center;border-bottom:2px solid var(--border);font-weight:600;color:var(--txt)">${p.name.slice(0,26)}…</th>`).join('')}</tr>`;
  flds.forEach(([f,l])=>{
    h+=`<tr style="background:var(--surf2)"><td colspan="${ps.length}" style="padding:8px 12px;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--txt3)">${l}</td></tr>`;
    h+=`<tr>${ps.map(p=>`<td style="padding:9px 12px;text-align:center;font-weight:500;border-bottom:1px solid var(--border2)">${p[f]||'—'}</td>`).join('')}</tr>`;
  });
  h+='</table></div>';
  document.getElementById('m-title').textContent='Product Comparison';
  document.getElementById('m-body').innerHTML=h;
  document.getElementById('m-ov').classList.add('open');
}

// ── MODAL ─────────────────────────────────────────
function openMod(id){
  const p=ALL.find(x=>x.id===id);if(!p)return;
  document.getElementById('m-title').textContent='Product Details';
  document.getElementById('m-body').innerHTML=`
    <img class="m-img" src="${p.image||''}" alt="${esc(p.name)}" onerror="this.style.display='none'">
    <div class="m-price">${p.price||'—'}</div>
    <div class="m-name">${esc(p.name)}</div>
    <div class="m-grid">
      <div class="mf"><div class="mf-l">Rating</div><div class="mf-v">${p.stars||'—'} ${p.rating||''}</div></div>
      <div class="mf"><div class="mf-l">Reviews</div><div class="mf-v">${p.review_count||'—'}</div></div>
      <div class="mf"><div class="mf-l">Brand</div><div class="mf-v">${esc(p.brand||'—')}</div></div>
      <div class="mf"><div class="mf-l">Seller</div><div class="mf-v">${esc(p.seller||'—')}</div></div>
      <div class="mf"><div class="mf-l">Location</div><div class="mf-v">${esc(p.location||'—')}</div></div>
      <div class="mf"><div class="mf-l">Original Price</div><div class="mf-v">${p.original_price||'—'}</div></div>
    </div>
    <div class="m-acts">
      <a href="${p.product_url||'#'}" target="_blank" class="btn btn-p" style="text-decoration:none"><i class="fas fa-external-link-alt"></i> Open on Daraz</a>
      <button class="btn btn-o" onclick="tFav('${p.id}')"><i class="fas fa-heart"></i> Favorite</button>
    </div>`;
  document.getElementById('m-ov').classList.add('open');
}
function closeMod(e){if(!e||e.target===document.getElementById('m-ov'))document.getElementById('m-ov').classList.remove('open')}

// ── SHARE ─────────────────────────────────────────
function shareP(id){
  const p=ALL.find(x=>x.id===id);if(!p)return;
  navigator.clipboard?.writeText(p.product_url||location.href).then(()=>toast('🔗 Link copied!','ok'));
}

// ── HISTORY ───────────────────────────────────────
function saveHist(q,n){
  hist=hist.filter(h=>h.q!==q);
  hist.unshift({q,n,t:new Date().toLocaleString()});
  hist=hist.slice(0,25);
  localStorage.setItem('dpi_h',JSON.stringify(hist));
  document.getElementById('nb-h').textContent=hist.length;
}
function renderHist(){
  const l=document.getElementById('hist-list'),e=document.getElementById('hist-empty');
  if(!hist.length){l.innerHTML='';e.style.display='';return}
  e.style.display='none';
  l.innerHTML=hist.map(h=>`
    <div class="hi" onclick="qs('${esc(h.q)}')">
      <i class="fas fa-history" style="color:var(--txt3);width:16px"></i>
      <span class="hi-q">${esc(h.q)}</span>
      <span class="hi-cnt">${h.n} products</span>
      <span class="hi-t">${h.t}</span>
    </div>`).join('');
}

// ── LIVE STATS UPDATE ─────────────────────────────
function updateLS(s,el){
  document.getElementById('ls-n').textContent=s.count||0;
  document.getElementById('ls-nd').textContent='just scraped';
  document.getElementById('ls-p').textContent=s.avg_price?`Rs.${Math.round(s.avg_price).toLocaleString()}`:'Rs. 0';
  document.getElementById('ls-r').textContent=s.avg_rating?(+s.avg_rating).toFixed(1):'0.0';
  document.getElementById('ls-t').textContent=el+'s';
  document.getElementById('ls-td').textContent='real-time';
  document.getElementById('nb-p').textContent=s.count||'0';
}

// ── DASHBOARD ─────────────────────────────────────
function renderDB(){
  const pr=ALL.filter(p=>p.price_num),ra=ALL.filter(p=>p.rating_num);
  const ps=pr.map(p=>p.price_num),rs=ra.map(p=>p.rating_num);
  const avgP=ps.length?Math.round(ps.reduce((a,b)=>a+b)/ps.length):0;
  const avgR=rs.length?(rs.reduce((a,b)=>a+b)/rs.length).toFixed(1):0;
  document.getElementById('kpi-grid').innerHTML=`
    <div class="kpi"><div class="kpi-ico" style="background:#EFF6FF;color:#2563EB"><i class="fas fa-box-open"></i></div><div class="kpi-v">${ALL.length}</div><div class="kpi-l">Products found</div><div class="kpi-t kt-up"><i class="fas fa-arrow-up"></i>Latest search</div></div>
    <div class="kpi"><div class="kpi-ico" style="background:#F0FDF4;color:#10B981"><i class="fas fa-tag"></i></div><div class="kpi-v">Rs.${avgP.toLocaleString()}</div><div class="kpi-l">Average price</div><div class="kpi-t kt-n">${ps.length} priced items</div></div>
    <div class="kpi"><div class="kpi-ico" style="background:#FFFBEB;color:#F59E0B"><i class="fas fa-star"></i></div><div class="kpi-v">${avgR}</div><div class="kpi-l">Average rating</div><div class="kpi-t kt-n">${ra.length} rated</div></div>
    <div class="kpi"><div class="kpi-ico" style="background:#FEF2F2;color:#EF4444"><i class="fas fa-arrow-down"></i></div><div class="kpi-v">Rs.${ps.length?Math.min(...ps).toLocaleString():'—'}</div><div class="kpi-l">Lowest price</div><div class="kpi-t kt-up">Best deal</div></div>
    <div class="kpi"><div class="kpi-ico" style="background:#F5F3FF;color:#8B5CF6"><i class="fas fa-crown"></i></div><div class="kpi-v">Rs.${ps.length?Math.max(...ps).toLocaleString():'—'}</div><div class="kpi-l">Highest price</div><div class="kpi-t kt-n">Premium tier</div></div>
    <div class="kpi"><div class="kpi-ico" style="background:#FFF7ED;color:#F97316"><i class="fas fa-history"></i></div><div class="kpi-v">${hist.length}</div><div class="kpi-l">Searches done</div><div class="kpi-t kt-up">This session</div></div>`;
  mk('ch-bar','bar',ALL.slice(0,15).map(p=>(p.name||'').slice(0,16)+'…'),ALL.slice(0,15).map(p=>p.price_num||0),'Price (Rs.)');
  const bins=[0,1,2,3,4,5];
  mkD('ch-donut',['0★','1★','2★','3★','4★','5★'],bins.map(b=>ALL.filter(p=>Math.floor(p.rating_num||0)===b).length));
}

// ── ANALYTICS ─────────────────────────────────────
function renderAN(){
  if(!ALL.length)return;
  const ps=ALL.filter(p=>p.price_num).map(p=>p.price_num);
  if(ps.length){
    const mn=Math.min(...ps),mx=Math.max(...ps),bc=8,bs=(mx-mn)/bc||1;
    const hl=[],hv=[];
    for(let i=0;i<bc;i++){
      const lo=Math.round(mn+i*bs),hi=Math.round(mn+(i+1)*bs);
      hl.push(`${lo.toLocaleString()}–${hi.toLocaleString()}`);
      hv.push(ps.filter(p=>p>=lo&&p<hi).length);
    }
    mk('ch-hist','bar',hl,hv,'Products','#10B981');
  }
  mk('ch-rbar','bar',['1★','2★','3★','4★','5★'],[1,2,3,4,5].map(r=>ALL.filter(p=>Math.round(p.rating_num||0)===r).length),'Products','#F59E0B');
  const bm={};ALL.forEach(p=>{const b=p.brand||'N/A';bm[b]=(bm[b]||0)+1});
  const be=Object.entries(bm).sort((a,b)=>b[1]-a[1]).slice(0,8);
  mk('ch-brand','bar',be.map(x=>x[0].slice(0,14)),be.map(x=>x[1]),'Products','#8B5CF6');
  const sc=ALL.filter(p=>p.price_num&&p.rating_num).map(p=>({x:p.price_num,y:p.rating_num})).slice(0,60);
  mkSc('ch-scat',sc);
  const rv=[...ALL].filter(p=>p.review_num>0).sort((a,b)=>b.review_num-a.review_num).slice(0,10);
  mk('ch-rev','bar',rv.map(p=>(p.name||'').slice(0,20)+'…'),rv.map(p=>p.review_num),'Reviews','#2563EB');
}

// ── CHART HELPERS ─────────────────────────────────
const isDK=()=>document.documentElement.getAttribute('data-theme')==='dark';
const gc=()=>isDK()?'rgba(255,255,255,.04)':'rgba(0,0,0,.04)';
const tc=()=>isDK()?'#8BA4C0':'#475569';
const grad=(ctx,c1='rgba(37,99,235,.85)',c2='rgba(96,165,250,.18)')=>{
  const g=ctx.createLinearGradient(0,0,0,ctx.canvas.height);
  g.addColorStop(0,c1);g.addColorStop(1,c2);return g;
};
function mk(id,type,labels,data,label,color){
  if(charts[id])charts[id].destroy();
  const c=document.getElementById(id);if(!c)return;
  charts[id]=new Chart(c,{
    type,
    data:{labels,datasets:[{label,data,
      backgroundColor:color?color:function(ctx){return grad(ctx.chart.ctx)},
      borderRadius:5,borderSkipped:false,maxBarThickness:28}]},
    options:{
      responsive:true,maintainAspectRatio:false,
      plugins:{legend:{display:false},tooltip:{backgroundColor:'rgba(8,14,26,.9)',titleColor:'#E8F0FE',bodyColor:'#8BA4C0',padding:11,cornerRadius:7,callbacks:{label:c=>' '+c.parsed.y.toLocaleString()}}},
      scales:{x:{grid:{display:false},ticks:{color:tc(),font:{size:10}}},y:{grid:{color:gc()},ticks:{color:tc(),font:{size:10}},beginAtZero:true}}
    }
  });
}
function mkD(id,labels,data){
  if(charts[id])charts[id].destroy();
  const c=document.getElementById(id);if(!c)return;
  charts[id]=new Chart(c,{
    type:'doughnut',
    data:{labels,datasets:[{data,backgroundColor:['#94A3B8','#F59E0B','#F97316','#3B82F6','#10B981','#2563EB'],borderWidth:0,hoverOffset:5}]},
    options:{responsive:true,maintainAspectRatio:false,cutout:'62%',
      plugins:{legend:{position:'right',labels:{color:tc(),font:{size:11}}},tooltip:{backgroundColor:'rgba(8,14,26,.9)',titleColor:'#E8F0FE',bodyColor:'#8BA4C0',padding:10,cornerRadius:7}}}
  });
}
function mkSc(id,data){
  if(charts[id])charts[id].destroy();
  const c=document.getElementById(id);if(!c)return;
  charts[id]=new Chart(c,{
    type:'scatter',
    data:{datasets:[{label:'Product',data,backgroundColor:'rgba(37,99,235,.5)',pointRadius:5,pointHoverRadius:7}]},
    options:{
      responsive:true,maintainAspectRatio:false,
      plugins:{legend:{display:false},tooltip:{backgroundColor:'rgba(8,14,26,.9)',titleColor:'#E8F0FE',bodyColor:'#8BA4C0',padding:10,cornerRadius:7,callbacks:{label:c=>`Rs.${c.parsed.x.toLocaleString()} · ${c.parsed.y}★`}}},
      scales:{
        x:{title:{display:true,text:'Price (Rs.)',color:tc()},grid:{color:gc()},ticks:{color:tc(),font:{size:10}}},
        y:{title:{display:true,text:'Rating',color:tc()},grid:{color:gc()},ticks:{color:tc(),font:{size:10}},min:0,max:5}
      }
    }
  });
}

// ── DOWNLOADS ─────────────────────────────────────
function renderDL(){
  const e=document.getElementById('dl-empty'),c=document.getElementById('dl-content');
  if(!ALL.length){e.style.display='';c.style.display='none';return}
  e.style.display='none';c.style.display='';
  document.getElementById('dl-info').innerHTML=`<strong>${ALL.length} products</strong> ready to export &nbsp;·&nbsp; Last search: <em>"${hist[0]?.q||'—'}"</em>`;
}
function doExport(fmt){window.location.href='/download/'+fmt;toast(`⬇ Downloading ${fmt.toUpperCase()}…`,'ok')}

// ── SETTINGS ──────────────────────────────────────
function clearAll(){
  if(!confirm('Clear all history and favorites?'))return;
  localStorage.removeItem('dpi_f');localStorage.removeItem('dpi_h');
  favs=[];hist=[];
  document.getElementById('nb-f').textContent='0';
  document.getElementById('nb-h').textContent='0';
  toast('All local data cleared','info');
}

// ── SCROLL REVEAL ─────────────────────────────────
function rv(){
  setTimeout(()=>{
    document.querySelectorAll('.rv:not(.vis)').forEach(el=>{
      const ob=new IntersectionObserver(en=>{
        en.forEach(e=>{if(e.isIntersecting){e.target.classList.add('vis');ob.unobserve(e.target)}});
      },{threshold:.08});ob.observe(el);
    });
  },40);
}

// ── HELPERS ───────────────────────────────────────
function esc(s){return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}

// ── INIT ──────────────────────────────────────────
document.getElementById('nb-f').textContent=favs.length||'0';
document.getElementById('nb-h').textContent=hist.length||'0';
rv();
</script>
</body>
</html>"""

# ──────────────────────────────────────────────────────────────
#  FLASK APP
# ──────────────────────────────────────────────────────────────

app          = Flask(__name__)
_results     : list = []
_last_query  : str  = ""

@app.route("/")
def index():
    return render_template_string(PAGE)

@app.route("/api/search", methods=["POST"])
def api_search():
    global _results, _last_query
    body  = request.get_json(force=True)
    query = body.get("query", "").strip()
    pages = max(1, min(int(body.get("pages", 1)), 3))

    if not query:
        return jsonify({"error": "No query"}), 400

    print(f"\n  ── Searching: '{query}' ({pages} page(s)) ──")
    t0      = time.time()
    results = scrape_daraz(query, max_pages=pages)
    results, stats = enrich_results(results)
    elapsed = round(time.time() - t0, 2)
    print(f"  ── Done: {len(results)} products in {elapsed}s ──\n")

    keys = [
        "id", "name", "price", "original_price", "rating", "review_count",
        "brand", "location", "image", "product_url", "seller",
        "price_num", "rating_num", "review_num", "stars", "badges",
    ]
    clean = [{k: p.get(k) for k in keys} for p in results]

    _results    = results
    _last_query = query

    return jsonify({"products": clean, "stats": stats, "elapsed": elapsed})

@app.route("/download/csv")
def dl_csv():
    if not _results:
        return "No data yet. Search first.", 400
    fields = ["name","price","original_price","rating","review_count",
              "brand","seller","location","image","product_url"]
    buf = io.StringIO()
    w   = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    w.writerows(_results)
    return send_file(
        io.BytesIO(buf.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"daraz_{_last_query or 'results'}.csv",
    )

@app.route("/download/json")
def dl_json():
    if not _results:
        return "No data yet. Search first.", 400
    fields = ["name","price","original_price","rating","review_count",
              "brand","seller","location","image","product_url"]
    clean  = [{k: p.get(k) for k in fields} for p in _results]
    payload = json.dumps({
        "query":       _last_query,
        "exported_at": datetime.now().isoformat(),
        "count":       len(clean),
        "results":     clean,
    }, indent=2, ensure_ascii=False)
    return send_file(
        io.BytesIO(payload.encode("utf-8")),
        mimetype="application/json",
        as_attachment=True,
        download_name=f"daraz_{_last_query or 'results'}.json",
    )

# ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print()
    print("  ╔══════════════════════════════════════╗")
    print("  ║  🛍️  Daraz Product Intelligence v3.0  ║")
    print("  ║  http://127.0.0.1:5000               ║")
    print("  ╚══════════════════════════════════════╝")
    print()
    app.run(debug=True)