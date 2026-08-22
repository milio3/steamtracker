# 🎯 SteamTracker - Documentación Completa y Guía de Migración

**SteamTracker** es una plataforma web self-hosted, ligera y modular diseñada para el seguimiento, monitorización periódica y búsqueda automática del precio más bajo de objetos en **Steam Community Market** (Counter-Strike 2, Dota 2, Rust, TF2 y cualquier juego disponible en Steam).

Este documento detalla la arquitectura completa de la aplicación, sus funcionalidades, cómo se configuró y desplegó en la **Raspberry Pi 4**, y cómo gestionar las credenciales de acceso y mantenimiento del sistema.

---

## 📑 Tabla de Contenidos
1. [🌟 Características Principales](#-características-principales)
2. [🏗️ Arquitectura y Stack Tecnológico](#️-arquitectura-y-stack-tecnológico)
3. [📁 Estructura del Código](#-estructura-del-código)
4. [🥧 Despliegue y Migración a la Raspberry Pi 4](#-despliegue-y-migración-a-la-raspberry-pi-4)
5. [🔐 Credenciales y Seguridad](#-credenciales-y-seguridad)
6. [⚙️ Comandos Útiles de Mantenimiento](#️-comandos-útiles-de-mantenimiento)
7. [🔄 Actualizaciones Futuras](#-actualizaciones-futuras)

---

## 🌟 Características Principales

- **🎮 Detección Canónica de Steam Market**:
  - Detección precisa de objetos a partir del enlace de Steam Community Market.
  - Soporte para filtros avanzados de CS2 (StatTrak™, calidades y niveles de desgaste: *Factory New*, *Minimal Wear*, *Field-Tested*, etc.).
  - Obtención del precio más bajo disponible mediante la API oficial de Steam y respaldo por web scraping.
- **📁 Organización por Categorías Personalizables**:
  - Agrupación visual de objetos con paleta de colores (`sky`, `indigo`, `violet`, `teal`, `amber`, `cyan`, `slate`).
  - Capacidad de arrastrar y soltar (*Drag & Drop*) para mover objetos entre categorías al instante.
  - Orden alfabético estricto en categorías y objetos, con `Sin categorizar` siempre al final si contiene elementos.
- **💶 Soporte Multidivisa al Vuelo**:
  - Moneda base en Euros (`EUR €`) con conversión instantánea a Dólares (`USD $`).
  - Formato normalizado con 2 decimales y coma decimal (`80,00 EUR`).
- **⏱️ Motor de Consulta Asíncrono (Worker Scheduler)**:
  - Comprobaciones automáticas en segundo plano según frecuencias seleccionables (5 min, 15 min, 30 min, 1 hora, 8 horas, 1 día, 1 semana).
  - Comprobación manual instantánea calculando el siguiente intervalo exacto desde la última ejecución.
  - Distinción visual entre comprobaciones `Auto` y `Manual`.
- **📊 Historial Detallado y Gráficos**:
  - Numeración relativa por objeto (`#1`, `#2`, ..., `#N`).
  - Paginación de 10 en 10.
  - Desplegable directo *inline* con las respuestas JSON oficiales de Steam y logs del Worker.
  - Gráfico interactivo con evolución histórica y línea discontinua de precio objetivo usando **Chart.js**.

---

## 🏗️ Arquitectura y Stack Tecnológico

El proyecto está optimizado para funcionar con un consumo mínimo de RAM y CPU en hardware de placa reducida como **Raspberry Pi 4**:

- **Backend Web & API**: [FastAPI](https://fastapi.tiangolo.com/) (Python 3.11) asíncrono y de alto rendimiento.
- **Frontend Reactivo**: [Jinja2](https://jinja.palletsprojects.com/) + [HTMX](https://htmx.org/) (interactividad dinámica sin frameworks pesados ni Node.js) + [TailwindCSS](https://tailwindcss.com/) vía CDN.
- **Base de Datos**: SQLite con modo **WAL (Write-Ahead Logging)** y conexión concurrente optimizada mediante [SQLAlchemy](https://www.sqlalchemy.org/).
- **Worker Asíncrono**: Proceso independiente con [APScheduler](https://apscheduler.readthedocs.io/) que evalúa las fechas de próxima ejecución `next_run_at` en hora local.
- **Contenedores**: Orquestado con **Docker** y **Docker Compose** en dos servicios desacoplados (`steamtracker_web` y `steamtracker_worker`).

---

## 📁 Estructura del Código

```text
steamtracker/
├── app/
│   ├── api/
│   │   └── router.py                 # Endpoints REST de la API (/api/scripts, /api/categories)
│   ├── auth/
│   │   └── deps.py                   # Autenticación Básica HTTP
│   ├── database/
│   │   └── session.py                # Conexión SQLAlchemy, modo WAL y auto-migraciones
│   ├── models/                       # Modelos ORM (Script, Execution, Category)
│   │   ├── category.py
│   │   ├── execution.py
│   │   └── script.py
│   ├── plugins/
│   │   ├── base.py                   # Interfaz base y metadatos de plugins
│   │   ├── registry.py               # Autodescubrimiento dinámico de plugins
│   │   └── steam_market/             # Plugin de rastreo de Steam Community Market
│   ├── schemas/                      # Esquemas de validación Pydantic v2
│   ├── services/
│   │   ├── script_service.py         # Lógica de negocio, métricas y categorías
│   │   └── steam_market.py           # Resolución de URLs, APIs de Steam y filtros CS2
│   ├── web/
│   │   ├── router.py                 # Controladores de vistas web y endpoints HTMX
│   │   └── templates/                # Plantillas HTML
│   │       ├── base.html             # Layout base, navbar con estadísticas y modales
│   │       ├── dashboard.html        # Página principal y últimas comprobaciones
│   │       ├── script_detail.html    # Detalle de objeto, historial paginado y gráfica
│   │       ├── script_form.html      # Formulario de creación/edición de objetos
│   │       └── components/
│   │           └── scripts_list_table.html # Tabla principal con drag & drop
│   └── worker/
│       ├── main.py                   # Bucle principal de ejecución del Scheduler
│       └── runner.py                 # Ejecución segura y cálculo de próximos intervalos
├── data/                             # Base de datos persistente (steamtracker.db)
├── tests/                            # Batería de pruebas unitarias con Pytest
├── Dockerfile.web                    # Definición Docker para la aplicación Web y API
├── Dockerfile.worker                 # Definición Docker para el Worker Scheduler
├── docker-compose.yml                # Orquestación de servicios y volúmenes persistentes
├── requirements.txt                  # Dependencias de Python
└── .env.example                      # Plantilla de configuración de entorno
```

---

## 🥧 Despliegue y Migración a la Raspberry Pi 4

La migración a la Raspberry Pi 4 (`127.0.0.1`) se realizó mediante los siguientes pasos automatizados:

### 1. Conexión y Transferencia
- Se estableció comunicación SSH autenticada con el usuario `root@127.0.0.1`.
- Se creó el directorio de despliegue en la ruta del sistema: `/opt/steamtracker`.
- Se transfirió el código fuente completo junto con la base de datos `steamtracker.db` con todos los objetos existentes (`AWP | Hielo carbonizado FN ST`, `Shadow Bow (Celestial) A`, `Twilight Amethyst`) e histórico de comprobaciones.

### 2. Construcción de Imágenes Nativas ARM64
- Utilizando Docker Compose en la Pi, se compilaron las imágenes nativas `steamtracker-web` y `steamtracker-worker` basadas en `python:3.11-slim` para la arquitectura `aarch64`.

### 3. Persistencia de Datos
- Se configuró el bind mount explícito persistente en `/mnt/dietpi_userdata/apps/steamtracker/data` montado en `/app/data`, asegurando que todos los cambios, categorías, objetos nuevos y precios se mantengan a salvo en el almacenamiento del sistema DietPi ante reinicios de la máquina o de los contenedores.

---

## 🔐 Credenciales y Seguridad

### Acceso a la Plataforma Web
- **URL**: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Usuario por defecto**: `admin`
- **Contraseña por defecto**: `changeme123`

### 🔑 Cómo Cambiar las Credenciales o Desactivar la Autenticación

1. Conéctate por SSH a la Raspberry Pi:
   ```bash
   ssh root@127.0.0.1
   ```
2. Edita el archivo de variables de entorno `/opt/steamtracker/.env`:
   ```bash
   nano /opt/steamtracker/.env
   ```
3. Modifica los valores según tus preferencias:
   ```env
   # Habilitar o deshabilitar autenticación (true / false)
   AUTH_ENABLED=true

   # Usuario y contraseña deseados
   AUTH_USERNAME=mi_usuario
   AUTH_PASSWORD=mi_nueva_clave_secreta

   # Puerto web (por defecto 8000)
   PORT=8000
   ```
4. Guarda los cambios con `Ctrl + O`, pulsa `Enter` y sal con `Ctrl + X`.
5. Reinicia el servicio para aplicar la nueva contraseña:
   ```bash
   cd /opt/steamtracker && docker compose up -d
   ```

---

## ⚙️ Comandos Útiles de Mantenimiento

Todos estos comandos se ejecutan dentro del directorio `/opt/steamtracker` en la Raspberry Pi:

| Acción | Comando |
| :--- | :--- |
| **Ver estado de los contenedores** | `docker compose ps` |
| **Ver logs de la aplicación web en tiempo real** | `docker logs -f steamtracker_web` |
| **Ver logs de comprobaciones del worker** | `docker logs -f steamtracker_worker` |
| **Reiniciar la aplicación** | `docker compose restart` |
| **Detener la aplicación** | `docker compose down` |
| **Iniciar la aplicación** | `docker compose up -d` |

---

## 🔄 Actualizaciones Futuras

Para actualizar el código desde el repositorio de GitHub oficial en el futuro:

```bash
# 1. Acceder al directorio
cd /opt/steamtracker

# 2. Descargar últimos cambios
git pull origin main

# 3. Reconstruir y levantar contenedores
docker compose up -d --build
```

---

*Repositorio Oficial de GitHub*: **[https://github.com/milio3/steamtracker](https://github.com/milio3/steamtracker)**
