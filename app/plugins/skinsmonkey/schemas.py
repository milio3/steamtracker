from pydantic import BaseModel, Field
from typing import Optional

class SkinsMonkeyConfig(BaseModel):
    item_name: str = Field(..., description="Nombre o modelo del arma (ej. AWP | Ice Coaled)")
    wear: str = Field("Factory New", description="Estado de desgaste: Factory New, Minimal Wear, Field-Tested, Well-Worn, Battle-Scarred")
    is_stattrak: bool = Field(False, description="Indica si se busca la versión StatTrak™")
    is_souvenir: bool = Field(False, description="Indica si se busca la versión Souvenir")
    target_price: Optional[float] = Field(None, ge=0, description="Precio objetivo para alertar si el precio actual es menor o igual")
    currency: str = Field("EUR", description="Moneda: EUR o USD")
    custom_url: Optional[str] = Field(None, description="URL personalizada (opcional)")
