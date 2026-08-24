import re
import urllib.parse
from typing import Dict, Any, Optional, Tuple
import logging
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

import time
import random

def _fetch_with_backoff(client, url, max_retries=4):
    """Realiza una peticion GET con reintentos exponenciales para el HTTP 429 Rate Limit de Steam."""
    base_wait = 2.0
    for attempt in range(max_retries):
        try:
            res = client.get(url)
            if res.status_code == 429:
                wait_time = base_wait * (2 ** attempt) + random.uniform(0.1, 1.0)
                logger.warning(f"[Rate Limit] HTTP 429 en {url}. Reintentando en {wait_time:.1f}s (intento {attempt+1}/{max_retries})")
                time.sleep(wait_time)
                continue
            return res
        except httpx.RequestError as e:
            if attempt == max_retries - 1:
                raise
            wait_time = base_wait * (2 ** attempt) + random.uniform(0.1, 1.0)
            logger.warning(f"[Error] Error de conexion: {e}. Reintentando en {wait_time:.1f}s")
            time.sleep(wait_time)
            
    return res

# Caché en memoria de nombres de juegos
_GAME_NAME_CACHE: Dict[int, str] = {
    730: "Counter-Strike 2",
    570: "Dota 2",
    440: "Team Fortress 2",
    252490: "Rust",
    218620: "PAYDAY 2",
    271590: "Grand Theft Auto V",
    105600: "Terraria",
    230410: "Warframe",
    289070: "Sid Meier's Civilization VI",
    291550: "Brawlhalla",
    3678970: "Task Bar Hero"
}

# Diccionario de desgaste y calidades específicas de Counter-Strike 2
CS2_WEAR_MAP = {
    "wearcategory0": "Factory New",
    "wearcategory1": "Minimal Wear",
    "wearcategory2": "Field-Tested",
    "wearcategory3": "Well-Worn",
    "wearcategory4": "Battle-Scarred"
}

def clean_and_parse_price(raw_str: str) -> Optional[float]:
    """Parsea una cadena con símbolos monetarios y comas a float."""
    if not raw_str:
        return None
    cleaned = raw_str.replace(" ", "").replace("\xa0", "").replace("$", "").replace("€", "").replace("USD", "").replace("EUR", "").replace("pуб.", "")
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    parsed_numbers = re.findall(r"\d+\.?\d*", cleaned)
    if parsed_numbers:
        return round(float(parsed_numbers[0]), 2)
    return None

def get_game_name_by_appid(appid: int) -> str:
    """Obtiene el nombre oficial del juego en Steam a partir de su AppID."""
    if appid in _GAME_NAME_CACHE:
        return _GAME_NAME_CACHE[appid]

    try:
        url = f"https://store.steampowered.com/api/appdetails?appids={appid}"
        with httpx.Client(timeout=6.0) as client:
            res = _fetch_with_backoff(client, url)
            if res.status_code == 200:
                data = res.json()
                if str(appid) in data and data[str(appid)].get("success"):
                    game_name = data[str(appid)]["data"].get("name", f"App {appid}")
                    _GAME_NAME_CACHE[appid] = game_name
                    return game_name
    except Exception:
        pass

    fallback = f"Steam App {appid}"
    _GAME_NAME_CACHE[appid] = fallback
    return fallback

def parse_steam_url(url_or_name: str) -> Tuple[int, str, Dict[str, Any]]:
    """
    Extrae appid, market_hash_name y parámetros de filtro de CS2 / Steam Market.
    """
    cleaned = url_or_name.strip()
    
    parsed_url = urllib.parse.urlparse(cleaned)
    query_params = urllib.parse.parse_qs(parsed_url.query)
    
    filters = {}
    if "category_Exterior" in query_params:
        ext_val = query_params["category_Exterior"][0].lower()
        if ext_val in CS2_WEAR_MAP:
            filters["wear"] = CS2_WEAR_MAP[ext_val]
    elif "Exterior" in query_params:
        ext_val = query_params["Exterior"][0].lower()
        if ext_val in CS2_WEAR_MAP:
            filters["wear"] = CS2_WEAR_MAP[ext_val]

    if "category_Quality" in query_params:
        qual_val = query_params["category_Quality"][0].lower()
        if "strange" in qual_val or "stattrak" in qual_val:
            filters["is_stattrak"] = True
        elif "tournament" in qual_val or "souvenir" in qual_val:
            filters["is_souvenir"] = True

    market_match = re.search(r'steamcommunity\.com/market/listings/(\d+)/([^/?#]+)', cleaned)
    if market_match:
        appid = int(market_match.group(1))
        raw_hash_name = market_match.group(2)
        market_hash_name = urllib.parse.unquote(raw_hash_name)
        return appid, market_hash_name, filters

    return 730, cleaned, filters

