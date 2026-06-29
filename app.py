from flask import Flask, render_template_string, request, jsonify
import requests
from bs4 import BeautifulSoup
import time

app = Flask(__name__)

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Daraz Intelligence</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css">
    <style>
        body { font-family: 'Inter', system-ui, sans-serif; }
        .product-card {
            transition: all 0.3s ease;
        }
        .product-card:hover {
            transform: translateY(-8px);
            box-shadow: 0 20px 25px -5px rgb(37 99 235 / 0.3);
        }
    </style>
</head>
<body class="bg-[#F8FAFC] dark:bg-slate-950">
    <div class="max-w-7xl mx-auto p-6">
        <!-- Header -->
        <div class="flex justify-between items-center mb-8">
            <div class="flex items-center gap-3">
                <div class="w-10 h-10 bg-[#2563EB] rounded-2xl flex items-center justify-center text-white text-2xl font-bold">D</div>
                <h1 class="text-3xl font-bold tracking-tight text-slate-800 dark:text-white">Daraz Intelligence</h1>
            </div>
            <button onclick="toggleDarkMode()" class="px-4 py-2 rounded-xl border dark:border-slate-700 hover:bg-white dark:hover:bg-slate-800">
                <i class="fas fa-moon text-xl"></i>
            </button>
        </div>

        <!-- Search -->
        <div class="max-w-2xl mx-auto mb-10">
            <div class="flex gap-3">
                <input id="searchInput" 
                       class="flex-1 px-6 py-5 rounded-3xl border border-slate-300 dark:border-slate-700 focus:border-[#2563EB] outline-none text-lg bg-white dark:bg-slate-900"
                       placeholder="Search on Daraz (e.g. phone case, laptop)">
                <button onclick="startSearch()" 
                        class="bg-[#2563EB] hover:bg-[#1D4ED8] text-white px-10 rounded-3xl font-semibold flex items-center gap-2">
                    <i class="fas fa-search"></i> SCRAPE
                </button>
            </div>
        </div>

        <!-- Progress -->
        <div id="progress" class="hidden mb-8 bg-white dark:bg-slate-900 rounded-3xl p-5 shadow">
            <div class="flex justify-between mb-2 text-sm">
                <span id="progressText">Connecting...</span>
                <span id="progressPercent">0%</span>
            </div>
            <div class="h-2 bg-slate-200 dark:bg-slate-700 rounded-full">
                <div id="progressFill" class="h-2 bg-[#2563EB] rounded-full w-0 transition-all"></div>
            </div>
        </div>

        <!-- Stats -->
        <div id="stats" class="grid grid-cols-3 gap-6 mb-10"></div>

        <!-- Results -->
        <div id="products" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6"></div>
    </div>

    <script>
        function toggleDarkMode() {
            document.documentElement.classList.toggle('dark');
        }

        async function startSearch() {
            const query = document.getElementById('searchInput').value.trim();
            if (!query) return alert("Enter a product name");

            const progress = document.getElementById('progress');
            progress.classList.remove('hidden');
            updateProgress("Connecting to Daraz...", 25);

            try {
                const response = await fetch('/search', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ query: query })
                });

                updateProgress("Extracting products...", 65);
                const data = await response.json();

                // Stats
                document.getElementById('stats').innerHTML = `
                    <div class="bg-white dark:bg-slate-900 p-6 rounded-3xl">
                        <p class="text-slate-500">Products Found</p>
                        <p class="text-4xl font-bold text-[#2563EB]">${data.products.length}</p>
                    </div>
                    <div class="bg-white dark:bg-slate-900 p-6 rounded-3xl">
                        <p class="text-slate-500">Time Taken</p>
                        <p class="text-4xl font-bold">${data.time}s</p>
                    </div>
                `;

                // Products
                let html = '';
                data.products.forEach(product => {
                    html += `
                    <div class="product-card bg-white dark:bg-slate-900 rounded-3xl overflow-hidden border border-slate-200 dark:border-slate-700">
                        <img src="${product.image}" class="w-full h-48 object-cover" onerror="this.src='https://via.placeholder.com/300x200?text=No+Image'">
                        <div class="p-5">
                            <h3 class="font-medium text-base line-clamp-2 h-12">${product.title}</h3>
                            <p class="text-2xl font-semibold text-emerald-600 mt-3">${product.price}</p>
                            <p class="text-yellow-500 text-sm mt-1">${product.rating}</p>
                            <a href="${product.link}" target="_blank" 
                               class="mt-6 block w-full text-center py-3.5 bg-slate-100 dark:bg-slate-800 hover:bg-[#2563EB] hover:text-white rounded-2xl text-sm font-medium">
                                View on Daraz
                            </a>
                        </div>
                    </div>`;
                });

                document.getElementById('products').innerHTML = html || '<p class="col-span-full text-center py-16 text-slate-500">No products found. Try different keywords.</p>';

                updateProgress("Completed", 100);
                setTimeout(() => progress.classList.add('hidden'), 1000);

            } catch (err) {
                document.getElementById('progressText').innerHTML = '❌ Error occurred';
                console.error(err);
            }
        }

        function updateProgress(text, percent) {
            document.getElementById('progressText').textContent = text;
            document.getElementById('progressPercent').textContent = percent + '%';
            document.getElementById('progressFill').style.width = percent + '%';
        }
    </script>
</body>
</html>
'''


@app.route('/')
def home():
    return render_template_string(HTML_TEMPLATE)


@app.route('/search', methods=['POST'])
def search():
    query = request.json.get('query', '')
    start = time.time()
    products = []

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"
        }
        url = f"https://www.daraz.pk/catalog/?q={query.replace(' ', '+')}&ajax=true"

        r = requests.get(url, headers=headers, timeout=20)
        soup = BeautifulSoup(r.text, 'html.parser')

        items = soup.find_all(['div'], class_=lambda x: x and ('grid' in x or 'item' in x or 'product' in x))

        for item in items[:24]:
            try:
                title_tag = item.find(['h3', 'a'],
                                      class_=lambda x: x and ('title' in str(x).lower() or 'name' in str(x).lower()))
                price_tag = item.find(['span', 'div'], class_=lambda x: x and ('price' in str(x).lower()))
                rating_tag = item.find(class_=lambda x: x and 'rating' in str(x).lower())
                img_tag = item.find('img')
                link_tag = item.find('a')

                products.append({
                    "title": title_tag.get_text(strip=True) if title_tag else "N/A",
                    "price": price_tag.get_text(strip=True) if price_tag else "N/A",
                    "rating": rating_tag.get_text(strip=True) if rating_tag else "",
                    "image": img_tag['src'] if img_tag and img_tag.get('src') else "",
                    "link": "https://www.daraz.pk" + link_tag['href'] if link_tag and link_tag.get('href') else "#"
                })
            except:
                continue
    except Exception as e:
        print("Error:", str(e))

    return jsonify({
        "products": products,
        "time": round(time.time() - start, 2)
    })


if __name__ == '__main__':
    print("App running → http://127.0.0.1:5000")
    app.run(debug=True, port=5000)