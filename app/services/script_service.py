import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.script import Script, ScriptState
from app.models.execution import Execution
from app.schemas.script import ScriptCreate, ScriptUpdate
from app.plugins.registry import registry
from app.worker.runner import compute_next_run
from app.services.steam_market import verify_steam_market_item

class ScriptService:

    @staticmethod
    def get_all_scripts(db: Session) -> List[Script]:
        return db.query(Script).order_by(Script.id.desc()).all()

    @staticmethod
    def get_script_by_id(db: Session, script_id: int) -> Optional[Script]:
        return db.query(Script).filter(Script.id == script_id).first()

    @staticmethod
    def create_script(db: Session, script_in: ScriptCreate) -> Script:
        steam_url = script_in.config.get("steam_url")
        if not steam_url:
            raise ValueError("Debes proporcionar el enlace del objeto en Steam Community Market.")

        currency = script_in.config.get("currency", "EUR")
        verification = verify_steam_market_item(steam_url, currency=currency)
        if not verification.get("exists"):
            raise ValueError(f"El objeto no pudo ser verificado en Steam Market: {verification.get('error', 'Enlace no válido.')}")

        enriched_config = dict(script_in.config)
        enriched_config["market_hash_name"] = verification.get("market_hash_name")
        enriched_config["appid"] = verification.get("appid", 730)
        enriched_config["game_name"] = verification.get("game_name", "Steam Game")
        enriched_config["item_icon_url"] = verification.get("item_icon_url")
        enriched_config["steam_url"] = verification.get("market_url", steam_url)
        enriched_config["currency"] = currency

        name = script_in.name.strip()
        if not name or name.lower() in ["nuevo objeto", "steam item", ""]:
            name = verification.get("item_title", verification.get("market_hash_name"))

        db_script = Script(
            name=name,
            description=script_in.description or f"Tracking Steam Market ({verification.get('market_hash_name')})",
            plugin_type=script_in.plugin_type,
            cron_expression=script_in.cron_expression,
            config=enriched_config,
            state=ScriptState.ACTIVE,
            next_run_at=compute_next_run(script_in.cron_expression)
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
            steam_url = update_data["config"].get("steam_url")
            if steam_url:
                currency = update_data["config"].get("currency", "EUR")
                verification = verify_steam_market_item(steam_url, currency=currency)
                if not verification.get("exists"):
                    raise ValueError(f"Error al verificar en Steam Market: {verification.get('error')}")
                update_data["config"]["market_hash_name"] = verification.get("market_hash_name")
                update_data["config"]["appid"] = verification.get("appid", 730)
                update_data["config"]["game_name"] = verification.get("game_name", "Steam Game")
                update_data["config"]["item_icon_url"] = verification.get("item_icon_url")
                update_data["config"]["steam_url"] = verification.get("market_url", steam_url)

        if "cron_expression" in update_data and update_data["cron_expression"]:
            if db_script.state == ScriptState.ACTIVE:
                db_script.next_run_at = compute_next_run(update_data["cron_expression"])

        for field, value in update_data.items():
            setattr(db_script, field, value)

        db_script.updated_at = datetime.datetime.now()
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
    def delete_execution(db: Session, execution_id: int) -> bool:
        exec_item = db.query(Execution).filter(Execution.id == execution_id).first()
        if not exec_item:
            return False
        db.delete(exec_item)
        db.commit()
        return True

    @staticmethod
    def get_executions_for_script(db: Session, script_id: int, limit: int = 50) -> List[Execution]:
        return db.query(Execution).filter(
            Execution.script_id == script_id
        ).order_by(Execution.started_at.desc()).limit(limit).all()

    @staticmethod
    def get_dashboard_metrics(db: Session) -> Dict[str, Any]:
        scripts = db.query(Script).all()
        total_scripts = len(scripts)
        active_scripts = sum(1 for s in scripts if s.state == ScriptState.ACTIVE)
        inactive_scripts = sum(1 for s in scripts if s.state == ScriptState.INACTIVE)
        error_scripts = sum(1 for s in scripts if s.state == ScriptState.ERROR)

        recent_executions = db.query(Execution).order_by(Execution.started_at.desc()).limit(10).all()
        
        games_dict = {}
        for s in scripts:
            g_name = s.config.get("game_name", "Otros Juegos") if s.config else "Otros Juegos"
            if g_name not in games_dict:
                games_dict[g_name] = []
            games_dict[g_name].append(s)

        return {
            "total_scripts": total_scripts,
            "active_scripts": active_scripts,
            "inactive_scripts": inactive_scripts,
            "error_scripts": error_scripts,
            "recent_executions": recent_executions,
            "grouped_scripts": games_dict
        }
