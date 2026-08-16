from abc import ABC, abstractmethod
from typing import Dict, Any, Type
from pydantic import BaseModel

class PluginMetadata(BaseModel):
    id: str  # ej: "steam_market"
    name: str  # ej: "Steam Community Market Tracker"
    description: str
    version: str = "1.0.0"
    author: str = "SteamTracker"
    config_schema_fields: Dict[str, Dict[str, Any]] = {}

class BasePlugin(ABC):
    """
    Clase base abstracta para todos los plugins de SteamTracker.
    Cada plugin nuevo debe heredar de esta clase e implementar sus métodos.
    """

    @property
    @abstractmethod
    def metadata(self) -> PluginMetadata:
        """Devuelve los metadatos descriptivos y campos de configuración del plugin."""
        pass

    @property
    @abstractmethod
    def config_model(self) -> Type[BaseModel]:
        """Devuelve la clase Pydantic utilizada para validar la configuración de este plugin."""
        pass

    def validate_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Valida y sanea el diccionario de configuración mediante el modelo Pydantic del plugin.
        Lanza ValidationError si los datos son inválidos.
        """
        model = self.config_model(**config)
        return model.model_dump()

    @abstractmethod
    def run(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Lógica principal de ejecución del script.
        
        Retorna un diccionario estructurado, por ejemplo:
        {
            "success": True,
            "data": {
                "item": "AK-47 | Redline",
                "price": 123.45,
                "currency": "EUR"
            },
            "error": None
        }
        """
        pass
