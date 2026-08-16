# SteamTracker 🎯

Plataforma web self-hosted ligera, moderna y extensible diseñada para el **seguimiento, monitorización y búsqueda automática del precio más bajo** de objetos en **Steam Community Market** (CS2, Dota 2, Rust, TF2 y cualquier juego de Steam).

Permite definir alertas por precio objetivo, organizar los objetos por categorías personalizables con colores, cambiar de moneda al vuelo (EUR / USD), registrar el historial de consultas y visualizar la evolución histórica de precios mediante gráficos interactivos.

Optimizado especialmente para hardware de bajo consumo como **Raspberry Pi 4** mediante **Docker / Docker Compose**.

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
- 📊 **Historial y Gráficas Interactivas**:
  - Visualización del historial de comprobaciones paginado y con numeración relativa por objeto.
  - Gráficos de evolución temporal de precios con **Chart.js** y línea de precio objetivo.
  - Desplegable directo de respuestas JSON de Steam y logs de ejecución.
- ⚡ **Stack Tecnológico Ultraligero**:
  - Backend con **FastAPI** + **SQLAlchemy** (SQLite WAL mode).
  - Frontend reactivo sin Node.js en producción usando **Jinja2** + **HTMX** + **TailwindCSS**.
  - Scheduler ligero con **APScheduler**.
- 🛡️ **Seguridad y Persistencia**:
  - Autenticación Básica HTTP configurable mediante variables de entorno.
  - Base de datos persistente mediante volúmenes Docker.

---

## 🏗️ Estructura del Proyecto

```text
steamtracker/
├── app/
│   ├── api/                  # Endpoints REST de la API (/api/scripts, /api/categories)
│   ├── auth/                 # Autenticación Básica HTTP
│   ├── database/             # Conexión SQLAlchemy y optimización SQLite en modo WAL
│   ├── models/               # Modelos de base de datos (Script, Execution, Category)
│   ├── schemas/              # Validaciones y esquemas Pydantic v2
│   ├── services/             # Lógica de negocio, consultas a Steam y métricas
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
├── docker-compose.yml        # Orquestación de servicios Web y Worker
├── requirements.txt          # Dependencias Python
└── .env.example              # Plantilla de variables de entorno
```

---

## 🚀 Despliegue con Docker Compose (Raspberry Pi 4 / Servidores)

### 1. Clonar el repositorio y configurar variables de entorno

```bash
git clone https://github.com/milio3/steamtracker.git
cd steamtracker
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
# 1. Crear y activar entorno virtual
python -m venv .venv
source .venv/bin/activate  # En Linux/Mac
# .venv\Scripts\activate   # En Windows

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar servidor Web / API
uvicorn app.main:app --reload --port 8000

# 4. En otra terminal, ejecutar Worker / Scheduler
python -m app.worker.main

# 5. Ejecutar tests
python -m pytest
```

---

## 📄 Licencia

Este proyecto está bajo la Licencia MIT.
