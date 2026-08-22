# SteamTracker 🎯

Plataforma web self-hosted ligera, moderna y extensible diseñada para el **seguimiento, monitorización periódica y búsqueda automática del precio más bajo** de objetos en **Steam Community Market** (CS2, Dota 2, Rust, TF2 y cualquier juego de Steam).

Permite definir alertas por precio objetivo, organizar los objetos por categorías personalizables con colores, cambiar de moneda al vuelo (EUR / USD), registrar el historial de consultas y visualizar la evolución histórica de precios mediante gráficos interactivos.

Optimizado especialmente para hardware de bajo consumo como **Raspberry Pi 4 / DietPi** mediante **Docker** y **Docker Compose**.

---

## 🌟 Características Principales

- 🎮 **Soporte Total para Steam Community Market**:
  - Detección e identificación canónica de cualquier enlace de Steam Market.
  - Soporte para filtros avanzados de Counter-Strike 2 (StatTrak™, calidades y grados de desgaste: *Factory New, Minimal Wear, Field-Tested, etc.*).
  - Consulta automática del precio más bajo disponible mediante la API oficial de Steam y web scraping de respaldo.
- 📁 **Gestión Dinámica de Categorías y Colores**:
  - Agrupa tus objetos por categorías personalizadas.
  - Paleta de colores visuales para rápida identificación.
  - Drag & Drop interactivo para mover objetos de categoría en tiempo real.
- 💶 **Soporte Multidivisa al Vuelo**:
  - Moneda base en Euros (`EUR €`) con conversión instantánea a Dólares (`USD $`).
  - Formato normalizado con 2 decimales y coma decimal (`80,00 EUR`).
- ⏱️ **Motor de Consulta Asíncrono (Worker Scheduler)**:
  - Comprobaciones automáticas en segundo plano según frecuencias seleccionables (5 min, 15 min, 30 min, 1 hora, 8 horas, 1 día, 1 semana).
  - Ejecuciones manuales instantáneas con cálculo exacto del próximo intervalo de consulta.
  - Registro claro de comprobaciones automáticas (`Auto`) y manuales (`Manual`).
  - Resiliencia continua: las consultas fallidas por rate-limit no desactivan la monitorización periódica.
- 📊 **Historial y Gráficas Interactivas**:
  - Visualización del historial de comprobaciones paginado y con numeración relativa por objeto.
  - Gráficos de evolución temporal de precios con **Chart.js** y línea de precio objetivo.
  - Desplegable directo de respuestas JSON de Steam y logs de ejecución.
- ⚡ **Stack Tecnológico Ultraligero**:
  - Backend con **FastAPI** + **SQLAlchemy** (SQLite WAL mode).
  - Frontend reactivo sin Node.js en producción usando **Jinja2** + **HTMX** + **TailwindCSS**.
  - Scheduler ligero con **APScheduler**.
- 🛡️ **Seguridad y Persistencia**:
  - Autenticación Básica HTTP opcional configurable mediante variables de entorno (`AUTH_ENABLED=false` por defecto).
  - Base de datos persistente mediante volúmenes Docker.

---

## 🏗️ Estructura del Proyecto

