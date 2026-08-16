import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database.session import Base, engine
from app.plugins.registry import registry
from app.api.router import router as api_router
from app.web.router import router as web_router

# Configuración del Logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("steamtracker.api")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Inicialización en el arranque
    logger.info("Iniciando SteamTracker API & Web...")
    # Crear tablas en SQLite si no existen y auto-migrar columnas
    Base.metadata.create_all(bind=engine)
    from app.database.session import auto_migrate_db
    auto_migrate_db()
    # Autodescubrimiento de plugins
    registry.discover_plugins()
    logger.info(f"Plugins registrados: {list(registry.list_plugins().keys())}")
    yield
    # Limpieza en el apagado
    logger.info("Apagando SteamTracker...")

app = FastAPI(
    title="SteamTracker API",
    description="Plataforma modular self-hosted para monitorización de precios en Steam Community Market",
    version="1.0.0",
    lifespan=lifespan
)

# Incluir Rutas
app.include_router(web_router)
app.include_router(api_router)

@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "env": settings.ENV}
