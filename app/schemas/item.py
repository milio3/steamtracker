from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
import datetime

class TrackedItemBase(BaseModel):
    market_hash_name: Optional[str] = Field(None, max_length=255, description="Nombre oficial del objeto en Steam Market")
    steam_url: str = Field(..., description="Enlace del objeto en Steam Community Market")
    steam_app_id: Optional[int] = Field(730, description="ID del juego en Steam")
    item_icon_url: Optional[str] = Field(None, description="URL de la imagen del objeto")
    target_price: Optional[float] = Field(None, ge=0, description="Precio objetivo para alertas")
    target_price_condition: str = Field("lte", description="Condición de alerta: lte o gte")
    currency: str = Field("EUR", description="Moneda: EUR o USD")
    description: Optional[str] = Field(None, max_length=255)
    cron_expression: str = Field("*/30 * * * *", description="Frecuencia cron de comprobación")
    telegram_notifications_enabled: bool = Field(False, description="Activar notificaciones de Telegram")
    alert_cooldown: str = Field("1d", description="Frecuencia / cooldown de repetición de alertas")

class TrackedItemCreate(TrackedItemBase):
    name: Optional[str] = None
    category: Optional[str] = None

class TrackedItemUpdate(BaseModel):
    market_hash_name: Optional[str] = None
    steam_url: Optional[str] = None
    steam_app_id: Optional[int] = None
    item_icon_url: Optional[str] = None
    target_price: Optional[float] = None
    target_price_condition: Optional[str] = None
    currency: Optional[str] = None
    description: Optional[str] = None
    cron_expression: Optional[str] = None
    state: Optional[str] = None
    category: Optional[str] = None
    telegram_notifications_enabled: Optional[bool] = None
    alert_cooldown: Optional[str] = None

class TrackedItemResponse(TrackedItemBase):
    model_config = ConfigDict(from_attributes=True)

    item_id: int
    state: str
    last_alert_sent_at: Optional[datetime.datetime] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    next_run_at: Optional[datetime.datetime] = None