```text
steamtracker/
├── app/
│   ├── api/                  # Endpoints REST de la API (/api/scripts, /api/categories)
│   ├── auth/                 # Autenticación Básica HTTP opcional
│   ├── database/             # Conexión SQLAlchemy y optimización SQLite en modo WAL
│   ├── models/               # Modelos de base de datos (Script, Execution, Category)
│   ├── schemas/              # Validaciones y esquemas Pydantic v2
│   ├── services/             # Lógica de negocio, consultas a Steam y métricas
│   ├── utils/                # Utilidades de fecha y zona horaria
│   ├── web/                  # Rutas Jinja2, controladores web y componentes HTMX
│   │   └── templates/        # Vistas HTML, componentes interactivos y Chart.js
│   ├── worker/               # Proceso Worker independiente con APScheduler
│   └── plugins/              # Arquitectura extensible de plugins de rastreo
│       ├── base.py           # Interfaz BasePlugin y PluginMetadata
│       ├── registry.py       # Registro y autodescubrimiento dinámico
│       └── steam_market/     # Plugin rastreador de Steam Community Market
├── tests/                    # Tests unitarios con Pytest
├── Dockerfile.web            # Imagen Docker para el servidor Web y la API
├── Dockerfile.worker         # Imagen Docker para el Worker de comprobación automática
├── compose.yml               # Orquestación de servicios Web y Worker (Docker Compose v2)
├── docker-compose.yml        # Alias de compatibilidad para Compose / Portainer
├── .dockerignore             # Exclusión de archivos temporales de las imágenes Docker
├── requirements.txt          # Dependencias Python
├── .env.example              # Plantilla de variables de entorno
└── DOCUMENTACION_STEAMTRACKER.md # Documentación técnica detallada
```

---

## ⚙️ Variables de Entorno (`.env`)

Copia `.env.example` a `.env` para personalizar tu configuración:

```env
# Entorno y Logging
ENV=production
LOG_LEVEL=INFO

# Seguridad / Autenticación Básica (false = acceso directo sin login)
AUTH_ENABLED=false
AUTH_USERNAME=admin
AUTH_PASSWORD=changeme123

# Base de Datos (Persistencia SQLite)
DATABASE_URL=sqlite:////app/data/steamtracker.db

# Puerto del Host
PORT=8000
```

---

## 🚀 Despliegue en Raspberry Pi / DietPi (Docker Compose)

### 1. Instalación Inicial

Siguiendo la convención recomendada para DietPi:

```bash
# Crear directorio de la aplicación
sudo mkdir -p /opt/apps
cd /opt/apps

# Clonar repositorio
git clone https://github.com/milio3/steamtracker.git steamtracker
cd steamtracker

# Configurar entorno
cp .env.example .env

# Construir y arrancar servicios en segundo plano
docker compose up -d --build
```

### 2. Acceso al Servicio
- **Panel Web**: `http://<IP_DE_TU_RASPBERRY>:8000` (Ej: `http://127.0.0.1:8000`)
- **Healthcheck**: `http://<IP_DE_TU_RASPBERRY>:8000/health`
- **Documentación OpenAPI / Swagger**: `http://<IP_DE_TU_RASPBERRY>:8000/docs`

---

## 🔄 Actualización desde GitHub

Para aplicar nuevas versiones y cambios en producción:

```bash
cd /opt/apps/steamtracker
git pull origin main
docker compose up -d --build
```

---

## 📋 Comandos Útiles de Mantenimiento

```bash
# Ver estado de los contenedores
docker compose ps

# Ver logs de la aplicación web en tiempo real
docker compose logs -f web

# Ver logs del worker de comprobación automática
docker compose logs -f worker

# Reiniciar servicios
docker compose restart

# Detener servicios
docker compose down
```

---

## 💾 Persistencia y Backups

La base de datos SQLite (`steamtracker.db`) se almacena de forma persistente en el sistema mediante el bind mount explícito:
`/mnt/dietpi_userdata/apps/steamtracker/data:/app/data`

Para realizar una copia de seguridad consistente de la base de datos:

```bash
# Copiar base de datos desde el contenedor en ejecución
docker cp steamtracker_web:/app/data/steamtracker.db /tmp/steamtracker_backup_$(date +%Y%m%d_%H%M%S).db
```

---

## 💻 Desarrollo Local (Sin Docker)

```bash
# 1. Crear y activar entorno virtual
python -m venv .venv
# En Linux/Mac:
source .venv/bin/activate
# En Windows (PowerShell):
.venv\Scripts\Activate.ps1

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar servidor Web / API
uvicorn app.main:app --reload --port 8000

# 4. En otra terminal, ejecutar Worker / Scheduler
python -m app.worker.main

# 5. Ejecutar batería de tests
python -m pytest
```

---

## 📄 Licencia

Este proyecto está bajo la Licencia MIT.
