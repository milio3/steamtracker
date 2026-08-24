import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.api.router import router as api_router
from app.web.router import router as web_router
from app.database.session import auto_migrate_db

# Configuración del Logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("steamtracker.api")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando SteamTracker API & Web...")
    try:
        auto_migrate_db()
        logger.info("Base de datos y migraciones inicializadas correctamente.")
    except Exception as e:
        logger.error(f"Error inicializando base de datos en arranque: {e}", exc_info=True)
    yield
    logger.info("Apagando SteamTracker...")

app = FastAPI(
    title="SteamTracker API",
    description="Plataforma de seguimiento y monitorización de precios en Steam Community Market",
    version="1.1.0",
    lifespan=lifespan
)

# Archivos Estáticos
static_dir = os.path.join(os.path.dirname(__file__), "web", "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Incluir Rutas
app.include_router(web_router)
app.include_router(api_router)

@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "env": settings.ENV}
