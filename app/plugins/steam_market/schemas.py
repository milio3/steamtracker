from pydantic import BaseModel, Field
from typing import Optional

class SteamMarketConfig(BaseModel):
    steam_url: str = Field(..., description="Enlace completo del objeto en Steam Community Market")
    market_hash_name: Optional[str] = Field(None, description="Nombre de mercado canónico del objeto")
    appid: int = Field(730, description="ID de la aplicación en Steam")
    target_price: Optional[float] = Field(None, ge=0, description="Precio objetivo para alertar")
    target_price_condition: str = Field("lte", description="Condición de alerta: 'lte' (<= por debajo/igual) o 'gte' (>= por encima/igual)")
    currency: str = Field("USD", description="Moneda: USD o EUR")
    item_icon_url: Optional[str] = Field(None, description="URL de la imagen del objeto en Steam")
