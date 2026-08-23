import datetime
import logging
from typing import Dict, Any, Type
from app.plugins.base import BasePlugin, PluginMetadata
from app.plugins.steam_market.schemas import SteamMarketConfig
from app.services.steam_market import verify_steam_market_item

logger = logging.getLogger(__name__)

class SteamMarketTrackerPlugin(BasePlugin):
    """
    Plugin oficial para rastrear y monitorizar el precio más bajo en Steam Community Market.
    """

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            id="steam_market",
            name="Steam Community Market Tracker",
            description="Rastrea y monitoriza el precio más bajo disponible en Steam Community Market mediante su enlace directo.",
            version="1.0.0",
            author="SteamTracker Team",
            config_schema_fields={
                "steam_url": {
                    "label": "Enlace del Objeto en Steam Market *",
                    "type": "text",
                    "placeholder": "https://steamcommunity.com/market/listings/...",
                    "required": True,
                    "default": ""
                },
                "target_price": {
                    "label": "Precio Objetivo (Alerta si el más bajo es <=)",
                    "type": "text",
                    "placeholder": "Ej: 75.00",
                    "required": False,
                    "default": ""
                },
                "currency": {
                    "label": "Moneda",
                    "type": "select",
                    "options": ["USD", "EUR"],
                    "required": True,
                    "default": "USD"
                }
            }
        )

    @property
    def config_model(self) -> Type[SteamMarketConfig]:
        return SteamMarketConfig

    def run(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecuta la comprobación del precio más bajo en Steam Market para el objeto inequívoco.
        """
        validated_cfg = self.validate_config(config)
        steam_url = validated_cfg.get("steam_url")
        target_price = validated_cfg.get("target_price")
        currency = validated_cfg.get("currency", "USD").upper()

        logger.info(f"[Steam Market Tracker] Comprobando precio más bajo para URL: {steam_url} ({currency})...")

        info = verify_steam_market_item(steam_url, currency=currency)
        if not info.get("exists") or info.get("lowest_price") is None:
            err_msg = info.get("error") or "No se pudo obtener el precio en vivo desde Steam Community Market (es posible que no haya ofertas activas o Steam esté limitando temporalmente las peticiones)."
            raise ValueError(err_msg)

        lowest_price = info.get("lowest_price")
        market_hash_name = info.get("market_hash_name")
        market_url = info.get("market_url")
        item_icon_url = info.get("item_icon_url") or validated_cfg.get("item_icon_url")
        game_name = info.get("game_name") or validated_cfg.get("game_name", "Steam")
        target_price_condition = validated_cfg.get("target_price_condition", "lte")

        alert_triggered = False
        if target_price is not None and lowest_price is not None:
            if target_price_condition == "gte":
                if lowest_price >= float(target_price):
                    alert_triggered = True
                    logger.warning(
                        f"¡ALERTA DE PRECIO! El precio más bajo ({lowest_price:.2f} {currency}) es mayor o igual al objetivo ({target_price:.2f} {currency})"
                    )
            else:
                if lowest_price <= float(target_price):
                    alert_triggered = True
                    logger.warning(
                        f"¡ALERTA DE PRECIO! El precio más bajo ({lowest_price:.2f} {currency}) es menor o igual al objetivo ({target_price:.2f} {currency})"
                    )

        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

        logger.info(f"[Steam Market Tracker] Precio más bajo obtenido: {lowest_price:.2f} {currency} para '{market_hash_name}' ({game_name})")

        return {
            "success": True,
            "data": {
                "item": market_hash_name,
                "item_title": info.get("item_title", market_hash_name),
                "game_name": game_name,
                "appid": info.get("appid", 730),
                "steam_url": market_url,
                "item_icon_url": item_icon_url,
                "price": lowest_price,
                "lowest_price": lowest_price,
                "price_formatted": f"{lowest_price:.2f}",
                "target_price": round(float(target_price), 2) if target_price is not None else None,
                "currency": currency,
                "alert_triggered": alert_triggered,
                "volume": info.get("volume"),
                "checked_at": now_iso
            },
            "error": None
        }
