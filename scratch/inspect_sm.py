import httpx
import re

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
}

try:
    r = httpx.get("https://skinsmonkey.com/trade", headers=headers, follow_redirects=True, timeout=10.0)
    print("Trade HTML status:", r.status_code)
    scripts = re.findall(r'src="([^"]+\.js)"', r.text)
    print("Found script bundles:", scripts[:5])
    
    # Buscar posibles endpoints en los scripts de Next.js
    for s_url in scripts[:3]:
        full_url = s_url if s_url.startswith("http") else f"https://skinsmonkey.com{s_url}"
        js_res = httpx.get(full_url, headers=headers, timeout=10.0)
        api_matches = re.findall(r'/api/[a-zA-Z0-9_\-\/]+', js_res.text)
        print(f"APIs in {s_url[-20:]}:", set(api_matches))
except Exception as e:
    print("Error:", e)
