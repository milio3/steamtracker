"""Utilidades para manipulación de tiempo, expresiones CRON y uptime."""
import datetime
from typing import Optional

APP_START_TIME = datetime.datetime.now()

def get_uptime_human(start_time: Optional[datetime.datetime] = None) -> str:
    """Devuelve el tiempo transcurrido desde el inicio del servicio en formato legible en español."""
    start = start_time or APP_START_TIME
    now = datetime.datetime.now()
    delta = now - start
    total_seconds = int(delta.total_seconds())
    
    if total_seconds < 60:
        return "iniciado recientemente"
    
    minutes = total_seconds // 60
    if minutes < 60:
        return f"activo hace {minutes} min"
        
    hours = minutes // 60
    rem_min = minutes % 60
    if hours < 24:
        return f"activo hace {hours}h {rem_min}m"
        
    days = hours // 24
    rem_hours = hours % 24
    return f"activo hace {days}d {rem_hours}h"

def translate_cron_to_human(cron_expr: str) -> str:
    """Traduce expresiones CRON comunes a formato legible en español."""
    expr = (cron_expr or "").strip()
    cron_map = {
        "*/5 * * * *": "Cada 5 min",
        "*/10 * * * *": "Cada 10 min",
        "*/15 * * * *": "Cada 15 min",
        "*/30 * * * *": "Cada 30 min",
        "0 * * * *": "Cada 1 hora",
        "0 */2 * * *": "Cada 2 horas",
        "0 */4 * * *": "Cada 4 horas",
        "0 */6 * * *": "Cada 6 horas",
        "0 */8 * * *": "Cada 8 horas",
        "0 */12 * * *": "Cada 12 horas",
        "0 0 * * *": "Cada 1 día",
        "0 0 * * 0": "Cada 1 semana",
    }
    if expr in cron_map:
        return cron_map[expr]
    
    parts = expr.split()
    if len(parts) == 5:
        m, h, dom, mon, dow = parts
        if m.startswith("*/") and h == "*" and dom == "*":
            return f"Cada {m[2:]} min"
        if m == "0" and h.startswith("*/") and dom == "*":
            return f"Cada {h[2:]} horas"
        if m == "0" and h == "0" and dom.startswith("*/"):
            return f"Cada {dom[2:]} días"
            
    return expr
