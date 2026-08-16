import io
import sys
import logging
import traceback
import datetime
from typing import Dict, Any, Tuple
from croniter import croniter
from sqlalchemy.orm import Session

from app.models.script import Script, ScriptState
from app.models.execution import Execution, ExecutionStatus
from app.plugins.registry import registry

logger = logging.getLogger(__name__)

def compute_next_run(cron_expr: str, base_time: datetime.datetime = None) -> datetime.datetime:
    """Calcula la próxima fecha/hora de ejecución según la expresión cron."""
    if base_time is None:
        base_time = datetime.datetime.utcnow()
    try:
        itr = croniter(cron_expr, base_time)
        return itr.get_next(datetime.datetime)
    except Exception:
        # Fallback a 30 minutos si la expresión cron falla
        return base_time + datetime.timedelta(minutes=30)

def execute_script(db: Session, script_id: int) -> Execution:
    """
    Ejecuta un script específico de forma segura y aislada:
    1. Verifica que exista y no esté ya en ejecución.
    2. Cambia su estado a RUNNING y registra la ejecución.
    3. Redirige logs temporalmente para capturar stdout/stderr del plugin.
    4. Invoca plugin.run(config).
    5. Guarda resultado, actualiza estados y calcula next_run_at.
    """
    script = db.query(Script).filter(Script.id == script_id).first()
    if not script:
        raise ValueError(f"Script con ID {script_id} no encontrado")

    if script.state == ScriptState.RUNNING:
        logger.warning(f"Script {script.name} (ID: {script_id}) ya está en estado RUNNING. Se omite ejecución simultánea.")
        return None

    # Inicializar registro de ejecución
    prev_state = script.state
    script.state = ScriptState.RUNNING
    db.commit()

    execution = Execution(
        script_id=script.id,
        started_at=datetime.datetime.utcnow(),
        status=ExecutionStatus.RUNNING
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)

    log_stream = io.StringIO()
    handler = logging.StreamHandler(log_stream)
    formatter = logging.Formatter("[%(asctime)s] %(levelname)s - %(message)s")
    handler.setFormatter(formatter)
    
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)

    result_data = None
    error_msg = None
    status = ExecutionStatus.SUCCESS

    try:
        plugin = registry.get(script.plugin_type)
        if not plugin:
            raise RuntimeError(f"El tipo de plugin '{script.plugin_type}' no está registrado.")

        logger.info(f"Iniciando ejecución de script '{script.name}' ({script.plugin_type})...")
        result_data = plugin.run(script.config or {})
        logger.info("Ejecución finalizada con éxito.")
        
    except Exception as exc:
        status = ExecutionStatus.ERROR
        error_msg = f"{type(exc).__name__}: {str(exc)}\n{traceback.format_exc()}"
        logger.error(f"Error durante la ejecución del script: {error_msg}")
    finally:
        root_logger.removeHandler(handler)
        handler.flush()
        captured_logs = log_stream.getvalue()
        log_stream.close()

    # Actualizar la ejecución
    execution.finished_at = datetime.datetime.utcnow()
    execution.status = status
    execution.result = result_data
    execution.error_message = error_msg
    execution.log_output = captured_logs
    
    # Actualizar el script
    if status == ExecutionStatus.ERROR:
        script.state = ScriptState.ERROR
    else:
        # Si estaba activo, permanece activo; si estaba inactivo y fue ejecución manual, vuelve a inactivo
        script.state = ScriptState.ACTIVE if prev_state == ScriptState.ACTIVE else ScriptState.INACTIVE

    if script.state == ScriptState.ACTIVE:
        script.next_run_at = compute_next_run(script.cron_expression, execution.finished_at)
    else:
        script.next_run_at = None

    db.commit()
    db.refresh(execution)
    db.refresh(script)

    return execution
