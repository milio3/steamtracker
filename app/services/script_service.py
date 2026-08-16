import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.script import Script, ScriptState
from app.models.execution import Execution
from app.schemas.script import ScriptCreate, ScriptUpdate
from app.plugins.registry import registry
from app.worker.runner import compute_next_run

class ScriptService:

    @staticmethod
    def get_all_scripts(db: Session) -> List[Script]:
        return db.query(Script).order_by(Script.id.desc()).all()

    @staticmethod
    def get_script_by_id(db: Session, script_id: int) -> Optional[Script]:
        return db.query(Script).filter(Script.id == script_id).first()

    @staticmethod
    def create_script(db: Session, script_in: ScriptCreate) -> Script:
        plugin = registry.get(script_in.plugin_type)
        if not plugin:
            raise ValueError(f"Plugin '{script_in.plugin_type}' no soportado.")

        # Validar configuración con el modelo Pydantic del plugin
        validated_config = plugin.validate_config(script_in.config)

        db_script = Script(
            name=script_in.name,
            description=script_in.description,
            plugin_type=script_in.plugin_type,
            cron_expression=script_in.cron_expression,
            config=validated_config,
            state=ScriptState.INACTIVE,
            next_run_at=None
        )
        db.add(db_script)
        db.commit()
        db.refresh(db_script)
        return db_script

    @staticmethod
    def update_script(db: Session, script_id: int, script_in: ScriptUpdate) -> Optional[Script]:
        db_script = ScriptService.get_script_by_id(db, script_id)
        if not db_script:
            return None

        update_data = script_in.model_dump(exclude_unset=True)

        if "config" in update_data and update_data["config"] is not None:
            plugin = registry.get(db_script.plugin_type)
            if plugin:
                update_data["config"] = plugin.validate_config(update_data["config"])

        if "cron_expression" in update_data and update_data["cron_expression"]:
            if db_script.state == ScriptState.ACTIVE:
                db_script.next_run_at = compute_next_run(update_data["cron_expression"])

        for field, value in update_data.items():
            setattr(db_script, field, value)

        db_script.updated_at = datetime.datetime.utcnow()
        db.commit()
        db.refresh(db_script)
        return db_script

    @staticmethod
    def toggle_state(db: Session, script_id: int) -> Optional[Script]:
        db_script = ScriptService.get_script_by_id(db, script_id)
        if not db_script:
            return None

        if db_script.state == ScriptState.ACTIVE:
            db_script.state = ScriptState.INACTIVE
            db_script.next_run_at = None
        else:
            db_script.state = ScriptState.ACTIVE
            db_script.next_run_at = compute_next_run(db_script.cron_expression)

        db.commit()
        db.refresh(db_script)
        return db_script

    @staticmethod
    def delete_script(db: Session, script_id: int) -> bool:
        db_script = ScriptService.get_script_by_id(db, script_id)
        if not db_script:
            return False
        db.delete(db_script)
        db.commit()
        return True

    @staticmethod
    def get_executions_for_script(db: Session, script_id: int, limit: int = 50) -> List[Execution]:
        return db.query(Execution).filter(
            Execution.script_id == script_id
        ).order_by(Execution.started_at.desc()).limit(limit).all()

    @staticmethod
    def get_dashboard_metrics(db: Session) -> Dict[str, Any]:
        total_scripts = db.query(Script).count()
        active_scripts = db.query(Script).filter(Script.state == ScriptState.ACTIVE).count()
        inactive_scripts = db.query(Script).filter(Script.state == ScriptState.INACTIVE).count()
        error_scripts = db.query(Script).filter(Script.state == ScriptState.ERROR).count()

        recent_executions = db.query(Execution).order_by(Execution.started_at.desc()).limit(10).all()
        
        return {
            "total_scripts": total_scripts,
            "active_scripts": active_scripts,
            "inactive_scripts": inactive_scripts,
            "error_scripts": error_scripts,
            "recent_executions": recent_executions
        }
