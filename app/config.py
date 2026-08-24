from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    
    # Autenticación
    AUTH_ENABLED: bool = False
    AUTH_USERNAME: str = "admin"
    AUTH_PASSWORD: str = "admin"
    
    # Base de datos
    DATABASE_URL: str = f"sqlite:///{BASE_DIR / 'data' / 'steamtracker.db'}"
    
    # Servidor
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Raspberry Pi (Configuración de conexión para scripts de desarrollo)
    RPI_HOST: str = "127.0.0.1"
    RPI_PORT: int = 22
    RPI_USER: str = "root"
    RPI_PASSWORD: str = ""
    RPI_APP_DIR: str = "/opt/steamtracker"
    
    # Servicio de Notificaciones (m3NotifyBot)
    NOTIFY_SERVICE_URL: str = "http://127.0.0.1:8500"
    NOTIFY_API_KEY: str = "tu_api_key_aqui"
    NOTIFY_TIMEOUT: float = 10.0
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
