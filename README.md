# SteamTracker 🎮📈

Plataforma moderna, autónoma y modular para la monitorización continua y el seguimiento de precios en tiempo real de artículos del **Steam Community Market**.

Diseñada especialmente para ejecutarse de forma ligera y eficiente en arquitecturas **ARM64 (Raspberry Pi 4)** mediante contenedores Docker, con persistencia optimizada en **SQLite (modo WAL)**, interfaz reactiva con **HTMX + Tailwind CSS** y visualización histórica con **Chart.js**.

---

## 🌟 Características Principales

- **Seguimiento Automatizado:** Consultas programables mediante expresiones CRON (ej. cada 5 min, cada 30 min, diario) con jitter aleatorio para proteger la tasa de peticiones a Steam.
- **Detección Automática:** Extracción automática del título canónico (`market_hash_name`), `appid`, nombre de juego/categoría e icono oficial desde la URL del artículo.
- **Alertas y Precios Objetivo:** Indicadores visuales automáticos cuando un objeto alcanza o mejora el precio objetivo configurado (`menor o igual` / `mayor o igual`).
- **Notificaciones de Telegram:** Integración con `m3NotifyBot` para despachar alertas instantáneas formateadas en HTML a chats de Telegram con selector de temporalidad y control de cooldown (1h, 6h, 12h, 24h, una sola vez).
- **Historial y Gráficos:** Registro de fluctuaciones de precio y gráficos interactivos con escala dinámica e indicador de objetivo mediante Chart.js.
- **Streaming en Vivo (SSE):** Comprobaciones masivas o individuales paso a paso con barra de progreso y registros en tiempo real sin recargar la página.
- **Gestión de Categorías y Paletas:** Organización de objetos por juego con asignación automática de colores y soporte para renombrado y personalización.
- **Arquitectura Modular:** Componentes Jinja2 desacoplados (`templates/components/`) y scripts JavaScript modulares bajo `static/js/`.

---

## 🏗️ Arquitectura y Tecnologías

- **Backend:** [FastAPI](https://fastapi.tiangolo.com/) (Python 3.11 / 3.12).
- **Base de Datos:** SQLite con modo WAL (`journal_mode=WAL`, `synchronous=NORMAL`) para alta concurrencia y tolerancia a fallos.
- **Planificador / Worker:** [APScheduler](https://apscheduler.readthedocs.io/) en un servicio worker desacoplado.
- **Frontend:** Jinja2 con arquitectura por componentes, [HTMX](https://htmx.org/) para reactividad parcial sin SPA pesado y [Tailwind CSS](https://tailwindcss.com/) (tema oscuro).
- **Visualización:** [Chart.js](https://www.chartjs.org/) con escalado dinámico.
- **Contenedores:** Docker & Docker Compose (`compose.yml`).

---

## 📁 Estructura del Proyecto

```text
steamtrack/
├── app/
│   ├── api/                  # Endpoints REST (FastAPI)
│   ├── auth/                 # Dependencias de autenticación opcional
│   ├── database/             # Configuración de SQLite y sesiones SQLAlchemy
│   ├── models/               # Modelos de datos (TrackedItem, PriceCheck, Category)
│   ├── schemas/              # Validadores Pydantic
│   ├── services/             # Lógica de negocio (ItemService, CategoryService, SteamMarket)
│   ├── utils/                # Utilidades (cron_helpers, time_helpers)
│   ├── web/
│   │   ├── router.py         # Rutas web HTML y partials HTMX
│   │   ├── static/           # Archivos estáticos (js/, images/)
│   │   └── templates/        # Plantillas Jinja2 y componentes modulares
│   └── worker/               # Servicio de ejecución periódica (APScheduler)
├── compose.yml               # Configuración multi-contenedor para producción
├── Dockerfile.web            # Imagen Docker para el servidor Web FastAPI
├── Dockerfile.worker         # Imagen Docker para el Worker de comprobaciones
├── requirements.txt          # Dependencias de Python
└── tests/                    # Pruebas unitarias e integración con pytest
```

---

## 🚀 Despliegue en Producción (Raspberry Pi 4)

El proyecto está preparado para su despliegue en DietPi / Debian ARM64 con almacenamiento persistente:

### 1. Conexión SSH al servidor:
```bash
ssh dev@<IP_DEL_SERVIDOR>
```

### 2. Clonar el repositorio y preparar directorios:
```bash
cd /opt/apps
git clone https://github.com/milio3/steamtrack.git steamtracker
cd steamtracker

# Crear directorio de datos persistentes en el almacenamiento DietPi
sudo mkdir -p /mnt/dietpi_userdata/apps/steamtracker/data
sudo chown -R dev:dev /mnt/dietpi_userdata/apps/steamtracker/data
```

### 3. Configurar variables de entorno:
```bash
cp .env.example .env
nano .env
```

### 4. Levantar los servicios con Docker Compose:
```bash
docker compose up -d --build
```

### 5. Actualizaciones continuas:
```bash
cd /opt/apps/steamtracker
git pull
docker compose up -d --build
```

---

## 💻 Ejecución en Desarrollo Local

### Requisitos:
- Python 3.11+
- Git

### Pasos:
```bash
# 1. Crear y activar entorno virtual
python -m venv .venv
source .venv/bin/activate   # En Linux/macOS
.venv\Scripts\activate      # En Windows PowerShell

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar entorno local
cp .env.example .env

# 4. Iniciar la aplicación web
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 5. Iniciar el worker de fondo (en otra terminal)
python -m app.worker.main
```

- Acceso a la Web: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- Documentación Swagger: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health Check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

## 🧪 Ejecución de Tests

```bash
python -m pytest -v
```

---

## 📄 Licencia

Distribuido bajo la Licencia MIT. Consulta `LICENSE` para más detalles.
