from pydantic import BaseModel, Field
from typing import Optional

class SkinsMonkeyConfig(BaseModel):
    item_name: str = Field(..., description="Nombre exacto o búsqueda de la skin (ej. AK-47 | Redline (Field-Tested))")
    target_price: Optional[float] = Field(None, ge=0, description="Precio objetivo en EUR para alertar")
    currency: str = Field("EUR", description="Moneda (ej. EUR, USD)")
    custom_url: Optional[str] = Field(None, description="URL directa del objeto en SkinsMonkey si se conoce")
