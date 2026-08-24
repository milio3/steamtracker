import io
import sys
import logging
import traceback
import datetime
from typing import Dict, Any, Tuple
from croniter import croniter
from sqlalchemy.orm import Session

from app.models.item import TrackedItem as Item, ItemState
from app.models.check import PriceCheck, CheckStatus
from app.services.steam_market import verify_steam_market_item

logger = logging.getLogger(__name__)

def compute_next_run(cron_expr: str, base_time: datetime.datetime = None) -> datetime.datetime:
    """
    Calcula la próxima fecha/hora de ejecución sumando el intervalo de frecuencia exacto 
    al instante base (ej. si base_time es 22:05:33 y frecuencia es cada 30 min -> 22:35:33).
    """
    if base_time is None:
        base_time = datetime.datetime.now()

    expr = (cron_expr or "").strip()
    # Intervalos exactos desde la última ejecución
    interval_map = {
        "*/5 * * * *": datetime.timedelta(minutes=5),
        "*/10 * * * *": datetime.timedelta(minutes=10),
        "*/15 * * * *": datetime.timedelta(minutes=15),
        "*/30 * * * *": datetime.timedelta(minutes=30),
        "0 * * * *": datetime.timedelta(hours=1),
        "0 */2 * * *": datetime.timedelta(hours=2),
        "0 */4 * * *": datetime.timedelta(hours=4),
        "0 */6 * * *": datetime.timedelta(hours=6),
        "0 */8 * * *": datetime.timedelta(hours=8),
        "0 */12 * * *": datetime.timedelta(hours=12),
        "0 0 * * *": datetime.timedelta(days=1),
        "0 0 * * 0": datetime.timedelta(weeks=1),
    }
    if expr in interval_map:
        return base_time + interval_map[expr]

    try:
        itr = croniter(cron_expr, base_time)
        return itr.get_next(datetime.datetime)
    except Exception:
        return base_time + datetime.timedelta(minutes=30)

def execute_check(db: Session, item_id: int, trigger_type: str = "MANUAL") -> PriceCheck:
    """
    Ejecuta una comprobación de precio para un item específico de forma segura:
    1. Verifica que exista y no esté ya en ejecución.
    2. Cambia su estado a RUNNING y registra el PriceCheck.
    3. Consulta Steam Market vía verify_steam_market_item.
    4. Guarda resultado, actualiza estados y calcula next_run_at tras la ejecución.
    """
    item = db.query(Item).filter(Item.item_id == item_id).first()
    if not item:
        raise ValueError(f"Item con ID {item_id} no encontrado")

    if item.state == ItemState.RUNNING:
        logger.warning(f"Item {item.market_hash_name} (ID: {item_id}) ya está en estado RUNNING. Se omite ejecución simultánea.")
        return None

    # Inicializar registro de ejecución
    prev_state = item.state
    item.state = ItemState.RUNNING
    db.commit()

    check = PriceCheck(
        item_id=item.item_id,
        trigger_type=trigger_type,
        status=CheckStatus.RUNNING,
        started_at=datetime.datetime.now()
    )
    db.add(check)
    db.commit()
    db.refresh(check)

    log_stream = io.StringIO()
    handler = logging.StreamHandler(log_stream)
    formatter = logging.Formatter("[%(asctime)s] %(levelname)s - %(message)s")
    handler.setFormatter(formatter)
    
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)

    result_data = None
    error_msg = None
    status = CheckStatus.SUCCESS

    try:
        currency = item.currency or "EUR"
        logger.info(f"Iniciando comprobación de precio para '{item.market_hash_name}' en Steam Market ({currency})...")
        
        info = verify_steam_market_item(item.steam_url, currency=currency)
        if not info.get("exists") or info.get("lowest_price") is None:
            err_msg = info.get("error") or "No se pudo obtener el precio en vivo desde Steam Community Market."
            raise ValueError(err_msg)

        lowest_price = info.get("lowest_price")
        target_price = item.target_price
        target_price_condition = item.target_price_condition or "lte"

        alert_triggered = False
        if target_price is not None and lowest_price is not None:
            if target_price_condition == "gte":
                if lowest_price >= float(target_price):
                    alert_triggered = True
                    logger.warning(f"¡ALERTA DE PRECIO! {lowest_price:.2f} {currency} >= objetivo {target_price:.2f} {currency}")
            else:
                if lowest_price <= float(target_price):
                    alert_triggered = True
                    logger.warning(f"¡ALERTA DE PRECIO! {lowest_price:.2f} {currency} <= objetivo {target_price:.2f} {currency}")

        if info.get("item_icon_url") and not item.item_icon_url:
            item.item_icon_url = info.get("item_icon_url")

        game_title = info.get("game_name") or (item.category_rel.cat_name if item.category_rel else "Steam Game")

        result_data = {
            "success": True,
            "data": {
                "item": item.market_hash_name,
                "item_title": info.get("item_title", item.market_hash_name),
                "game_name": game_title,
                "appid": item.steam_app_id or info.get("appid", 730),
                "steam_url": info.get("market_url", item.steam_url),
                "item_icon_url": item.item_icon_url or info.get("item_icon_url"),
                "price": lowest_price,
                "lowest_price": lowest_price,
                "price_formatted": f"{lowest_price:.2f}",
                "target_price": round(float(target_price), 2) if target_price is not None else None,
                "currency": currency,
                "alert_triggered": alert_triggered,
                "volume": info.get("volume"),
                "listings_count": info.get("listings_count"),
                "checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat()
            },
            "error": None
        }
        logger.info(f"Precio obtenido con éxito: {lowest_price:.2f} {currency}")
        
    except Exception as exc:
        status = CheckStatus.ERROR
        error_msg = f"{type(exc).__name__}: {str(exc)}\n{traceback.format_exc()}"
        logger.error(f"Error durante la comprobación de precio: {error_msg}")
    finally:
        root_logger.removeHandler(handler)
        handler.flush()
        captured_logs = log_stream.getvalue()
        log_stream.close()

    # Actualizar la comprobación
    check.finished_at = datetime.datetime.now()
    check.status = status
    check.result = result_data
    check.error_message = error_msg
    check.log_output = captured_logs
    
    # Actualizar el item
    item.state = ItemState.ACTIVE if prev_state == ItemState.ACTIVE else ItemState.INACTIVE

    if item.state == ItemState.ACTIVE:
        item.next_run_at = compute_next_run(item.cron_expression, check.finished_at)
    else:
        item.next_run_at = None

    db.commit()
    db.refresh(check)
    db.refresh(item)

    # Despachar alerta de notificación si se cumplió el precio objetivo
    if status == CheckStatus.SUCCESS and alert_triggered:
        try:
            from app.services.notification_service import NotificationService
            NotificationService.process_item_alert(db, item, check, lowest_price)
        except Exception as alert_err:
            logger.error(f"Error procesando alerta de notificación para {item.market_hash_name}: {alert_err}")

    return check