def verify_steam_market_item(url_or_name: str, currency: str = "USD") -> Dict[str, Any]:
    """
    Verifica de forma estricta e inequívoca en Steam Community Market si el objeto existe
    y obtiene el precio más bajo real disponible combinando priceoverview, itemordershistogram
    y render/scraping de listados de Steam.
    """
    appid, initial_hash_name, filters = parse_steam_url(url_or_name)
    if not initial_hash_name:
        return {
            "exists": False,
            "error": "No se pudo identificar el nombre del objeto o la URL no es válida."
        }

    currency_code = 3 if currency.upper() == "EUR" else 1
    game_name = get_game_name_by_appid(appid)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/html, */*",
        "Accept-Language": "en-US,en;q=0.9,es;q=0.8",
        "Cookie": "Steam_Language=spanish;"
    }

    lowest_price = None
    median_price = None
    volume = None
    listings_count = None
    item_icon_url = None
    canonical_hash_name = initial_hash_name
    item_title = initial_hash_name

    # Detectar si initial_hash_name ya es un nombre canónico completo (ej: contiene desgaste o caracteres estándar)
    is_direct_canonical_url = "(" in initial_hash_name and ")" in initial_hash_name
    direct_fetch_url = url_or_name if url_or_name.startswith("http") else f"https://steamcommunity.com/market/listings/{appid}/{urllib.parse.quote(initial_hash_name)}"

    try:
        with httpx.Client(timeout=15.0, headers=headers, follow_redirects=True) as client:
            # 1. Consultar la página web del listado para obtener metadatos e imagen
            res_page = _fetch_with_backoff(client, direct_fetch_url)
            if res_page.status_code == 200:
                soup = BeautifulSoup(res_page.text, "html.parser")
                
                # Extraer título localizado para visualización
                extracted_name = None
                for h2 in soup.find_all("h2"):
                    txt = h2.text.strip()
                    if txt and not any(k in txt for k in ["Median Sale Prices", "Place an order", "Steam", "Valve", "Legal"]):
                        extracted_name = txt
                        break

                if not extracted_name:
                    name_elem = soup.find("span", id="largeiteminfo_item_name") or soup.find("h1", id="largeiteminfo_item_name")
                    if name_elem:
                        extracted_name = name_elem.text.strip()

                if extracted_name:
                    item_title = extracted_name
                    # Si no venía con URL canónica, usamos extracted_name
                    if not is_direct_canonical_url and not initial_hash_name:
                        canonical_hash_name = extracted_name

                # Corregir caracter StatTrak
                if "StatTrak" in canonical_hash_name and "StatTrak™" not in canonical_hash_name:
                    canonical_hash_name = re.sub(r'StatTrak\S*', 'StatTrak™', canonical_hash_name)

                # Aplicar modificadores de filtro de CS2 si vienen en la URL y faltan en el nombre
                if filters.get("is_stattrak") and not canonical_hash_name.startswith("StatTrak"):
                    canonical_hash_name = f"StatTrak™ {canonical_hash_name}"
                elif filters.get("is_souvenir") and not canonical_hash_name.startswith("Souvenir"):
                    canonical_hash_name = f"Souvenir {canonical_hash_name}"

                if filters.get("wear") and f"({filters['wear']})" not in canonical_hash_name:
                    canonical_hash_name = f"{canonical_hash_name} ({filters['wear']})"

                # Extraer imagen del objeto
                img_tag = soup.find("img", class_="market_listing_item_img") or soup.find("div", id="image")
                if img_tag and img_tag.get("src"):
                    item_icon_url = img_tag.get("src")
                elif img_tag and img_tag.find("img"):
                    item_icon_url = img_tag.find("img").get("src")

                # Extraer conteo de listados a la venta desde el HTML (ej: "34 en venta")
                count_elem = soup.find("span", id="searchResults_total") or soup.find(class_="market_commodity_orders_header_promoted")
                if count_elem:
                    count_text = count_elem.text.replace(".", "").replace(",", "").strip()
                    c_match = re.search(r'\d+', count_text)
                    if c_match:
                        listings_count = int(c_match.group(0))

                # Extraer nombre del juego si está en la página
                game_elem = soup.find("div", id="largeiteminfo_game_name") or soup.find("span", class_="market_listing_game_name")
                if game_elem and game_elem.text.strip():
                    game_name = game_elem.text.strip()

                # Intento de extracción de precio directamente del HTML de la página
                if lowest_price is None:
                    promoted = soup.find_all(class_="market_commodity_orders_header_promoted")
                    if promoted:
                        for p in promoted:
                            val = clean_and_parse_price(p.text)
                            if val:
                                lowest_price = val
                                break

                if lowest_price is None:
                    prices_fee = soup.find_all(class_="market_listing_price_with_fee")
                    if prices_fee:
                        for pf in prices_fee:
                            val = clean_and_parse_price(pf.text)
                            if val:
                                lowest_price = val
                                break

            elif res_page.status_code == 404:
                return {
                    "exists": False,
                    "error": "El objeto no existe en Steam Community Market (HTTP 404)."
                }

            # 2. Consultar el precio en priceoverview API usando el nombre en inglés original (canonical_hash_name)
            if lowest_price is None or volume is None:
                api_url = f"https://steamcommunity.com/market/priceoverview/?appid={appid}&currency={currency_code}&market_hash_name={urllib.parse.quote(canonical_hash_name)}"
                try:
                    res_api = _fetch_with_backoff(client, api_url)
                    if res_api.status_code == 200:
                        data = res_api.json()
                        if data.get("success"):
                            raw_lowest = data.get("lowest_price") or data.get("median_price")
                            if raw_lowest and lowest_price is None:
                                val = clean_and_parse_price(raw_lowest)
                                if val is not None:
                                    lowest_price = val
                            if data.get("volume"):
                                volume = str(data.get("volume"))
                except Exception as api_err:
                    logger.debug(f"Error consultando priceoverview: {api_err}")

            # 3. Si priceoverview no devolvió precio (ej: item de tipo Commodity), consultar itemordershistogram
            if (lowest_price is None or listings_count is None) and res_page and res_page.status_code == 200:
                nameid_match = re.search(r'Market_LoadOrderSpread\(\s*(\d+)\s*\)', res_page.text)
                if nameid_match:
                    item_nameid = nameid_match.group(1)
                    histogram_url = f"https://steamcommunity.com/market/itemordershistogram?country=ES&language=spanish&currency={currency_code}&item_nameid={item_nameid}&two_factor=0"
                    try:
                        res_hist = _fetch_with_backoff(client, histogram_url)
                        if res_hist.status_code == 200:
                            hist_data = res_hist.json()
                            if hist_data.get("success") == 1 or hist_data.get("success") is True:
                                lowest_str = hist_data.get("lowest_price")
                                if lowest_str and lowest_price is None:
                                    val = clean_and_parse_price(lowest_str)
                                    if val is not None:
                                        lowest_price = val
                                elif hist_data.get("sell_order_graph") and lowest_price is None:
                                    first_order = hist_data["sell_order_graph"][0]
                                    lowest_price = round(float(first_order[0]), 2)
                                
                                # Extraer total de pedidos de venta en histograma
                                if hist_data.get("sell_order_count"):
                                    c_val = re.search(r'\d+', str(hist_data.get("sell_order_count")).replace(".", "").replace(",", ""))
                                    if c_val:
                                        listings_count = int(c_val.group(0))
                                elif hist_data.get("sell_order_summary"):
                                    summary_soup = BeautifulSoup(hist_data["sell_order_summary"], "html.parser")
                                    first_b = summary_soup.find("span", class_="market_commodity_orders_header_promoted") or summary_soup.find("b")
                                    if first_b:
                                        c_val = re.search(r'\d+', first_b.text.replace(".", "").replace(",", ""))
                                        if c_val:
                                            listings_count = int(c_val.group(0))
                    except Exception as hist_err:
                        logger.debug(f"Error consultando itemordershistogram: {hist_err}")

            # 4. Consulta de respaldo mediante search/render API de Steam Market
            if lowest_price is None or listings_count is None or not item_icon_url:
                search_url = f"https://steamcommunity.com/market/search/render/?query={urllib.parse.quote(canonical_hash_name)}&start=0&count=5&search_descriptions=0&sort_column=default&sort_dir=desc&appid={appid}&norender=1"
                try:
                    res_search = _fetch_with_backoff(client, search_url)
                    if res_search.status_code == 200:
                        search_data = res_search.json()
                        if search_data.get("success") and search_data.get("results"):
                            for r_item in search_data["results"]:
                                if r_item.get("hash_name") == canonical_hash_name or r_item.get("name") == canonical_hash_name:
                                    if lowest_price is None:
                                        if r_item.get("sell_price"):
                                            lowest_price = round(float(r_item["sell_price"]) / 100.0, 2)
                                        elif r_item.get("sale_price_text"):
                                            val = clean_and_parse_price(r_item["sale_price_text"])
                                            if val is not None:
                                                lowest_price = val
                                    if listings_count is None and r_item.get("sell_listings"):
                                        listings_count = int(r_item["sell_listings"])
                                    if not item_icon_url and r_item.get("asset_description", {}).get("icon_url"):
                                        icon_hash = r_item["asset_description"]["icon_url"]
                                        item_icon_url = f"https://community.cloudflare.steamstatic.com/economy/image/{icon_hash}"
                                    break
                except Exception as search_err:
                    logger.debug(f"Error consultando search/render API: {search_err}")

            # 5. Consulta de respaldo mediante render API de listado
            if lowest_price is None:
                render_url = f"https://steamcommunity.com/market/listings/{appid}/{urllib.parse.quote(canonical_hash_name)}/render/?query=&start=0&count=5&country=ES&language=spanish&currency={currency_code}"
                try:
                    res_render = _fetch_with_backoff(client, render_url)
                    if res_render.status_code == 200:
                        render_data = res_render.json()
                        if render_data.get("success") and render_data.get("results_html"):
                            r_soup = BeautifulSoup(render_data["results_html"], "html.parser")
                            prices = r_soup.find_all(class_="market_listing_price_with_fee")
                            for p in prices:
                                val = clean_and_parse_price(p.text)
                                if val:
                                    lowest_price = val
                                    break
                            if listings_count is None and render_data.get("total_count"):
                                listings_count = int(render_data["total_count"])
                except Exception as render_err:
                    logger.debug(f"Error consultando render API: {render_err}")

    except Exception as exc:
        logger.error(f"Error en consulta de Steam Market: {exc}", exc_info=True)

    final_market_url = f"https://steamcommunity.com/market/listings/{appid}/{urllib.parse.quote(canonical_hash_name)}"

    return {
        "exists": True,
        "appid": appid,
        "game_name": game_name,
        "market_hash_name": canonical_hash_name,
        "item_title": item_title,
        "lowest_price": lowest_price,
        "currency": currency.upper(),
        "volume": volume,
        "listings_count": listings_count,
        "item_icon_url": item_icon_url,
        "market_url": final_market_url,
        "original_url": url_or_name,
        "error": "No se pudo obtener el precio en vivo inmediatamente desde Steam (es posible que no haya ofertas activas o Steam esté limitando temporalmente las peticiones). Se reintentará en el próximo ciclo automático." if lowest_price is None else None
    }
