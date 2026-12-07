"""Servicio de gestión y despacho de notificaciones y alertas hacia m3NotifyBot."""

import datetime
import html
import logging
from typing import Optional
from urllib.parse import quote
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.item import TrackedItem
from app.models.check import PriceCheck
from app.models.alert import ItemAlert, AlertStatus

logger = logging.getLogger(__name__)


class NotificationService:

    @staticmethod
    def is_cooldown_expired(last_sent: Optional[datetime.datetime], cooldown: str, now: Optional[datetime.datetime] = None) -> bool:
        """Determina si ha expirado el periodo de espera (cooldown) configurado."""
        if not last_sent:
            return True

        if now is None:
            now = datetime.datetime.now()

        cd = (cooldown or "1d").lower().strip()

        if cd == "always":
            return True
        elif cd == "once":
            # Si ya se envió una vez, no volver a enviar hasta que se resetee
            return False
        elif cd == "1h":
            return (now - last_sent) >= datetime.timedelta(hours=1)
        elif cd == "6h":
            return (now - last_sent) >= datetime.timedelta(hours=6)
        elif cd == "12h":
            return (now - last_sent) >= datetime.timedelta(hours=12)
        elif cd == "1d":
            return (now - last_sent) >= datetime.timedelta(days=1)
        elif cd == "7d":
            return (now - last_sent) >= datetime.timedelta(days=7)
        else:
            # Por defecto 24 horas
            return (now - last_sent) >= datetime.timedelta(days=1)

    @staticmethod
    def format_alert_message(item: TrackedItem, current_price: float) -> str:
        """Formatea el mensaje HTML compacto (3 líneas) para Telegram vía m3NotifyBot.

        Escapa la URL con html.escape para garantizar compatibilidad con parse_mode="HTML"
        cuando se envía con message_html=True e include_header=False.
        """
        currency = item.currency or "EUR"
        currency_symbol = "€" if currency.upper() == "EUR" else ("$" if currency.upper() == "USD" else currency)

        current_str = f"{current_price:.2f}".replace(".", ",")
        target_str = ""
        if item.target_price is not None:
            target_val = f"{item.target_price:.2f}".replace(".", ",")
            target_str = f" (Objetivo: <code>{target_val} {currency_symbol}</code>)"

        app_id = item.steam_app_id or 730
        steam_url = item.steam_url or f"https://steamcommunity.com/market/listings/{app_id}/{quote(item.market_hash_name, safe='')}"
        safe_url = html.escape(steam_url, quote=False)

        return (
            f"🟢 Alerta de precio en <b>SteamTracker</b>\n"
            f"💰 Precio actual: <code>{current_str} {currency_symbol}</code>{target_str}\n"
            f"🔗 Ver en Steam Community Market: {safe_url}"
        )

    @classmethod
    def process_item_alert(
        cls,
        db: Session,
        item: TrackedItem,
        check: Optional[PriceCheck],
        current_price: float
    ) -> Optional[ItemAlert]:
        """Procesa y despacha la alerta si las notificaciones están activas y el cooldown lo permite.
        
        1. Comprueba si el ítem tiene notificaciones activadas.
        2. Verifica si ha expirado el cooldown.
        3. Registra la alerta en base de datos con estado PENDING.
        4. Envía la petición HTTP a m3NotifyBot.
        5. Actualiza el estado a SENT o FAILED.
        """
        if not item.telegram_notifications_enabled:
            logger.debug("Notificaciones de Telegram desactivadas para el ítem %s (ID: %s)", item.market_hash_name, item.item_id)
            return None

        now = datetime.datetime.now()

        # Comprobar cooldown
        if not cls.is_cooldown_expired(item.last_alert_sent_at, item.alert_cooldown, now=now):
            logger.info(
                "Alerta de precio para '%s' omitida por cooldown (%s). Último envío: %s",
                item.market_hash_name,
                item.alert_cooldown,
                item.last_alert_sent_at
            )
            return None

        # 1. Crear registro PENDING en base de datos
        alert = ItemAlert(
            item_id=item.item_id,
            check_id=check.check_id if check else None,
            trigger_price=current_price,
            target_price=item.target_price,
            condition=item.target_price_condition or "lte",
            status=AlertStatus.PENDING,
            created_at=now
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)

        # 2. Formatear y despachar mensaje
        message_body = cls.format_alert_message(item, current_price)
        payload = {
            "source": "steamtrack",
            "title": f"Alerta de Precio: {item.market_hash_name}",
            "message": message_body,
            "severity": "success",
            "include_header": False,
            "message_html": True,
        }
        headers = {
            "X-API-Key": settings.NOTIFY_API_KEY,
            "Content-Type": "application/json"
        }
        endpoint = f"{settings.NOTIFY_SERVICE_URL.rstrip('/')}/api/v1/notifications"

        logger.info(
            "Despachando alerta de precio para '%s' hacia m3NotifyBot (%s)...",
            item.market_hash_name,
            endpoint
        )

        try:
            with httpx.Client(timeout=settings.NOTIFY_TIMEOUT) as client:
                response = client.post(endpoint, json=payload, headers=headers)
                
            if response.status_code in (200, 202):
                res_data = response.json()
                alert.status = AlertStatus.SENT
                alert.response_id = res_data.get("id")
                alert.sent_at = datetime.datetime.now()
                alert.error_message = None
                
                # Actualizar timestamp en el ítem
                item.last_alert_sent_at = alert.sent_at
                logger.info("Alerta entregada con éxito a m3NotifyBot (ID Notificación: %s)", alert.response_id)
            else:
                alert.status = AlertStatus.FAILED
                alert.error_message = f"Error HTTP {response.status_code}: {response.text}"
                logger.error("Fallo al entregar alerta a m3NotifyBot: %s", alert.error_message)

        except Exception as exc:
            alert.status = AlertStatus.FAILED
            alert.error_message = f"Excepción de conexión: {type(exc).__name__} - {str(exc)}"
            logger.error("Error conectando con m3NotifyBot: %s", alert.error_message)

        db.commit()
        db.refresh(alert)
        db.refresh(item)
        return alert
