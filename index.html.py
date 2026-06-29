<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Daraz Product Finder</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='style.css') }}">
</head>
<body>
  <div class="container">
    <h1>🛒 Daraz Product Finder</h1>
    <p class="subtitle">Search any product and get price, rating, reviews, seller &amp; image — all in one place.</p>

    {% if error %}
      <p class="error">{{ error }}</p>
    {% endif %}

    <form action="/search" method="POST" onsubmit="document.getElementById('loading').style.display='block'">
      <input type="text" name="query" placeholder="e.g. wireless mouse" required autofocus>
      <select name="pages">
        <option value="1">1 page (~40 results)</option>
        <option value="2">2 pages (~80 results)</option>
        <option value="3">3 pages (~120 results)</option>
      </select>
      <button type="submit">Search</button>
    </form>

    <p id="loading" style="display:none;">🔎 Searching Daraz... this can take a few seconds, please wait.</p>
  </div>
</body>
</html>