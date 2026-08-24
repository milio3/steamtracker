import time
import random
import logging
import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.database.session import SessionLocal, auto_migrate_db
from app.models.item import TrackedItem as Item, ItemState
from app.worker.runner import execute_check, compute_next_run

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] (Worker) %(message)s"
)
logger = logging.getLogger("steamtracker.worker")

def check_and_run_scheduled_items():
    """
    Revisa periódicamente los items activos cuya próxima comprobación (next_run_at)
    sea menor o igual al timestamp actual.
    """
    db: Session = SessionLocal()
    try:
        now = datetime.datetime.now()
        items_to_run = db.query(Item).filter(
            Item.state == ItemState.ACTIVE,
            Item.next_run_at != None,
            Item.next_run_at <= now
        ).all()

        for idx, it in enumerate(items_to_run):
            logger.info(f"Disparando comprobación programada para '{it.market_hash_name}' (ID: {it.item_id})")
            try:
                execute_check(db, it.item_id, trigger_type="AUTO")
            except Exception as e:
                logger.error(f"Error ejecutando comprobación programada {it.item_id}: {e}", exc_info=True)
            
            # Espaciado (Jitter) entre peticiones si hay más elementos en la cola
            if idx < len(items_to_run) - 1:
                jitter = random.uniform(1.5, 4.0)
                logger.info(f"Worker en pausa (Jitter) por {jitter:.2f}s antes de la siguiente comprobación...")
                time.sleep(jitter)

        # Si hay items activos sin next_run_at inicializado, inicializarlos
        uninitialized_items = db.query(Item).filter(
            Item.state == ItemState.ACTIVE,
            Item.next_run_at == None
        ).all()
        for it in uninitialized_items:
            it.next_run_at = compute_next_run(it.cron_expression, now)
            db.commit()

    except Exception as e:
        logger.error(f"Error en el ciclo del scheduler: {e}", exc_info=True)
    finally:
        db.close()

def start_worker():
    """Punto de entrada del proceso Worker"""
    logger.info("Iniciando SteamTracker Worker...")
    try:
        auto_migrate_db()
        logger.info("Base de datos verificada en Worker.")
    except Exception as e:
        logger.error(f"Error inicializando base de datos en worker: {e}", exc_info=True)
    
    scheduler = BackgroundScheduler()
    # Comprobar cada 10 segundos items pendientes
    scheduler.add_job(check_and_run_scheduled_items, 'interval', seconds=10)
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
