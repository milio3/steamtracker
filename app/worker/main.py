import time
import logging
import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.database.session import SessionLocal, engine, Base
from app.models.script import Script, ScriptState
from app.plugins.registry import registry
from app.worker.runner import execute_script, compute_next_run

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] (Worker) %(message)s"
)
logger = logging.getLogger("steamtracker.worker")

def check_and_run_scheduled_scripts():
    """
    Revisa periódicamente los scripts activos cuya próxima ejecución (next_run_at)
    sea menor o igual al timestamp actual.
    """
    db: Session = SessionLocal()
    try:
        now = datetime.datetime.now()
        # Buscar scripts activos listos para ejecutar
        scripts_to_run = db.query(Script).filter(
            Script.state == ScriptState.ACTIVE,
            Script.next_run_at != None,
            Script.next_run_at <= now
        ).all()

        for s in scripts_to_run:
            logger.info(f"Disparando ejecución programada para el script '{s.name}' (ID: {s.id})")
            try:
                execute_script(db, s.id, trigger_type="AUTO")
            except Exception as e:
                logger.error(f"Error ejecutando script programado {s.id}: {e}", exc_info=True)

        # Si hay scripts activos sin next_run_at inicializado, inicializarlos
        uninitialized_scripts = db.query(Script).filter(
            Script.state == ScriptState.ACTIVE,
            Script.next_run_at == None
        ).all()
        for s in uninitialized_scripts:
            s.next_run_at = compute_next_run(s.cron_expression, now)
            db.commit()

    except Exception as e:
        logger.error(f"Error en el ciclo del scheduler: {e}", exc_info=True)
    finally:
        db.close()

def start_worker():
    """Punto de entrada del proceso Worker"""
    logger.info("Iniciando SteamTracker Worker...")
    
    # Asegurar que las tablas existan
    Base.metadata.create_all(bind=engine)
    
    # Descubrir plugins
    registry.discover_plugins()
    logger.info(f"Plugins descubiertos: {list(registry.list_plugins().keys())}")

    # Inicializar APScheduler
    scheduler = BackgroundScheduler()
    # Comprobar cada 10 segundos scripts pendientes
    scheduler.add_job(check_and_run_scheduled_scripts, 'interval', seconds=10)
    scheduler.start()
    logger.info("APScheduler iniciado correctamente (intervalo de polling: 10s)")

    try:
        while True:
            time.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Deteniendo Worker...")
        scheduler.shutdown()

if __name__ == "__main__":
    start_worker()
