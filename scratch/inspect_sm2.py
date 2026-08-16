import httpx
import re

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
}

r = httpx.get("https://skinsmonkey.com/trade", headers=headers, follow_redirects=True, timeout=10.0)
scripts = re.findall(r'src="([^"]+\.js)"', r.text)

for s_url in scripts:
    full_url = s_url if s_url.startswith("http") else f"https://skinsmonkey.com{s_url}"
    js_res = httpx.get(full_url, headers=headers, timeout=10.0)
    urls = set(re.findall(r'https?://[a-zA-Z0-9_\-\.\/]+', js_res.text))
    api_urls = [u for u in urls if "api" in u or "inventory" in u or "items" in u or "bot" in u]
    if api_urls:
        print(f"Bundle {s_url[-25:]}:", api_urls[:5])
