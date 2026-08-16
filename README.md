# M3Script 🚀

Plataforma web self-hosted ligera, modular y extensible diseñada para administrar, ejecutar, monitorizar y programar scripts Python independientes (trackers de precios, scraping, comprobaciones periódicas y automatizaciones).

Optimizado especialmente para hardware de bajo consumo como **Raspberry Pi 4** mediante **Docker / Docker Compose**.

---

## 🌟 Características Principales

- 🧩 **Arquitectura de Plugins Desacoplada**: Crea nuevos scripts/trackers simplemente heredando de `BasePlugin` sin tocar el núcleo.
- ⚡ **Extremadamente Ligero**: Sin Node.js en producción ni Celery/Redis. Stack eficiente con **FastAPI + Jinja2 + HTMX + TailwindCSS + SQLite (modo WAL)**.
- 🔄 **Scheduler Asíncrono Integrado**: Motor de tareas en segundo plano con **APScheduler** para ejecuciones periódicas mediante expresiones Cron.
- 📊 **Dashboard & Gráficas Interactivas**: Visualización de estados, historial completo de ejecuciones, logs capturados en tiempo real y gráficos de evolución de precios con **Chart.js**.
- 🛡️ **Seguridad y Persistencia**: Autenticación Básica opcional por variables de entorno y base de datos persistente mediante volúmenes Docker.
- 🎯 **Primer Plugin Incluido**: *SkinsMonkey CS2 Price Tracker* con detección de alertas de precio objetivo.

---

## 🏗️ Estructura del Proyecto

```text
m3script/
├── app/
│   ├── api/                  # Endpoints REST de la API
│   ├── auth/                 # Autenticación Básica
│   ├── database/             # Conexión SQLAlchemy y optimizaciones SQLite WAL
│   ├── models/               # Modelos de base de datos (Script, Execution)
│   ├── schemas/              # Esquemas Pydantic v2
│   ├── services/             # Lógica de negocio y métricas
│   ├── web/                  # Rutas Jinja2 y componentes HTMX
│   │   └── templates/        # Vistas HTML, componentes y Chart.js
│   ├── worker/               # Proceso Worker independiente y APScheduler
│   └── plugins/              # Directorio de Plugins autocontenidos
│       ├── base.py           # Interfaz BasePlugin y Metadata
│       ├── registry.py       # Autodescubrimiento dinámico
│       └── skinsmonkey/      # Tracker de CS2 en SkinsMonkey
├── tests/                    # Tests unitarios y de integración con Pytest
├── Dockerfile.web            # Imagen Docker para la Web/API
├── Dockerfile.worker         # Imagen Docker para el Worker/Scheduler
├── docker-compose.yml        # Orquestación de servicios
├── requirements.txt
└── .env.example
```

---

## 🚀 Despliegue con Docker Compose (Raspberry Pi 4 / Servidores)

### 1. Clonar el repositorio y configurar variables de entorno

```bash
git clone https://github.com/milio3/m3script.git
cd m3script
cp .env.example .env
```

Edita `.env` si deseas habilitar autenticación o cambiar credenciales:
```env
AUTH_ENABLED=true
AUTH_USERNAME=admin
AUTH_PASSWORD=tu_password_seguro
PORT=8000
```

### 2. Levantar los contenedores

```bash
docker-compose up -d --build
```

La plataforma estará accesible en:
- **Panel Web**: `http://localhost:8000` (o la IP de tu Raspberry Pi: `http://192.168.1.X:8000`)
- **Documentación OpenAPI / Swagger**: `http://localhost:8000/docs`

### 3. Ver logs en tiempo real

```bash
docker-compose logs -f
```

---

## 💻 Desarrollo Local (Sin Docker)

```bash
# Crear y activar entorno virtual
python -m venv .venv
source .venv/bin/activate  # En Linux/Mac
# .venv\Scripts\activate   # En Windows

# Instalar dependencias
pip install -r requirements.txt

# Ejecutar Web/API
uvicorn app.main:app --reload --port 8000

# En otra terminal, ejecutar Worker/Scheduler
python -m app.worker.main

# Ejecutar tests
python -m pytest
```

---

## 🔌 Cómo Crear un Nuevo Plugin

Para añadir un nuevo script o monitorizador:

1. Crea una carpeta dentro de `app/plugins/mi_plugin/`.
2. Añade `schemas.py` con el modelo Pydantic de configuración:
   ```python
   from pydantic import BaseModel, Field

   class MiPluginConfig(BaseModel):
       url: str = Field(..., description="URL a monitorizar")
       palabra_clave: str = Field(..., description="Palabra clave a buscar")
   ```
3. Añade `plugin.py` implementando `BasePlugin`:
   ```python
   from app.plugins.base import BasePlugin, PluginMetadata
   from .schemas import MiPluginConfig

   class MiPlugin(BasePlugin):
       @property
       def metadata(self) -> PluginMetadata:
           return PluginMetadata(
               id="mi_plugin",
               name="Monitor Web Custom",
               description="Comprueba si una palabra clave está en una web"
           )

       @property
       def config_model(self):
           return MiPluginConfig

       def run(self, config: dict) -> dict:
           # Lógica del script
           return {
               "success": True,
               "data": {"status": "ok"},
               "error": None
           }
   ```
4. El sistema **autodescubrirá y registrará** el plugin automáticamente al reiniciar la app.

---

## 📄 Licencia

MIT License.
